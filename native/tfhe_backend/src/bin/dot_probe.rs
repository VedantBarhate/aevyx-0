use aevyx_tfhe_backend::{dot, round_even, PARAMETERS};
use serde::Deserialize;
use serde_json::json;
use std::fs::{self, File};
use std::path::Path;
use std::time::Instant;
use tfhe::prelude::*;
use tfhe::{generate_keys, set_server_key, ConfigBuilder, FheInt64};

#[derive(Deserialize)]
struct Fixture {
    expected_query: Vec<i64>,
    key: Vec<i64>,
    value: i64,
    inverse_sqrt: i64,
    expected_dot: i64,
    expected_weighted: i64,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args_os().nth(1).ok_or("expected public fixture path")?;
    let path = Path::new(&path);
    let fixture: Fixture = serde_json::from_reader(File::open(path)?)?;
    let phase = |name: &str| fs::write(path.with_file_name("phase"), name);
    phase("key-generation")?;
    let setup = Instant::now();
    let (client, server) = generate_keys(ConfigBuilder::with_custom_parameters(PARAMETERS).build());
    set_server_key(server);
    let setup_seconds = setup.elapsed().as_secs_f64();
    let encrypt = |value| FheInt64::encrypt(value, &client);
    let query: Vec<_> = fixture.expected_query.into_iter().map(encrypt).collect();
    let key: Vec<_> = fixture.key.into_iter().map(encrypt).collect();
    let value = encrypt(fixture.value);

    phase("private-dot")?;
    let started = Instant::now();
    let score = round_even(&dot(&query, &key), 16);
    let dot_seconds = started.elapsed().as_secs_f64();
    phase("weighted-attention")?;
    let started = Instant::now();
    let scaled = round_even(&(&score * fixture.inverse_sqrt), 16);
    let weighted = round_even(&(&scaled * &value), 20);
    let weighted_seconds = started.elapsed().as_secs_f64();

    phase("trusted-verification")?;
    let actual_dot: i64 = score.decrypt(&client);
    let actual_weighted: i64 = weighted.decrypt(&client);
    assert!(actual_dot == fixture.expected_dot, "dot mismatch");
    assert!(actual_weighted == fixture.expected_weighted, "weighted contribution mismatch");
    println!("{}", json!({
        "setup_seconds": setup_seconds,
        "dot_seconds": dot_seconds,
        "weighted_seconds": weighted_seconds,
        "input_origin": "separately encrypted frozen reference query, key and value",
        "exact": true
    }));
    Ok(())
}
