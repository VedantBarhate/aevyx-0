use aevyx_tfhe_backend::{generation::{self, Context, Sequence, MAX_STEPS}, model::{self, Model}, selection, PARAMETERS};
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::BTreeSet;
use std::env;
use std::fs::{self, File};
use std::io::{BufReader, BufWriter, Write};
use std::path::Path;
use std::time::Instant;
use tfhe::prelude::*;
use tfhe::safe_serialization::{safe_deserialize, safe_serialize};
use tfhe::{set_server_key, ClientKey, CompressedServerKey, ConfigBuilder, FheBool, FheInt32, FheInt64, FheUint8};

const LIMIT: u64 = 512 * 1024 * 1024;
const MODEL: &str = "e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94";
const CHECKPOINT: &str = "59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7";
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    version: u16,
    model_sha256: String,
    session: String,
    context: usize,
    steps: usize,
    profile: String,
}

#[derive(Deserialize)]
struct Fixture {
    rows: Vec<Vec<i32>>,
    integer: Value,
    integer_logits: Vec<Vec<i64>>,
    #[serde(default)]
    float_logits: Vec<Vec<f64>>,
    #[serde(default)]
    float64: Value,
}

fn request(path: &Path) -> Result<Request> {
    if !fs::symlink_metadata(path)?.file_type().is_file() || fs::metadata(path)?.len() > 4096 {
        return Err("invalid public request file".into());
    }
    let r: Request = serde_json::from_reader(File::open(path)?)?;
    if r.version != 1 || r.model_sha256 != MODEL || r.profile != "mixed"
        || !(1..=16).contains(&r.context) || !(1..=MAX_STEPS).contains(&r.steps)
        || r.session.len() != 32 || !r.session.bytes().all(|byte| byte.is_ascii_hexdigit())
    {
        return Err("unsupported generation request".into());
    }
    Ok(r)
}

fn read_model(path: &Path) -> Result<Model> {
    if fs::metadata(path)?.len() > 1024 * 1024 {
        return Err("oversized public model".into());
    }
    let m: Model = serde_json::from_reader(File::open(path)?)?;
    if m.checkpoint != CHECKPOINT || m.fractional != 16 || m.context_divisor != 16
        || m.activation_divisor != 8
    {
        return Err("unexpected public model metadata".into());
    }
    Ok(m)
}

fn filenames(length: usize) -> impl Iterator<Item=String> {
    (0..length).flat_map(|i| (0..8).map(move |j| format!("input-{i}-{j}.bin")))
}

fn validate(public: &Path, r: &Request) -> Result<()> {
    let mut allowed: BTreeSet<_> = filenames(r.context).collect();
    allowed.extend(["model.json".into(), "request.json".into(), "server.bin".into()]);
    for entry in fs::read_dir(public)? {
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
    ($dir:expr,$name:expr,$value:expr) => {{
        let mut writer = BufWriter::new(File::create_new($dir.join($name))?);
        safe_serialize($value, &mut writer, LIMIT)?;
        writer.flush()?;
    }};
}
macro_rules! receive {
    ($dir:expr,$name:expr) => {
        safe_deserialize(BufReader::new(File::open($dir.join($name))?), LIMIT)?
    };
}

fn keys() -> (ClientKey, CompressedServerKey) {
    let secret = ClientKey::generate(ConfigBuilder::with_custom_parameters(PARAMETERS).build());
    let public = CompressedServerKey::new(&secret);
    (secret, public)
}

fn setup(public: &Path, trusted: &Path, trivial_inputs: bool) -> Result<Value> {
    let start = Instant::now();
    let r = request(&public.join("request.json"))?;
    let f: Fixture = serde_json::from_reader(File::open(trusted.join("expected.json"))?)?;
    if f.rows.len() != r.context || f.rows.iter().any(|row| row.len() != 8) {
        return Err("unexpected trusted context shape".into());
    }
    let (secret, server) = keys();
    send!(trusted, "client.bin", &secret);
    send!(public, "server.bin", &server);
    if trivial_inputs { set_server_key(server.decompress()); }
    for (name, value) in filenames(r.context).zip(f.rows.into_iter().flatten()) {
        let ciphertext = if trivial_inputs { FheInt32::encrypt_trivial(value) }
            else { FheInt32::encrypt(value, &secret) };
        send!(public, name, &ciphertext);
    }
    Ok(json!({"key_generations":1,"input_encryptions":if trivial_inputs { 0 } else { r.context*8 },"seconds":start.elapsed().as_secs_f64()}))
}

fn evaluate(public: &Path, output: &Path) -> Result<Value> {
    let start = Instant::now();
    let r = request(&public.join("request.json"))?;
    validate(public, &r)?;
    let m = read_model(&public.join("model.json"))?;
    let server: CompressedServerKey = receive!(public, "server.bin");
    set_server_key(server.decompress());
    let inputs: Vec<Vec<FheInt32>> = (0..r.context).map(|i| {
        (0..8).map(|j| {
            let input: FheInt32 = receive!(public, format!("input-{i}-{j}.bin"));
            Ok(input)
        }).collect::<Result<_>>()
    }).collect::<Result<_>>()?;
    let context = Context::new(inputs)?;
    let mut journal = File::create_new(output.join("operations.jsonl"))?;
    let mut times = Vec::new();
    let mut last = Instant::now();
    let output_slot = |step, slot: &generation::Slot, logits: &[FheInt64; 32]| -> Result<()> {
        send!(output, format!("token-{step}.bin"), &slot.token);
        send!(output, format!("active-{step}.bin"), &slot.active);
        send!(output, format!("visible-{step}.bin"), &slot.visible);
        send!(output, format!("eos-{step}.bin"), &slot.eos);
        for (i, word) in logits.iter().enumerate() {
            send!(output, format!("logit-{step}-{i}.bin"), word);
        }
        Ok(())
    };
    let sequence = generation::generate(&m, context, r.steps, |step,length,phase,done,total| {
        let completed = step + usize::from(phase == "step-complete");
        if phase == "step-complete" {
            times.push(last.elapsed().as_secs_f64());
            last = Instant::now();
        }
        let record = json!({"step":step+1,"completed_iterations":completed,"context":length,
            "phase":phase,"completed_in_phase":done,"total_in_phase":total,
            "encrypted_context_coordinates":length*8,"output_ciphertexts":completed*36,
            "elapsed_seconds":start.elapsed().as_secs_f64()});
        writeln!(journal, "{record}").expect("write journal");
        journal.flush().expect("flush journal");
    }, |step,slot,logits| output_slot(step,slot,logits).expect("write encrypted result"))?;
    send!(output, "finished.bin", &sequence.finished);
    let report = json!({"version":1,"session":r.session,"completed_iterations":r.steps,
        "step_seconds":times,"seconds":start.elapsed().as_secs_f64(),
        "server_key_restores":1,"intermediate_client_calls":0,"intermediate_decryptions":0});
    serde_json::to_writer(File::create_new(output.join("response.json"))?, &report)?;
    Ok(report)
}

fn decode(sequence: Sequence, client: &ClientKey) -> Value {
    let slots: Vec<_> = sequence.slots.iter().map(|slot| {
        let token: u8 = slot.token.decrypt(client);
        json!({"token":token,"active":slot.active.decrypt(client),
               "visible":slot.visible.decrypt(client),"eos":slot.eos.decrypt(client)})
    }).collect();
    json!({"slots":slots,"finished":sequence.finished.decrypt(client)})
}

fn verify(public: &Path, trusted: &Path, output: &Path) -> Result<Value> {
    let r = request(&public.join("request.json"))?;
    let response: Value = serde_json::from_reader(File::open(output.join("response.json"))?)?;
    if response["session"] != r.session || response["version"] != 1
        || response["completed_iterations"] != r.steps
    {
        return Err("response metadata mismatch".into());
    }
    let secret: ClientKey = receive!(trusted, "client.bin");
    let f: Fixture = serde_json::from_reader(File::open(trusted.join("expected.json"))?)?;
    let slots = (0..r.steps).map(|i| {
        let token: FheUint8 = receive!(output, format!("token-{i}.bin"));
        let active: FheBool = receive!(output, format!("active-{i}.bin"));
        let visible: FheBool = receive!(output, format!("visible-{i}.bin"));
        let eos: FheBool = receive!(output, format!("eos-{i}.bin"));
        Ok(generation::Slot{token,active,visible,eos})
    }).collect::<Result<Vec<_>>>()?;
    let decoded = decode(Sequence {slots, finished:receive!(output,"finished.bin")}, &secret);
    let mut exact_logits = true;
    let mut errors = Vec::new();
    for step in 0..r.steps {
        for lane in 0..32 {
            let ciphertext: FheInt64 = receive!(output, format!("logit-{step}-{lane}.bin"));
            let value: i64 = ciphertext.decrypt(&secret);
            exact_logits &= value == f.integer_logits[step][lane];
            errors.push((value as f64 / 65536.0 - f.float_logits[step][lane]).abs());
        }
    }
    let mae = errors.iter().sum::<f64>() / errors.len() as f64;
    let max_error = errors.into_iter().fold(0.0_f64, f64::max);
    let trajectory_exact = decoded == f.integer;
    let float64_agrees = decoded == f.float64;
    Ok(json!({"exact":trajectory_exact && float64_agrees && exact_logits && mae <= 0.001 && max_error <= 0.01,
        "decoded":decoded,"trajectory_exact":trajectory_exact,"logits_exact":exact_logits,
        "float64_trajectory_agrees":float64_agrees,"mae":mae,"max_error":max_error}))
}

fn trivial(model_path: &Path, fixture_path: &Path) -> Result<Value> {
    let m = read_model(model_path)?;
    let f: Fixture = serde_json::from_reader(File::open(fixture_path)?)?;
    let (secret, key) = keys();
    set_server_key(key.decompress());
    let rows = f.rows.into_iter().map(|row| row.into_iter().map(FheInt32::encrypt_trivial).collect()).collect();
    let expected = f.integer_logits;
    let mut words = Vec::new();
    let mut lengths = Vec::new();
    let sequence = generation::generate(&m, Context::new(rows)?, expected.len(),
        |_,length,phase,_,_| { if phase == "step-complete" { lengths.push(length); } },
        |_,_,logits| words.push(logits.clone()))?;
    let decoded = decode(sequence, &secret);
    assert!(decoded == f.integer, "trajectory mismatch");
    for (step, logits) in words.iter().enumerate() {
        let clear: Vec<i64> = logits.iter().map(|ct| ct.decrypt(&secret)).collect();
        assert!(clear == expected[step], "logit mismatch");
    }
    Ok(json!({"exact":true,"mode":"public-trivial","decoded":decoded,"context_lengths":lengths}))
}

fn policies(path: &Path) -> Result<Value> {
    let m = read_model(path)?;
    let (secret, key) = keys();
    set_server_key(key.decompress());
    let table = m.matrix("tokens");
    let positions = m.matrix("positions");
    let mut context = Context::new((0..14).map(|i| table[i].iter()
        .map(|v| FheInt32::encrypt_trivial(*v as i32)).collect()).collect())?;
    let mut history: Vec<usize> = (0..14).collect();
    for id in [14,15,16,17] {
        let encrypted = FheUint8::encrypt_trivial(id as u8);
        context.append(model::token_embedding(&table, &encrypted));
        history.push(id);
        if history.len() > 16 { history.remove(0); }
        let rows = context.positioned(&positions);
        assert_eq!(rows.len(),history.len());
        for (p, row) in rows.iter().enumerate() {
            for (j, coordinate) in row.iter().enumerate() {
                let actual: i64 = coordinate.decrypt(&secret);
                assert!(actual == table[history[p]][j] + positions[p][j], "slide mismatch");
            }
        }
    }
    let mut paths = Vec::new();
    for (winners, expected) in [
        ([31,7,8],[true,false,false]), ([7,31,8],[true,true,false]), ([7,8,9],[true,true,true]),
    ] {
        let mut finished = FheBool::encrypt_trivial(false);
        let mut slots = Vec::new();
        for wanted in winners {
            let mut scores = [-50i64;32];
            scores[30] = 100;
            scores[wanted] = -1;
            if wanted == 7 { scores[8] = -1; }
            let ranked = selection::select(&scores.map(FheInt64::encrypt_trivial));
            let (slot, next) = generation::apply_eos(&finished, &ranked.token);
            slots.push(slot);
            finished = next;
        }
        let clear = decode(Sequence{slots,finished},&secret);
        let mut seen_eos = false;
        for (i, slot) in clear["slots"].as_array().unwrap().iter().enumerate() {
            let eos = expected[i] && winners[i] == 31;
            assert!(slot["active"] == expected[i] && slot["eos"] == eos);
            assert!(slot["visible"] == (expected[i] && !eos));
            assert!(slot["token"] == if expected[i] { winners[i] } else { 31 });
            seen_eos |= eos;
        }
        assert!(clear["finished"] == seen_eos);
        paths.push(clear);
    }
    Ok(json!({"exact":true,"slide_lengths":[14,15,16,16,16],"eos_paths":paths,"mode":"public-trivial"}))
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    let result = match args.as_slice() {
        [mode, a, b] if mode == "setup" || mode == "setup-trivial" =>
            setup(Path::new(a),Path::new(b),mode == "setup-trivial"),
        [mode, a, b] if mode == "evaluate" => evaluate(Path::new(a),Path::new(b)),
        [mode, a, b, c] if mode == "verify" => verify(Path::new(a),Path::new(b),Path::new(c)),
        [mode, a, b] if mode == "trivial" => trivial(Path::new(a),Path::new(b)),
        [mode, a] if mode == "policies" => policies(Path::new(a)),
        _ => Err("invalid autonomous role arguments".into()),
    }?;
    println!("{result}");
    Ok(())
}
