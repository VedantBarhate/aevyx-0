use aevyx_tfhe_backend::selection::{one_hot, select, EOS};
use serde_json::json;
use std::time::Instant;
use tfhe::prelude::*;
use aevyx_tfhe_backend::PARAMETERS;
use tfhe::{generate_keys, set_server_key, ConfigBuilder, FheInt64};

fn main() {
    let setup = Instant::now();
    let (client, server) = generate_keys(ConfigBuilder::with_custom_parameters(PARAMETERS).build());
    set_server_key(server);
    let setup_seconds = setup.elapsed().as_secs_f64();
    let mut reports = Vec::new();
    for (name, expected) in [("excluded-bos-eos", EOS), ("lower-id-tie", 3)] {
        let mut values = [-640i64; 32];
        values[30] = 991;
        values[31] = -128;
        if expected == 3 {
            values[3] = values[31];
        }
        let logits = values.map(|x| FheInt64::encrypt(x, &client));
        let start = Instant::now();
        let winner = select(&logits);
        let selection_seconds = start.elapsed().as_secs_f64();
        let start = Instant::now();
        let indicators = one_hot(&winner.token);
        let indicator_seconds = start.elapsed().as_secs_f64();
        let actual: u8 = winner.token.decrypt(&client);
        let score: i64 = winner.score.decrypt(&client);
        let mask: [bool; 32] = indicators.map(|bit| bit.decrypt(&client));
        assert!(usize::from(actual) == expected, "selected token mismatch");
        assert!(score == values[expected], "selected score mismatch");
        assert!(mask == std::array::from_fn(|id| id == expected), "one-hot mismatch");
        reports.push(json!({
            "fixture": name,
            "selection_seconds": selection_seconds,
            "indicator_seconds": indicator_seconds,
            "eos": mask[EOS],
            "exact": true
        }));
    }
    println!("{}", json!({"setup_seconds": setup_seconds, "cases": reports}));
}
