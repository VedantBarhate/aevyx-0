use crate::{multiply_public, round_even, selection};
use serde::Deserialize;
use std::collections::BTreeMap;
use tfhe::prelude::*;
use tfhe::{FheBool, FheInt32, FheInt64, FheUint8, FheUint16, FheUint32};

#[derive(Clone, Copy, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum Profile { Sequential, Batched, Mixed }

#[derive(Deserialize)]
pub struct Model {
    pub checkpoint: String,
    pub fractional: u32,
    pub context_divisor: u32,
    pub activation_divisor: u32,
    pub inverse_sqrt: i64,
    pub tensors: BTreeMap<String, serde_json::Value>,
}

impl Model {
    pub fn matrix(&self, key: &str) -> Vec<Vec<i64>> {
        serde_json::from_value(self.tensors[key].clone()).expect("verified model matrix")
    }

    pub fn vector(&self, key: &str) -> Vec<i64> {
        serde_json::from_value(self.tensors[key].clone()).expect("verified model vector")
    }
}

pub fn rescale(input: &FheInt64, shift: u32, profile: Profile) -> FheInt64 {
    if profile != Profile::Mixed {
        return round_even(input, shift);
    }
    assert!((1..=31).contains(&shift));
    let quotient = input >> shift;
    let odd_word = FheUint8::cast_from(quotient.clone());
    let odd = (&odd_word & 1u8).ne(0u8);
    let increment = if shift <= 16 {
        let mask = ((1u32 << shift) - 1) as u16;
        let low = FheUint16::cast_from(input.clone()) & mask;
        let half = 1u16 << (shift - 1);
        low.gt(half) | (low.eq(half) & odd)
    } else {
        let low = FheUint32::cast_from(input.clone()) & ((1u32 << shift) - 1);
        let half = 1u32 << (shift - 1);
        low.gt(half) | (low.eq(half) & odd)
    };
    quotient + FheInt64::cast_from(increment)
}

pub fn affine_lane(input: &[FheInt64], weights: &[i64], bias: i64, profile: Profile) -> FheInt64 {
    if profile == Profile::Sequential {
        return crate::affine_lane(input, weights, bias);
    }
    assert_eq!(input.len(), weights.len());
    let products: Vec<_> = input.iter().zip(weights).filter_map(|(value, &coefficient)| {
        match coefficient {
            0 => None,
            1 => Some(value.clone()),
            -1 => Some(-value),
            _ => Some(multiply_public(value, coefficient)),
        }
    }).collect();
    let sum: FheInt64 = products.iter().sum();
    rescale(&sum, 16, profile) + bias
}

pub fn dot(left: &[FheInt64], right: &[FheInt64], shift: u32, profile: Profile) -> FheInt64 {
    rescale(&crate::dot(left, right), shift, profile)
}

pub fn project(model: &Model, name: &str, row: &[FheInt64], profile: Profile) -> Vec<FheInt64> {
    let w = model.matrix(&format!("{name}w"));
    model.vector(&format!("{name}b")).iter().enumerate().map(|(j, bias)| {
        let column: Vec<_> = w.iter().map(|r| r[j]).collect();
        affine_lane(row, &column, *bias, profile)
    }).collect()
}

pub fn forward(
    model: &Model,
    input: &[Vec<FheInt64>],
    profile: Profile,
    mut progress: impl FnMut(&str, usize, usize),
    mut checkpoint: impl FnMut(&str, &[FheInt64]),
) -> [FheInt64; 32] {
    assert!((1..=16).contains(&input.len()) && input.iter().all(|row| row.len() == 8));
    assert!(model.fractional == 16 && model.context_divisor == 16 && model.activation_divisor == 8);
    let last = input.last().unwrap();
    progress("query", 0, 1);
    let q = project(model, "q", last, profile);
    checkpoint("query", &q);
    progress("query", 1, 1);
    let mut keys = Vec::with_capacity(input.len());
    let mut values = Vec::with_capacity(input.len());
    for (i, row) in input.iter().enumerate() {
        progress("key-value", i, input.len());
        let key = project(model, "k", row, profile);
        checkpoint(&format!("key-{i}"), &key);
        keys.push(key);
        let value = project(model, "v", row, profile);
        checkpoint(&format!("value-{i}"), &value);
        values.push(value);
    }
    progress("key-value", input.len(), input.len());
    let mut scores = Vec::with_capacity(input.len());
    for (i, key) in keys.iter().enumerate() {
        progress("attention-score", i, input.len());
        let qk = dot(key, &q, 16, profile);
        scores.push(rescale(&multiply_public(&qk, model.inverse_sqrt), 16, profile));
    }
    let summary: Vec<_> = (0..8).map(|j| {
        progress("weighted-value", j, 8);
        let column: Vec<_> = values.iter().map(|row| row[j].clone()).collect();
        dot(&scores, &column, 20, profile)
    }).collect();
    progress("attention-projection", 0, 1);
    let attention = project(model, "o", &summary, profile);
    let h: Vec<_> = last.iter().zip(&attention).map(|(x, y)| {
        if profile == Profile::Mixed {
            // The manifest bounds both operands and the sum within signed 32 bits.
            FheInt64::cast_from(FheInt32::cast_from(x.clone()) + FheInt32::cast_from(y.clone()))
        } else { x + y }
    }).collect();
    checkpoint("attention", &h);
    progress("feed-forward-up", 0, 1);
    let z = project(model, "up", &h, profile);
    let active: Vec<_> = z.iter().enumerate().map(|(i, x)| {
        progress("activation", i, z.len());
        x + rescale(&(x * x), 19, profile)
    }).collect();
    progress("feed-forward-down", 0, 1);
    let down = project(model, "down", &active, profile);
    let y: Vec<_> = h.iter().zip(&down).map(|(x, y)| x + y).collect();
    checkpoint("feed-forward", &y);
    progress("head", 0, 32);
    let w = model.matrix("headw");
    let b = model.vector("headb");
    std::array::from_fn(|i| {
        progress("head", i, 32);
        let column: Vec<_> = w.iter().map(|row| row[i]).collect();
        affine_lane(&y, &column, b[i], profile)
    })
}

/// Look up eight token-only Q16 coordinates under the active server key.
pub fn token_embedding(table: &[Vec<i64>], token: &FheUint8) -> Vec<FheInt32> {
    let controls: Vec<FheBool> = (0..5).map(|i| (token & (1u8 << i)).ne(0u8)).collect();
    (0..8).map(|j| {
        let mut lane: Vec<_> = table.iter().map(|row| FheInt32::encrypt_trivial(row[j] as i32)).collect();
        for control in &controls {
            lane = lane.chunks_exact(2).map(|pair| control.if_then_else(&pair[1], &pair[0])).collect();
        }
        lane.pop().unwrap()
    }).collect()
}

pub fn bridge(model: &Model, token: &FheUint8, length: usize, profile: Profile)
    -> (Vec<FheInt32>, Vec<FheInt32>, FheInt64)
{
    let table = model.matrix("tokens");
    let positions = model.matrix("positions");
    let position = &positions[length.min(15)];
    let coordinates = token_embedding(&table, token);
    let positioned: Vec<_> = coordinates.iter().zip(position).map(|(x, p)| x + *p as i32).collect();
    let widened: Vec<_> = positioned.iter().cloned().map(FheInt64::cast_from).collect();
    let query_column: Vec<_> = model.matrix("qw").iter().map(|r| r[0]).collect();
    let reuse = affine_lane(&widened, &query_column, model.vector("qb")[0], profile);
    (coordinates, positioned, reuse)
}

pub fn select(logits: &[FheInt64; 32]) -> (selection::Winner, [FheBool; 32]) {
    let winner = selection::select(logits);
    let indicators = selection::one_hot(&winner.token);
    (winner, indicators)
}
