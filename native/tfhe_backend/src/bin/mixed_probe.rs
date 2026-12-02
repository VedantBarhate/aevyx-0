use aevyx_tfhe_backend::{model::{affine_lane, dot, rescale, Profile}, PARAMETERS};
use serde::Deserialize;
use serde_json::json;
use std::{env, fs::File, time::Instant};
use tfhe::prelude::*;
use tfhe::{generate_keys, set_server_key, ConfigBuilder, FheInt64};

#[derive(Deserialize)]
struct Fixture {
    embedding: Vec<i64>, columns: Vec<Vec<i64>>, biases: Vec<i64>,
    expected_query: Vec<i64>, key: Vec<i64>, expected_dot: i64,
    value: i64, inverse_sqrt: i64, expected_weighted: i64,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().skip(1).collect();
    let fixture: Fixture = serde_json::from_reader(File::open(&args[0])?)?;
    let profile: Profile = serde_json::from_value(json!(&args[1]))?;
    let (client, server) = generate_keys(ConfigBuilder::with_custom_parameters(PARAMETERS).build());
    set_server_key(server);
    let encrypt = |x| FheInt64::encrypt(x, &client);
    let start = Instant::now();
    if args[2] == "query" {
        let input: Vec<_> = fixture.embedding.into_iter().map(encrypt).collect();
        let output: Vec<_> = fixture.columns.iter().zip(fixture.biases)
            .map(|(w,b)| affine_lane(&input,w,b,profile)).collect();
        let seconds = start.elapsed().as_secs_f64();
        let actual: Vec<i64> = output.iter().map(|ct| ct.decrypt(&client)).collect();
        assert!(actual == fixture.expected_query, "frozen query mismatch");
        println!("{}", json!({"seconds":seconds,"exact":true,"lanes":actual.len()}));
    } else {
        let a: Vec<_> = fixture.expected_query.into_iter().map(encrypt).collect();
        let b: Vec<_> = fixture.key.into_iter().map(encrypt).collect();
        let score = dot(&a,&b,16,profile);
        let dot_seconds = start.elapsed().as_secs_f64();
        let start = Instant::now();
        let scaled = rescale(&(&score * fixture.inverse_sqrt),16,profile);
        let weighted = rescale(&(&scaled * encrypt(fixture.value)),20,profile);
        let weighted_seconds = start.elapsed().as_secs_f64();
        let start = Instant::now();
        for shift in [16,19,20] {
            let half = 1i64 << (shift - 1);
            for (clear, expected) in [(-half,0), (-3 * half,-2), (3 * half,2), (5 * half,2)] {
                let actual: i64 = rescale(&encrypt(clear),shift,profile).decrypt(&client);
                assert!(actual == expected, "rounding mismatch");
            }
        }
        let rounding_seconds = start.elapsed().as_secs_f64();
        let got_dot: i64 = score.decrypt(&client);
        let got_weighted: i64 = weighted.decrypt(&client);
        assert!(got_dot == fixture.expected_dot && got_weighted == fixture.expected_weighted, "attention mismatch");
        println!("{}", json!({"dot_seconds":dot_seconds,"weighted_seconds":weighted_seconds,
                              "rounding_seconds":rounding_seconds,"rounding_cases":12,"exact":true}));
    }
    Ok(())
}
