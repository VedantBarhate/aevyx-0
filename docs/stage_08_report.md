# Stage 8 verification report

Stage 8 builds on the Stage 7.6 Level 5 private short-context inference result. The Stage 8 preflight verifies the frozen checkpoint, the Q16 archive, all 128 prior preservation entries and the 32 encrypted Stage 7.6 logit digests. Work began on main at commit 8fcbc4f with local tag v0.7.0-rc.1. No model training or cryptographic backend changes were made.

## Implementation and bounded validation

The existing TFHE-rs 1.4.3 backend now runs a fixed public number of full forward passes and tournaments with one compatible server session. Token-only state is repositioned for each pass. The oblivious EOS latch masks later slots and keeps a deterministic encrypted dummy context update. The secret key and reference outputs remain with trusted roles. [Generation](autonomous_generation.md), [context](encrypted_context_management.md) and [security boundary](autonomous_generation_security.md).

The Rust public-trivial tests matched all logits and the exact decoded trajectory for budgets 1, 2 and 3. The resulting context lengths were [1], [1, 2] and [1, 2, 3]. Further public-trivial tests covered positions across the transitions 14, 15, 16, 16, 16 and checked structural BOS exclusion, lower-ID ties, first-step EOS, second-step EOS and no EOS. These inputs are public and do not establish private generation.

The independent plaintext tests matched Q16 and Float64 on 31 of 31 complete two-step trajectories. The prepared private fixture starts at BOS and predicts `th` in both references. [Benchmark evidence and deferred plan](autonomous_generation_benchmarks.md).

## Completion and deferred validation

Stage 8 is implementation-complete at **Level 3 for multi-step public-trivial ciphertext generation**. Private multi-token verification remains pending. The proposed three-hour private experiment was deferred before launch. No private Stage 8 token sequence or private Stage 8 runtime, memory or numerical measurements were collected.

The Stage 9 handoff covers experimental client/server deployment of the verified public-trivial protocol. [Stage 9 deployment handoff](stage_09_deployment_handoff.md).

### Deferred to Stage 10

- Private two-token autonomous generation
- Private full-context transformer inference
- Broader native numerical validation
- Long-sequence generation
- Performance optimization

Private EOS and sliding-window coverage remain part of broader native validation. Independent security evaluation remains open. No Stage 8.x work or Stage 9 deployment was started.

## Independent public-trivial protocol evidence

The separate evaluator restored its server key once, ran two complete public-trivial iterations, and returned the exact encrypted slot trajectory for trusted checks after exit. It reported zero intermediate client calls and zero intermediate decryptions. Its ciphertext logit diagnostics matched all 64 Q16 codes. The policy test rejected a public archive containing a dummy client-key filename before evaluating anything. The public-trivial evaluator took 19.67 seconds, including 9.02 and 9.40 seconds for the steps, and peaked at about 246.7 MiB process-tree RSS. These timings describe public-trivial execution.

## Automated regression

All 187 Windows tests passed in 141.33 seconds, including the 175 preserved tests and 12 new Stage 8 tests. The suite included opt-in Stage 6 native generation and used the established process-local Triton workaround. Ruff and Git whitespace checks passed. No commit or push was made.
