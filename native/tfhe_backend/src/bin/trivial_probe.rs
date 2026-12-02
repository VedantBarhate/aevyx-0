use aevyx_tfhe_backend::{model::{self, Model, Profile}, PARAMETERS};
use serde::Deserialize;
use serde_json::json;
use std::{env, fs::File};
use tfhe::prelude::*;
use tfhe::{generate_keys, set_server_key, ConfigBuilder, FheInt64};

#[derive(Deserialize)]
struct Fixture {
    embeddings: Vec<Vec<i64>>,
    logits: Vec<i64>,
    token: u8,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().skip(1).collect();
    let model: Model = serde_json::from_reader(File::open(&args[0])?)?;
    let fixture: Fixture = serde_json::from_reader(File::open(&args[1])?)?;
    let (client, server) = generate_keys(ConfigBuilder::with_custom_parameters(PARAMETERS).build());
    set_server_key(server);
    let rows: Vec<Vec<_>> = fixture.embeddings.iter().map(|row|
        row.iter().copied().map(FheInt64::encrypt_trivial).collect()).collect();
    let profile = Profile::Mixed;
    let logits = model::forward(&model, &rows, profile, |_,_,_| {}, |_,_| {});
    let (winner, indicators) = model::select(&logits);
    let (base, positioned, reuse) = model::bridge(&model, &winner.token, rows.len(), profile);
    let actual: Vec<i64> = logits.iter().map(|word| word.decrypt(&client)).collect();
    assert!(actual == fixture.logits, "trivial model logits differ");
    let token: u8 = winner.token.decrypt(&client);
    assert!(token == fixture.token, "trivial selector token differs");
    for (i, bit) in indicators.iter().enumerate() {
        assert!(bit.decrypt(&client) == (i == usize::from(token)), "trivial indicator differs");
    }
    let table = model.matrix("tokens");
    let positions = model.matrix("positions");
    let position = &positions[rows.len().min(15)];
    let row = &table[usize::from(token)];
    let q = model.matrix("qw");
    let mut acc = 0i64;
    for i in 0..8 {
        let a: i32 = base[i].decrypt(&client);
        let b: i32 = positioned[i].decrypt(&client);
        assert!(i64::from(a) == row[i] && i64::from(b) == row[i]+position[i], "trivial embedding differs");
        acc += i64::from(b) * q[i][0];
    }
    let floor = acc.div_euclid(65536);
    let remainder = acc.rem_euclid(65536);
    let expected = floor + i64::from(remainder > 32768 || remainder == 32768 && floor & 1 == 1)
        + model.vector("qb")[0];
    let actual: i64 = reuse.decrypt(&client);
    assert!(actual == expected, "trivial query witness differs");
    println!("{}", json!({"context":rows.len(),"exact":true,"input_mode":"trivial public ciphertext"}));
    Ok(())
}
