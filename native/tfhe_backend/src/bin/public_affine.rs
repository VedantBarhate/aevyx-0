use aevyx_tfhe_backend::affine_lane;
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::collections::BTreeSet;
use std::ffi::OsStr;
use std::fs::{self, File};
use std::path::Path;
use std::process::Command;
use std::thread;
use std::time::{Duration, Instant};
use tfhe::prelude::*;
use tfhe::safe_serialization::{safe_deserialize, safe_serialize};
use aevyx_tfhe_backend::PARAMETERS;
use tfhe::{set_server_key, ClientKey, CompressedServerKey, ConfigBuilder, FheInt64};

const LIMIT: u64 = 512 * 1024 * 1024;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Deserialize, Serialize)]
struct Weights {
    columns: Vec<Vec<i64>>,
    biases: Vec<i64>,
}

#[derive(Deserialize)]
struct Fixture {
    embedding: Vec<i64>,
    expected_query: Vec<i64>,
    #[serde(flatten)]
    weights: Weights,
}

fn validate_directory(directory: &Path) -> Result<()> {
    let mut allowed = BTreeSet::from(["server.bin".to_owned(), "weights.json".to_owned()]);
    allowed.extend((0..8).map(|i| format!("in-{i}.bin")));
    for entry in fs::read_dir(directory)? {
        let entry = entry?;
        if !entry.file_type()?.is_file()
            || !allowed.remove(entry.file_name().to_str().ok_or("non-UTF8 filename")?)
        {
            return Err("unexpected public archive entry".into());
        }
    }
    if !allowed.is_empty() {
        return Err("incomplete public archive".into());
    }
    Ok(())
}

fn worker(directory: &Path, trusted_pid: u32) -> Result<()> {
    let parent_process = std::path::PathBuf::from(format!("/proc/{trusted_pid}"));
    let archive = directory.to_path_buf();
    // The inherited supervisor can kill the trusted process at a guard limit.
    thread::spawn(move || loop {
        if !parent_process.is_dir() || !archive.is_dir() {
            std::process::exit(1);
        }
        thread::sleep(Duration::from_millis(250));
    });
    validate_directory(directory)?;
    let weights: Weights = serde_json::from_reader(File::open(directory.join("weights.json"))?)?;
    if weights.columns.len() != 8 || weights.biases.len() != 8
        || weights.columns.iter().any(|column| column.len() != 8)
    {
        return Err("invalid affine dimensions".into());
    }
    let phase = directory.with_file_name("phase");
    fs::write(&phase, "public-key-restore")?;
    let restore = Instant::now();
    let key: CompressedServerKey = safe_deserialize(File::open(directory.join("server.bin"))?, LIMIT)?;
    set_server_key(key.decompress());
    let input = (0..8).map(|i| {
        safe_deserialize::<FheInt64>(File::open(directory.join(format!("in-{i}.bin")))?, LIMIT)
            .map_err(|err| err.into())
    }).collect::<Result<Vec<_>>>()?;
    let restore_seconds = restore.elapsed().as_secs_f64();
    fs::write(&phase, "public-query-affine")?;
    let started = Instant::now();
    let output: Vec<_> = weights.columns.iter().zip(weights.biases)
        .map(|(column, bias)| affine_lane(&input, column, bias)).collect();
    let evaluation_seconds = started.elapsed().as_secs_f64();
    for (i, ciphertext) in output.iter().enumerate() {
        safe_serialize(ciphertext, File::create_new(directory.join(format!("out-{i}.bin")))?, LIMIT)?;
    }
    println!("{}", json!({"evaluation_seconds": evaluation_seconds, "restore_seconds": restore_seconds}));
    Ok(())
}

fn trusted(path: &Path, directory: &Path) -> Result<()> {
    let started = Instant::now();
    let fixture: Fixture = serde_json::from_reader(File::open(path)?)?;
    if fixture.embedding.len() != 8 || fixture.expected_query.len() != 8 {
        return Err("invalid fixture dimensions".into());
    }
    fs::create_dir(directory)?;
    fs::write(directory.with_file_name("phase"), "trusted-key-generation")?;
    let client = ClientKey::generate(ConfigBuilder::with_custom_parameters(PARAMETERS).build());
    let key = CompressedServerKey::new(&client);
    let key_path = directory.join("server.bin");
    safe_serialize(&key, File::create_new(&key_path)?, LIMIT)?;
    drop(key);
    let key_bytes = fs::metadata(&key_path)?.len();
    serde_json::to_writer(File::create_new(directory.join("weights.json"))?, &fixture.weights)?;
    for (i, value) in fixture.embedding.into_iter().enumerate() {
        let ciphertext = FheInt64::encrypt(value, &client);
        safe_serialize(&ciphertext, File::create_new(directory.join(format!("in-{i}.bin")))?, LIMIT)?;
    }
    let public_bytes = fs::read_dir(directory)?.try_fold(0u64, |bytes, entry| {
        Ok::<_, std::io::Error>(bytes + entry?.metadata()?.len())
    })?;
    let output = Command::new(std::env::current_exe()?)
        .arg("--worker")
        .arg(directory)
        .arg(std::process::id().to_string())
        .output()?;
    if !output.status.success() {
        return Err(String::from_utf8_lossy(&output.stderr).into_owned().into());
    }
    fs::write(directory.with_file_name("phase"), "trusted-verification")?;
    let mut report: serde_json::Value = serde_json::from_slice(&output.stdout)?;
    let mut return_bytes = 0;
    for (i, expected) in fixture.expected_query.into_iter().enumerate() {
        let path = directory.join(format!("out-{i}.bin"));
        return_bytes += fs::metadata(&path)?.len();
        let ciphertext: FheInt64 = safe_deserialize(File::open(path)?, LIMIT)?;
        let actual: i64 = ciphertext.decrypt(&client);
        assert!(actual == expected, "trusted diagnostic mismatch");
    }
    report["exact"] = json!(true);
    report["key_bytes"] = json!(key_bytes);
    report["public_input_bytes"] = json!(public_bytes);
    report["return_bytes"] = json!(return_bytes);
    report["end_to_end_seconds"] = json!(started.elapsed().as_secs_f64());
    println!("{report}");
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    match args.as_slice() {
        [mode, directory, parent] if mode == OsStr::new("--worker") => {
            worker(Path::new(directory), parent.to_str().ok_or("invalid parent PID")?.parse()?)
        }
        [fixture, directory] => trusted(Path::new(fixture), Path::new(directory)),
        _ => Err("expected a public fixture and an archive path".into()),
    }
}
