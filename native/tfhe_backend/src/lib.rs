pub use tfhe::shortint::parameters::v1_4::classic::tuniform::p_fail_2_minus_128::ks_pbs::V1_4_PARAM_MESSAGE_2_CARRY_2_KS_PBS_TUNIFORM_2M128 as PARAMETERS;

use tfhe::prelude::*;
use tfhe::FheInt64;

/// Arithmetic shift gives a floor quotient. Low bits encode a nonnegative remainder.
pub fn round_even(value: &FheInt64, shift: u32) -> FheInt64 {
    assert!((1..=62).contains(&shift));
    let quotient = value >> shift;
    let remainder = value & ((1i64 << shift) - 1);
    let half = 1i64 << (shift - 1);
    let odd = (&quotient & 1i64).ne(0i64);
    let increment = remainder.gt(half) | (remainder.eq(half) & odd);
    let adjustment = increment.if_then_else(&FheInt64::encrypt_trivial(1i64), &FheInt64::encrypt_trivial(0i64));
    quotient + adjustment
}

pub fn dot(left: &[FheInt64], right: &[FheInt64]) -> FheInt64 {
    assert!(!left.is_empty() && left.len() == right.len());
    let products: Vec<_> = left.iter().zip(right).map(|(a, b)| a * b).collect();
    products.iter().sum()
}

/// Use a magnitude product for negative public coefficients to avoid dense sign bits.
pub fn multiply_public(value: &FheInt64, coefficient: i64) -> FheInt64 {
    if coefficient < 0 && coefficient != i64::MIN {
        -(value * -coefficient)
    } else {
        value * coefficient
    }
}

pub fn affine_lane(input: &[FheInt64], weights: &[i64], bias: i64) -> FheInt64 {
    assert!(!input.is_empty() && input.len() == weights.len());
    let mut products = input.iter().zip(weights).map(|(a, b)| multiply_public(a, *b));
    let first = products.next().expect("nonempty inputs");
    let sum = products.fold(first, |acc, product| acc + product);
    round_even(&sum, 16) + bias
}

pub mod selection;

pub mod model;

pub mod generation;
