# Stage 7.5 TFHE-rs verification report

Stage 7 remains at Level 3 for OpenFHE selection from directly encrypted integer scores. The isolated eight-lane radix query has verified native public-only evidence. The frozen checkpoint and all 114 prior artifact fingerprints matched.

## Environment and build

The existing WSL2 guest is x86-64 with AVX2, six physical cores, 12 logical CPUs, 7.4 GiB memory and 113 GiB free on the workspace drive at inspection. Neither Cargo nor rustc was found on the Windows or WSL PATH. The default WSL Rust and Cargo tool directories were absent. The Stage 7.5 spec requires approval before installation.

The approved installation used the official rustup shell installer with `--profile minimal --default-toolchain 1.90.0 --no-modify-path`. RUSTUP_HOME and CARGO_HOME pointed to separate workspace-local directories under the ignored Stage 7.5 run folder. The process uses the workspace-local Cargo binary directly. Cargo 1.90.0 resolved a lockfile for the exact TFHE-rs 1.4.3 CPU integer dependency. Rust 1.90.0 built the release target on x86_64-unknown-linux-gnu with the integer feature. The first successful release build took 21m 53s including fetch and compilation. The observed rustc sample reached 3,142,004 KiB RSS with no guest swap use at that sample. The tagged crate manifest declares Rust 1.84 as its minimum. [Official rustup installer](https://rustup.rs/) and [TFHE-rs 1.4.3 manifest](https://github.com/zama-ai/tfhe-rs/blob/tfhe-rs-1.4.3/tfhe/Cargo.toml).

## Prepared source and next gates

The isolated Rust scaffold has a signed nearest-even rescale, a public-coefficient affine lane and encrypted dot product. The first smoke probe evaluates the eight-lane frozen query then passes its ciphertexts directly into an eight-term dot product with a separately encrypted reference key. It checks final diagnostic outputs only after their dependent evaluation. The Python orchestration prepares the frozen public fixture and reuses the previous WSL process guard. The pinned Rust crate compiled successfully. The first benchmark launch exited before native evaluation when WSL treated a Windows manifest path as a literal filename. The Stage 7.5 launcher now converts the manifest paths without changing the archived data.

The selected candidate is `V1_4_PARAM_MESSAGE_2_CARRY_2_KS_PBS_TUNIFORM_2M128`. The tagged source records LWE dimension 918, GLWE dimension 1, polynomial size 2048, message and carry moduli 4, and TUniform bounds 45 and 17. Classic PBS uses base log 23 and one level. Key switching uses base log 4 and four levels. The source reports a per-PBS log2 failure estimate of -129.581. This is a release parameter record. Effective runtime parameters and cumulative failure estimates still require a native run and operation counts. [TFHE-rs 1.4.3 parameter source](https://github.com/zama-ai/tfhe-rs/blob/tfhe-rs-1.4.3/tfhe/src/shortint/parameters/v1_4/classic/tuniform/p_fail_2_minus_128/ks_pbs.rs).

The guarded probes test signed arithmetic, exact rounding, frozen affine, private dot and weighted attention. These measurements gate a complete transformer trace. Public-only evaluation, native integration, encrypted embedding lookup and Stage 8 readiness remain open.

## Native outcome and gate

All eight frozen query outputs matched the Q16 reference in a fresh public-only evaluator. Evaluation took 328.03 seconds with about 0.21 GiB peak process-tree RSS. The 30,146,955-byte compressed key remained within the measured host and guest reserves. The client checked the result after the worker exited. The initial combined probe reached the 600-second guard in the private-dot phase and returned no verified combined output. [Native benchmarks](radix_transformer_benchmarks.md).

An affine-only projection already exceeds the complete-inference budget by about 6.6 times at context 1 and 23 times at context 16. These figures scale actual query cost by public affine operation counts and do not measure full-model latency. The same-width complete transformer run stays gated. The next justified experiment is a same-context mixed-width affine and dot using the proven interval widths, with native batched ciphertext accumulation. This directly targets 32 radix blocks being used for words whose proven widths are often closer to 20 signed bits. The candidate must reproduce the same rounding, carry and signed overflow behavior before its cost can justify an integrated run.

The standalone TFHE-rs tournament also passed two 31-candidate fixtures. It excluded BOS in the BOS-highest fixture, returned EOS there, and retained the lower eligible ID in the tie fixture. This new selector supports the required policy in the radix context. Its verification is separate from the public-only query trial and direct ciphertext handoff from model output remains unverified.

A bounded attention fallback used separately encrypted frozen query, key and value references under one TFHE-rs key. It verified the exact private eight-term dot in 164.02 seconds and one normalized weighted-value contribution in 28.86 seconds. It did not reuse the public query worker's ciphertexts. The primitive comparison and this fallback do not constitute direct transformer-to-selector evidence.

The verified query, private attention and selector measurements support the no-go decision for the current uniformly 64-bit design under the 600-second budget. The classification remains **Level 3 for directly encrypted integer scores**. There is no native complete transformer result, integrated encrypted token, encrypted embedding lookup, or characterized cross-step ciphertext reuse. The current experimental Git milestone remains v0.7.0-beta.1. Stage 8 was not started.

The trusted status and reference command is `python -m scripts.encrypted_radix_predict --prompt "the cat" --verify-reference`. On that prompt the two reference models both selected token 4. The command reports the native inference gate and prints no synthetic encrypted prediction.

The final measured-component forward projection is about 1.33 hours at context 1 and 5.66 hours at context 16, before the roughly 52-second selector or protocol overhead. This is about 8 and 34 times the inherited budget. Per-layer signed widths and batched accumulation are the next concrete design gate. The current result provides no basis for resuming an autonomous generation run.

## Reproduction and measurements

Run `python -m experiments.crypto.stage75 --prepare` in the existing Python environment to verify the preserved files and prepare the frozen fixture. Use the locally installed Rust binaries from WSL for the release build.

```bash
export RUSTUP_HOME="$PWD/runs/stage_07_5/rustup"
export CARGO_HOME="$PWD/runs/stage_07_5/cargo"
export PATH="$CARGO_HOME/bin:$PATH"
cargo build --release --locked --manifest-path native/tfhe_backend/Cargo.toml --bins
py=runs/stage_07/environment/openfhe-1.6/bin/python
RAYON_NUM_THREADS=4 "$py" -m experiments.crypto.stage75 --public-affine
RAYON_NUM_THREADS=4 "$py" -m experiments.crypto.stage75 --dot-only
RAYON_NUM_THREADS=4 "$py" -m experiments.crypto.stage75 --selector
"$py" -m experiments.crypto.stage75 --arithmetic-only 4
"$py" -m benchmarks.radix_transformer
```

The public affine and fused-dot trials used optimized Rust leaf binaries compiled against the locked release artifacts. The probe evidence records each binary's SHA-256. The follow-up Cargo invocation invalidated dependency timestamps on the mounted workspace, so the already-built release libraries were reused for the measured leaf binaries. The first workspace-local rustup command installed successfully, but its follow-up Rust path failed to resolve. Running the build through a WSL script corrected that path.

The native arithmetic profiles used 1, 2, 4 and 8 Rayon threads, serialized to avoid concurrent native workload. Every profile passed signed add, subtract, scalar and private multiplication, square and all nine rounding checks. Private multiplication improved from 61.51 seconds at one thread to 15.17 seconds at eight. The full-forward projection still uses the measured four-thread complete primitives.

## Final verification

The Windows regression suite passed all 167 tests in 141.74 seconds, including the opt-in Stage 6 native generation tests and seven new radix orchestration tests. The test process disabled the optional Triton import using the established Windows workaround. All 114 previously preserved fingerprints matched, along with 14 additional Stage 7.4 result snapshots. Ruff and Git whitespace checks passed. No commit or push was made.
