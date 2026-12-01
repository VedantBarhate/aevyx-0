use aevyx_tfhe_backend::{affine_lane, dot, round_even};
use serde::Deserialize;
use serde_json::json;
use std::{env, fs};
use std::path::Path;
use std::time::Instant;
use tfhe::prelude::*;
use aevyx_tfhe_backend::PARAMETERS;
use tfhe::{generate_keys, set_server_key, ConfigBuilder, FheInt64};

#[derive(Deserialize)]
struct Fixture {
    embedding: Vec<i64>,
    columns: Vec<Vec<i64>>,
    biases: Vec<i64>,
    expected_query: Vec<i64>,
    key: Vec<i64>,
    expected_dot: i64,
    value: i64,
    inverse_sqrt: i64,
    expected_weighted: i64,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = env::args_os().nth(1).ok_or("expected a public fixture JSON path")?;
    let path = Path::new(&path);
    let fixture: Fixture = serde_json::from_reader(fs::File::open(path)?)?;
    let phase = |name: &str| fs::write(path.with_file_name("phase"), name);
    assert_eq!(fixture.embedding.len(), 8);
    assert_eq!(fixture.key.len(), 8);
    assert_eq!(fixture.columns.len(), 8);
    assert_eq!(fixture.biases.len(), 8);
    assert_eq!(fixture.expected_query.len(), 8);
    phase("key-generation")?;
    let started = Instant::now();
    let (client, server) = generate_keys(ConfigBuilder::with_custom_parameters(PARAMETERS).build());
    set_server_key(server);
    let setup = started.elapsed().as_secs_f64();
    let encrypt = |x: i64| FheInt64::encrypt(x, &client);

    phase("signed-arithmetic")?;
    let a = encrypt(-21);
    let b = encrypt(8);
    let timed = |operation: &dyn Fn() -> FheInt64| {
        let start = Instant::now();
        let result = operation();
        (result, start.elapsed().as_secs_f64())
    };
    let operations: [(&str, &dyn Fn() -> FheInt64, i64); 5] = [
        ("add", &|| &a + &b, -13),
        ("subtract", &|| &a - &b, -29),
        ("scalar_multiply", &|| &a * -3i64, 63),
        ("multiply", &|| &a * &b, -168),
        ("square", &|| &a * &a, 441),
    ];
    let mut arithmetic_seconds = serde_json::Map::new();
    for (name, operation, expected) in operations {
        let (result, seconds) = timed(operation);
        let actual: i64 = result.decrypt(&client);
        assert!(actual == expected, "trusted diagnostic mismatch");
        arithmetic_seconds.insert(name.to_string(), json!(seconds));
    }

    phase("signed-rounding")?;
    let rounding_cases = [
        (-41, 4, -3), (-40, 4, -2), (-39, 4, -2), (-24, 4, -2), (-8, 4, 0),
        (8, 4, 0), (24, 4, 2), (40, 4, 2), ((1 << 40) + 32768, 16, 1 << 24),
    ];
    let started = Instant::now();
    let outputs: Vec<_> = rounding_cases.iter().map(|&(x, shift, _)| round_even(&encrypt(x), shift)).collect();
    let rounding_seconds = started.elapsed().as_secs_f64();
    for (ciphertext, (_, _, expected)) in outputs.iter().zip(rounding_cases) {
        let actual: i64 = ciphertext.decrypt(&client);
        assert!(actual == expected, "trusted diagnostic mismatch");
    }

    let mut report = json!({
        "security_parameter": "V1_4_PARAM_MESSAGE_2_CARRY_2_KS_PBS_TUNIFORM_2M128",
        "setup_seconds": setup,
        "arithmetic_seconds": arithmetic_seconds,
        "rounding_seconds": rounding_seconds,
        "exact": true,
        "rounding_cases": rounding_cases.len(),
        "threads": env::var("RAYON_NUM_THREADS").ok()
    });
    if env::args_os().nth(2).is_some_and(|arg| arg == "--arithmetic-only") {
        println!("{report}");
        return Ok(());
    }

    phase("frozen-query-affine")?;
    let embedding: Vec<_> = fixture.embedding.into_iter().map(encrypt).collect();
    let key: Vec<_> = fixture.key.into_iter().map(encrypt).collect();
    let started = Instant::now();
    let query: Vec<_> = fixture.columns.iter().zip(fixture.biases).map(|(weights, bias)| affine_lane(&embedding, weights, bias)).collect();
    let query_seconds = started.elapsed().as_secs_f64();
    let started = Instant::now();
    phase("private-dot")?;
    let score = round_even(&dot(&query, &key), 16);
    let dot_seconds = started.elapsed().as_secs_f64();
    let value = encrypt(fixture.value);
    let started = Instant::now();
    phase("weighted-attention")?;
    let scaled_score = round_even(&(&score * fixture.inverse_sqrt), 16);
    let weighted = round_even(&(&scaled_score * &value), 20);
    let weighted_seconds = started.elapsed().as_secs_f64();

    // Verify diagnostic ciphertexts only after their dependent evaluation completes.
    phase("trusted-verification")?;
    let actual_query: Vec<i64> = query.iter().map(|x| x.decrypt(&client)).collect();
    let actual_score: i64 = score.decrypt(&client);
    assert!(actual_query == fixture.expected_query, "query mismatch");
    assert!(actual_score == fixture.expected_dot, "dot mismatch");
    let actual_weighted: i64 = weighted.decrypt(&client);
    assert!(actual_weighted == fixture.expected_weighted, "weighted contribution mismatch");
    report["query_seconds"] = json!(query_seconds);
    report["dot_seconds"] = json!(dot_seconds);
    report["weighted_seconds"] = json!(weighted_seconds);
    println!("{report}");
    Ok(())
}
