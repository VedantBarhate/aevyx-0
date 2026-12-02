use aevyx_tfhe_backend::{model::{self, Model, Profile}, selection::EOS, PARAMETERS};
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::BTreeSet;
use std::env;
use std::fs::{self, File, OpenOptions};
use std::io::{BufReader, BufWriter, Write};
use std::path::Path;
use std::time::Instant;
use tfhe::prelude::*;
use tfhe::safe_serialization::{safe_deserialize, safe_serialize};
use tfhe::{set_server_key, ClientKey, CompressedServerKey, ConfigBuilder, FheBool, FheInt32, FheInt64, FheUint8};

const LIMIT: u64 = 512 * 1024 * 1024;
const CHECKPOINT: &str = "59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7";
const WEIGHTS: &str = "e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94";
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    context: usize,
    archive_sha256: String,
    profile: Profile,
}

#[derive(Deserialize)]
struct TrustedFixture {
    embeddings: Vec<Vec<i64>>,
    logits: Vec<i64>,
    floats: Vec<f64>,
    token: u8,
    float_token: u8,
}

fn config(folder: &Path) -> Result<Config> {
    let value: Config = serde_json::from_reader(File::open(folder.join("config.json"))?)?;
    if !(1..=16).contains(&value.context) || value.archive_sha256 != WEIGHTS {
        return Err("unexpected context length or model identity".into());
    }
    Ok(value)
}

fn read_model(folder: &Path) -> Result<Model> {
    let path = folder.join("model.json");
    if fs::metadata(&path)?.len() > 1024 * 1024 {
        return Err("oversized public model".into());
    }
    let model: Model = serde_json::from_reader(File::open(path)?)?;
    if model.checkpoint != CHECKPOINT || model.fractional != 16
        || model.activation_divisor != 8 || model.context_divisor != 16
    {
        return Err("unexpected public model metadata".into());
    }
    Ok(model)
}

fn inputs(context: usize) -> impl Iterator<Item = String> {
    (0..context).flat_map(|i| (0..8).map(move |j| format!("embedding-{i}-{j}.bin")))
}

fn validate_archive(folder: &Path, length: usize) -> Result<()> {
    let mut allowed: BTreeSet<_> = inputs(length).collect();
    allowed.extend(["config.json".into(), "model.json".into(), "server.bin".into()]);
    for entry in fs::read_dir(folder)? {
        let entry = entry?;
        if !entry.file_type()?.is_file()
            || !allowed.remove(entry.file_name().to_str().ok_or("invalid public filename")?)
        {
            return Err("unexpected public input".into());
        }
    }
    if !allowed.is_empty() {
        return Err("missing public input".into());
    }
    Ok(())
}

macro_rules! send {
    ($folder:expr, $name:expr, $value:expr) => {
        {
            let mut writer = BufWriter::new(File::create_new($folder.join($name))?);
            safe_serialize($value, &mut writer, LIMIT)?;
            writer.flush()?;
        }
    };
}

macro_rules! receive {
    ($folder:expr, $name:expr) => {
        safe_deserialize(BufReader::new(File::open($folder.join($name))?), LIMIT)?
    };
}

fn setup(public: &Path, trusted: &Path) -> Result<()> {
    let start = Instant::now();
    let settings = config(public)?;
    let fixture: TrustedFixture = serde_json::from_reader(File::open(trusted.join("fixture.json"))?)?;
    if fixture.embeddings.len() != settings.context || fixture.embeddings.iter().any(|row| row.len() != 8) {
        return Err("invalid trusted embedding shape".into());
    }
    let client = ClientKey::generate(ConfigBuilder::with_custom_parameters(PARAMETERS).build());
    let server = CompressedServerKey::new(&client);
    send!(trusted, "client.bin", &client);
    send!(public, "server.bin", &server);
    for (name, code) in inputs(settings.context).zip(fixture.embeddings.into_iter().flatten()) {
        send!(public, name, &FheInt64::encrypt(code, &client));
    }
    println!("{}", json!({"setup_seconds":start.elapsed().as_secs_f64()}));
    Ok(())
}

fn evaluate(public: &Path, output: &Path) -> Result<()> {
    let start = Instant::now();
    let settings = config(public)?;
    validate_archive(public, settings.context)?;
    let model = read_model(public)?;
    let key: CompressedServerKey = receive!(public, "server.bin");
    set_server_key(key.decompress());
    let rows: Vec<Vec<FheInt64>> = (0..settings.context).map(|i| {
        (0..8).map(|j| {
            let ct: FheInt64 = receive!(public, format!("embedding-{i}-{j}.bin"));
            Ok(ct)
        }).collect::<Result<Vec<_>>>()
    }).collect::<Result<_>>()?;
    let restore_seconds = start.elapsed().as_secs_f64();
    let mut journal = OpenOptions::new().create_new(true).append(true).open(output.join("operations.jsonl"))?;
    let mut progress = |phase: &str, done: usize, total: usize| {
        let event = json!({"phase":phase,"completed_in_phase":done,"total_in_phase":total,
                           "elapsed_seconds":start.elapsed().as_secs_f64()});
        writeln!(journal, "{event}").expect("progress journal write");
        journal.flush().expect("progress journal flush");
    };
    let forward_start = Instant::now();
    let logits = model::forward(&model, &rows, settings.profile, &mut progress, |phase, words| {
        let write_checkpoint = || -> Result<()> {
            for (i, ciphertext) in words.iter().enumerate() {
                send!(output, format!("checkpoint-{phase}-{i}.bin"), ciphertext);
            }
            File::create_new(output.join(format!("checkpoint-{phase}.complete")))?;
            Ok(())
        };
        write_checkpoint().expect("encrypted checkpoint write");
    });
    let forward_seconds = forward_start.elapsed().as_secs_f64();
    progress("logits-complete", 32, 32);
    // Diagnostic ciphertexts are written only when all logits are complete.
    for (i, ciphertext) in logits.iter().enumerate() {
        send!(output, format!("logit-{i}.bin"), ciphertext);
    }
    progress("selection", 0, 30);
    let selection_start = Instant::now();
    let (winner, indicators) = model::select(&logits);
    let selection_seconds = selection_start.elapsed().as_secs_f64();
    send!(output, "token.bin", &winner.token);
    send!(output, "score.bin", &winner.score);
    for (i, ciphertext) in indicators.iter().enumerate() {
        send!(output, format!("indicator-{i}.bin"), ciphertext);
    }
    progress("selection-complete", 30, 30);
    let bridge_start = Instant::now();
    progress("embedding-bridge", 0, 1);
    let (embedding, positioned, reuse) = model::bridge(&model, &winner.token, settings.context, settings.profile);
    for (i, (base, positioned)) in embedding.iter().zip(&positioned).enumerate() {
        send!(output, format!("selected-embedding-{i}.bin"), base);
        send!(output, format!("positioned-embedding-{i}.bin"), positioned);
    }
    send!(output, "reuse.bin", &reuse);
    progress("complete", 1, 1);
    println!("{}", json!({"restore_seconds":restore_seconds,"forward_seconds":forward_seconds,
        "selection_seconds":selection_seconds,"bridge_seconds":bridge_start.elapsed().as_secs_f64(),
        "evaluation_seconds":start.elapsed().as_secs_f64(),"intermediate_decryptions":0}));
    Ok(())
}

fn verify(public: &Path, trusted: &Path, output: &Path, diagnostics: bool) -> Result<Value> {
    let settings = config(public)?;
    let model = read_model(public)?;
    let fixture: TrustedFixture = serde_json::from_reader(File::open(trusted.join("fixture.json"))?)?;
    let client: ClientKey = receive!(trusted, "client.bin");
    if diagnostics {
        let mut differences = Vec::new();
        let mut exact = true;
        for i in 0..32 {
            let ct: FheInt64 = receive!(output, format!("logit-{i}.bin"));
            let actual: i64 = ct.decrypt(&client);
            exact &= actual == fixture.logits[i];
            differences.push((actual as f64 / 65536.0 - fixture.floats[i]).abs());
        }
        return Ok(json!({"exact":exact,"mae":differences.iter().sum::<f64>() / 32.0,
                        "max_error":differences.into_iter().fold(0.0_f64,f64::max)}));
    }
    let token: FheUint8 = receive!(output, "token.bin");
    let actual: u8 = token.decrypt(&client);
    let score: FheInt64 = receive!(output, "score.bin");
    let selected_score: i64 = score.decrypt(&client);
    assert!(actual == fixture.token && selected_score == fixture.logits[usize::from(actual)], "winner mismatch");
    for i in 0..32 {
        let word: FheBool = receive!(output, format!("indicator-{i}.bin"));
        assert!(word.decrypt(&client) == (i == usize::from(actual)), "one-hot mismatch");
    }
    let embedding = model.matrix("tokens");
    let positions = model.matrix("positions");
    let position = &positions[settings.context.min(15)];
    let row = &embedding[usize::from(actual)];
    let mut raw = 0i64;
    let q = model.matrix("qw");
    for i in 0..8 {
        let base: FheInt32 = receive!(output, format!("selected-embedding-{i}.bin"));
        let positioned: FheInt32 = receive!(output, format!("positioned-embedding-{i}.bin"));
        let base: i32 = base.decrypt(&client);
        let positioned: i32 = positioned.decrypt(&client);
        assert!(i64::from(base) == row[i] && i64::from(positioned) == row[i]+position[i], "embedding mismatch");
        raw += (row[i] + position[i]) * q[i][0];
    }
    let q_floor = raw.div_euclid(65536);
    let remainder = raw.rem_euclid(65536);
    let rounded = q_floor + i64::from(remainder > 32768 || remainder == 32768 && q_floor & 1 == 1);
    let sample: FheInt64 = receive!(output, "reuse.bin");
    let sample: i64 = sample.decrypt(&client);
    assert!(sample == rounded + model.vector("qb")[0], "reuse mismatch");
    Ok(json!({"exact":true,"token":actual,"score":selected_score,"float_token":fixture.float_token,
         "integer_token":fixture.token,"eos":usize::from(actual)==EOS,"one_hot_exact":true,
         "embedding_exact":true,"positional_exact":true,"reuse_exact":true}))
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    match args.as_slice() {
        [mode, public, trusted] if mode == "setup" => setup(Path::new(public), Path::new(trusted)),
        [mode, public, output] if mode == "evaluate" => evaluate(Path::new(public), Path::new(output)),
        [mode, public, trusted, output] if mode == "verify" || mode == "diagnostics" => {
            println!("{}", verify(Path::new(public), Path::new(trusted), Path::new(output), mode == "diagnostics")?);
            Ok(())
        }
        _ => Err("invalid Stage 7.6 role arguments".into()),
    }
}
