use crate::{model::{self, Model, Profile}, selection::{self, EOS}};
use tfhe::prelude::*;
use tfhe::{FheBool, FheInt32, FheInt64, FheUint8};

pub const MAX_STEPS: usize = 3;
const MAX_CONTEXT: usize = 16;

pub struct Context {
    token_only: Vec<Vec<FheInt32>>,
}

impl Context {
    pub fn new(token_only: Vec<Vec<FheInt32>>) -> Result<Self, &'static str> {
        if !(1..=MAX_CONTEXT).contains(&token_only.len())
            || token_only.iter().any(|row| row.len() != 8)
        {
            return Err("invalid encrypted embedding shape");
        }
        Ok(Self { token_only })
    }

    pub fn len(&self) -> usize {
        self.token_only.len()
    }

    pub fn append(&mut self, embedding: Vec<FheInt32>) {
        assert_eq!(embedding.len(), 8);
        if self.token_only.len() == MAX_CONTEXT {
            self.token_only.remove(0);
        }
        self.token_only.push(embedding);
    }

    pub fn positioned(&self, positions: &[Vec<i64>]) -> Vec<Vec<FheInt64>> {
        self.token_only.iter().zip(positions).map(|(row, position)| {
            row.iter().zip(position).map(|(code, offset)| {
                FheInt64::cast_from(code.clone()) + *offset
            }).collect()
        }).collect()
    }
}

pub struct Slot {
    pub token: FheUint8,
    pub active: FheBool,
    pub visible: FheBool,
    pub eos: FheBool,
}

pub fn apply_eos(finished: &FheBool, winner: &FheUint8) -> (Slot, FheBool) {
    let active = !finished;
    let is_eos = winner.eq(EOS as u8);
    let eos = &active & &is_eos;
    let visible = &active & !&is_eos;
    let next = finished | &eos;
    let token = active.if_then_else(winner, &FheUint8::encrypt_trivial(EOS as u8));
    (Slot { token, active, visible, eos }, next)
}

pub struct Sequence {
    pub slots: Vec<Slot>,
    pub finished: FheBool,
}

pub fn generate(
    model: &Model,
    mut context: Context,
    steps: usize,
    mut progress: impl FnMut(usize, usize, &str, usize, usize),
    mut completed: impl FnMut(usize, &Slot, &[FheInt64; 32]),
) -> Result<Sequence, &'static str> {
    if !(1..=MAX_STEPS).contains(&steps) {
        return Err("invalid public generation budget");
    }
    let table = model.matrix("tokens");
    let positions = model.matrix("positions");
    let mut finished = FheBool::encrypt_trivial(false);
    let mut slots = Vec::with_capacity(steps);
    for step in 0..steps {
        let length = context.len();
        let rows = context.positioned(&positions);
        let logits = model::forward(model, &rows, Profile::Mixed,
            |phase, done, total| progress(step, length, phase, done, total), |_,_| {});
        progress(step, length, "selection", 0, 30);
        let winner = selection::select(&logits);
        let (slot, next) = apply_eos(&finished, &winner.token);
        progress(step, length, "embedding", 0, 8);
        context.append(model::token_embedding(&table, &slot.token));
        finished = next;
        completed(step, &slot, &logits);
        progress(step, length, "step-complete", 1, 1);
        slots.push(slot);
    }
    Ok(Sequence { slots, finished })
}
