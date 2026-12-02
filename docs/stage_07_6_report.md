# Stage 7.6 integration report

Stage 7.6 keeps Rust 1.90.0, TFHE-rs 1.4.3, the pinned secure CPU parameters and the frozen Q16 model. The working tree started clean on main at commit 2f36bb1 and local tag v0.7.0-beta.3. A read-only query confirmed the same remote main commit and found no matching remote tag. The task makes local code changes only. The prior 114 fingerprints and 14 Stage 7.4 snapshots matched. The frozen Q16 archive and the recomputed interval manifest matched for all context lengths from 1 through 16.

## Arithmetic profile and authorization

The bounded eight-thread mixed profile returned all eight frozen query coordinates exactly in 198.86 seconds. It batches ciphertext products, keeps 64-bit pre-round accumulators, and casts only the low remainder or parity bits for rounding. The attention residual uses a 32-bit signed addition after the interval proof. The corresponding forecast uses that query measurement and Stage 7.5 attention timing. It projects approximately 54 minutes at context 1 and 4.2 hours at context 16. These are estimates.

The separate proposed timeout limits are 7,200 seconds for the short case and 28,800 seconds for full context after short-context verification. Each run retains a 512 MiB guest reserve, a 384 MiB host reserve where sampled, an 8 GiB process-tree ceiling and a disk guard. Expected process memory is under 1 GiB and remains an estimate. The bounded query used about 147 MiB RSS, with more than 6.5 GiB guest memory and about 2.5 GiB host memory available at their sampled minima.

The prepared cases are stage_05/1-58/0 at length 1 and stage_05/16-471/0 at length 16. The integer and archived Float64 references agree on IDs 19 and 7 respectively. These are trusted reference outputs. The native evaluator does not receive them.

## Native evaluation protocol

The trusted setup creates a fresh TFHE-rs session and exports an allowlisted archive of encrypted embeddings, model parameters, public computation metadata and the compressed evaluation key. The separate evaluator receives only the public and encrypted-output directories. It evaluates the full encrypted graph and submits its logits directly to the existing selector. The encrypted ID drives a mux tree over quantized embeddings. The circuit adds the public position and evaluates one frozen query coordinate on the encrypted positioned embedding.

The trusted verifier runs after evaluation and checks final token, score, one-hot output, EOS, embedding, position and reuse. A separate diagnostic role then verifies final logits against the reference. No decrypted intermediate values return to the evaluator. The local process boundary assumes honest-but-curious execution.

The supervisor writes sampled runtime, RSS, RAM, swap, disk and CPU data alongside an append-only public phase journal. Ctrl+C interrupts the supervisor, which kills the evaluator process group and records cancellation. Ciphertext checkpoints are written for complete query, key, value, attention and feed-forward outputs. Final logits are retained for trusted diagnostics after full evaluation. Resume is unavailable. On interruption the private temporary key and fixture are cleaned up, so any retained ciphertext output serves as partial evidence. The same native session is used for all operations in a prediction.

The user declined timeouts beyond 600 seconds. The authorized run is a capped short-context attempt. A full-context run exceeds the granted budget and is gated. Level 3 for directly encrypted integer scores remains the verified classification until an actual integrated prediction completes.

## Bounded correctness evidence

The full Rust graph passed public-trivial TFHE-rs ciphertext tests at context lengths 1 and 16. Each test compared all 32 final logits to the independent Q16 reference. The selected ID drove the existing tournament, one-hot output, eight-coordinate embedding mux, positional addition and query reuse witness. Public-trivial ciphertexts carry public inputs, so these tests verify the circuit schedule and arithmetic. They contribute no private integrated-prediction coverage.

The independent plaintext corpus recheck covered all 31 natural fixtures and all 47 selection fixtures. Natural Q16 selected-token agreement with archived Float64 was 31/31, and maximum observed natural logit error was 0.00247603. These results have a separate denominator from the capped native attempt. The public archive negative test rejected a dummy client-key filename before doing model work.

## Matched query profiles

| Profile | Threads | Eight-lane query seconds | Evidence |
| --- | ---: | ---: | --- |
| Sequential affine with magnitude-and-negate | 4 | 328.03 | Stage 7.5 public-only frozen query |
| Batched affine with wide rounding | 8 | 212.43 | Stage 7.6 guarded frozen query |
| Batched affine with mixed-width rounding | 4 | 291.24 | Stage 7.6 guarded frozen query |
| Batched affine with mixed-width rounding | 8 | 198.86 | Stage 7.6 guarded frozen query |

All query outputs matched the independent integer reference. The separate tests use the same frozen input values. Stage 7.6 timings are trusted component measurements and Stage 7.5's baseline is its measured public evaluator phase. Eight threads and the mixed-width profile were selected for the capped run. The selected profile also verified the private dot in 137.19 seconds, the single weighted contribution in 23.67 seconds and 12 signed nearest-even checks in 19.74 seconds. The dot and weighted probes used separately encrypted frozen reference inputs.

After both thread profiles completed, the four-thread private dot took 180.18 seconds, the weighted contribution 25.56 seconds and the 12-case rounding batch 25.82 seconds. All passed. The updated eight-thread forward estimates use matched Stage 7.6 query and attention components plus the previous eight-thread scalar arithmetic samples.

| Context | Projected forward seconds | Projected forward hours |
| ---: | ---: | ---: |
| 1 | 2,942.72 | 0.82 |
| 4 | 4,952.29 | 1.38 |
| 8 | 7,631.73 | 2.12 |
| 12 | 10,311.17 | 2.86 |
| 16 | 12,990.60 | 3.61 |

The projection excludes selection, bridge, setup and verification. It is a planning estimate. Graph counts for all 16 context lengths are recorded separately from actual TFHE-rs bootstrapping counts, which were not measured. The updated estimates remain above 600 seconds even for the shortest case.

## Actual capped short-context run

The genuine private run used fresh encrypted embeddings from the frozen stage_05/1-58/0 fixture and the selected eight-thread mixed profile. Trusted setup wrote its client key to a private temporary directory. The evaluator received the allowlisted public archive and no expected result. It finished the encrypted query by 236.31 seconds on the evaluator clock, completed the first row's encrypted key, then stopped during value projection under the approved 600-second budget. The native process had a separate hard deadline reduced by elapsed trusted setup time. The orchestration recorded the outcome at 602.24 seconds, including supervisor polling and evidence collection.

The final sample before exit was at 596.80 seconds on the evaluator clock. Peak sampled process-tree RSS was 193,806,336 bytes, about 185 MiB. Minimum sampled guest and host available memory were about 6.74 GiB and 2.56 GiB. There was no guest swap use. The stop reason was the elapsed budget rather than a RAM or disk guard.

The encrypted query and key checkpoints retain 16 FheInt64 ciphertexts and individual SHA-256 hashes. The session file records the model identity, binary identity, public evaluation-key identity, thread count and profile. No private intermediates were decrypted. The temporary key was removed. The preserved checkpoints are evidence and cannot be resumed by the current workflow.

The evaluator produced no final private logits, selected token, private one-hot or EOS, or private embedding reuse witness. The trusted final verifier and diagnostic roles were never invoked for this attempt. The frozen 16-token private case was prepared and was not launched. The private native validation denominator is zero completed predictions. The complete public-trivial checks and independent plaintext metrics have separate denominators.

**Stage 7 remains at Level 3 for directly encrypted integer scores.** The local v0.7.0-beta.3 tag remains the relevant milestone. There is no new Level 4 or Level 5 tag recommendation. Stage 8 was not started and no commit or push was made.

## Final verification

The Windows suite passed 175 tests in 154.93 seconds, including opt-in Stage 6 native generation and eight new budget, guard and policy tests. The established Windows test command disabled the optional Triton import for that process. All 128 preservation entries and the 16 encrypted checkpoint digests matched. The process and scratch checks found no live Stage 7.6 evaluator and no remaining private temporary directories. Ruff and Git whitespace checks passed.

Implementation files include `native/tfhe_backend/src/model.rs`, the three independent roles in `native/tfhe_backend/src/bin/evaluator.rs`, and `experiments/crypto/stage76.py`. Native component and trivial-check sources are in `native/tfhe_backend/src/bin/mixed_probe.rs` and `native/tfhe_backend/src/bin/trivial_probe.rs`. Read the measurement and runtime evidence under `runs/stage_07_6`.

## One-hour finalization

The superseded extended short run was cancelled through the supervisor. It stopped in key-value and kept 16 encrypted checkpoint ciphertexts. The prelaunch cleanup check found zero remaining private directories and zero evaluator PIDs. The superseded Windows regression watcher was terminated. No context-16 run was launched.

**Short context (1 tokens).** Verified. Selected ID 19 (t), Q16 reference ID 19, Float64 reference ID 19. Native evaluation took 3107.48 seconds and the end-to-end run took 3113.89 seconds. Peak sampled process-tree RSS was 240.24 MiB. Intermediate decryptions were 0. The 32-logit exact check passed. Float64 mean absolute error was 5.31705897e-05, with maximum error 0.000179755131. The encrypted one-hot check passed. Encrypted EOS decoded to 0. The embedding, positional addition and query reuse checks passed. Retained 32 encrypted logits.

Level 5 is demonstrated for private short-context inference, including actual encrypted embedding and query reuse. Level 4 is also demonstrated on that scope. This result supports beginning experimental Stage 8 development.

The complete circuit passed the public-trivial context-16 schedule test. Genuinely private context-16 and broader native validation are deferred. No autonomous generation was run and Stage 8 was not started.

All 8 focused Stage 7.6 checks passed. The existing 175-test suite was preserved. Its full rerun was deferred under the one-hour limit. All 128 preservation entries matched at preflight.
