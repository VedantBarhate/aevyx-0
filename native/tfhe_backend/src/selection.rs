use tfhe::prelude::*;
use tfhe::{FheBool, FheInt64, FheUint8};

const VOCABULARY: usize = 32;
const BOS: usize = 30;
pub const EOS: usize = 31;

pub struct Winner {
    pub score: FheInt64,
    pub token: FheUint8,
}

/// Strict comparison preserves the left record on ties. Leaves are in token-ID order.
pub fn select(logits: &[FheInt64; VOCABULARY]) -> Winner {
    let mut records: Vec<_> = logits
        .iter()
        .enumerate()
        .filter(|(id, _)| *id != BOS)
        .map(|(id, score)| Winner {
            score: score.clone(),
            token: FheUint8::encrypt_trivial(id as u8),
        })
        .collect();
    while records.len() > 1 {
        let size = records.len().div_ceil(2);
        let mut next = Vec::with_capacity(size);
        let mut current = records.into_iter();
        while let Some(left) = current.next() {
            let result = if let Some(right) = current.next() {
                let right_wins = right.score.gt(&left.score);
                Winner {
                    score: right_wins.if_then_else(&right.score, &left.score),
                    token: right_wins.if_then_else(&right.token, &left.token),
                }
            } else {
                left
            };
            next.push(result);
        }
        records = next;
    }
    records.pop().expect("31 eligible tokens")
}

pub fn one_hot(token: &FheUint8) -> [FheBool; VOCABULARY] {
    std::array::from_fn(|id| token.eq(id as u8))
}
