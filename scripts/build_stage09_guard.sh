#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_HOME="$PWD/runs/stage_07_5/rustup"
export CARGO_HOME="$PWD/runs/stage_07_5/cargo"
export PATH="$CARGO_HOME/bin:$PATH"
deps="$PWD/native/tfhe_backend/target/release/deps"
archives=("$deps"/libtfhe-*.rlib)
test "${#archives[@]}" = 1
rustc --edition 2021 --crate-name trivial_guard -C opt-level=3 \
    -L "dependency=$deps" --extern "tfhe=${archives[0]}" \
    native/tfhe_backend/src/bin/trivial_guard.rs -o runs/stage_08/trivial_guard