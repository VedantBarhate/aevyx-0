# Stage 10 final evaluation and release preparation

**Level 4 for research release preparation.** The final documentation, evaluation, source review, applicable regression and bounded application checks are complete. Stage 7 remains Level 5 for genuine private short-context integration, Stage 8 remains Level 3 for public-trivial autonomy, and Stage 9 remains Level 5 for local application integration. Stage 10 Level 5 requires the outstanding genuine private autonomous multi-token experiment.

## Preservation

The starting tree was clean on `main` at `67b9276`, with local tag `v0.9.0-beta.1` at HEAD and `origin` configured for `VedantBarhate/aevyx-0`. No remote tag state was inferred from the local tag. Rechecked the six Stage 1 data and tokenizer hashes, 128 preserved fingerprints, all 32 retained Stage 7.6 encrypted-logit digests and the inventory of 47 uniquely identified frozen selections. The source model reported 1,240 trainable parameters.

| Frozen artifact | SHA-256 |
| --- | --- |
| Aevyx-0R checkpoint | `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7` |
| Aevyx-0I Q16 archive | `e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94` |

The existing preflight rechecked the archives and refreshed ignored preservation summaries. The smoke helper refreshed its ignored Stage 9 per-mode output path. The authoritative tracked Stage 9 evidence remains intact, and the Stage 10 repeat was copied to its own run directory. No frozen weights, dataset files, backend source or historical tracked evidence were changed.

## What Stage 10 executed

| Check | Outcome |
| --- | --- |
| Full applicable Python suite | 192 collected, 192 passed, 0 failed, 0 skipped, 0 deselected. 151.53 s on Windows Python 3.12.10 and pytest 8.3.5. |
| Python coverage | Model, dataset and numerical reference tests, protocol and cancellation tests, and native CKKS integration, full trace and two-step generation. TFHE reference and archive tests in the Python suite exercise contracts and reference numerics. |
| Rust unit harness | Built against cached pinned release libraries and discovered zero Rust unit tests. A separate offline Cargo attempt started recompiling TFHE-rs and reached its 90-second build cap. Native Rust coverage comes from the public-trivial smoke. |
| Real application commands | Started the standalone server, rejected an unauthenticated capability request, verified authorized capability discovery and CLI preparation, and checked graceful spool cleanup. Preparation returned the trusted IDs 19 and 7. |
| Public-trivial native TFHE loopback | Fresh session, exact two-step output, 36.77 s native and 40.44 s job time, 248,852,480 B peak process-tree RSS. One key restore, zero intermediate client calls and zero intermediate decryptions. |
| Session and job controls | Existing HTTP tests exercised ownership, initialization, progress/result gating, cancellation, expiry and cleanup with a mock worker. Native TFHE success was verified separately. |
| Genuine private TFHE-rs | Reused Stage 7.6 evidence. No new private integrated or autonomous TFHE experiment was launched. |

The Windows test process used the established optional Triton import workaround and enabled the bounded native CKKS generation test. The whole Python suite plus the approximately 40-second public-trivial evaluator job, key setup and transport stayed under the 600-second native experiment allowance. Logs remain local and the sanitized public-trivial repeat is available as [compact evidence](../results/stage_10/stage10_checks.json).

## Historical results reused

The frozen architecture and exact Q16 rounding schedule, nine research-question outcomes, synthetic corpus evaluation, plaintext comparisons and training-only range regularization appear in the [main research report](AEVYX_Research_Report.md). The report consolidates the CKKS inference and client-assisted generation evidence, the failed OpenFHE comparison and conversion paths, the exact discrete 31-candidate selector, the Boolean arithmetic experiments, and the TFHE-rs native integration. The [benchmark tables](../results/stage_10/README.md) provide workload-specific accuracy, latency, memory and communication with source pointers. The [verification matrix](../results/stage_10/verification_coverage.csv) is the authoritative capability summary.

Stage 7.6 ran one private BOS-only prediction in 3,113.89 s, returned ID 19 and 32 exact Q16 logits, and verified the encrypted selected embedding and next-query reuse. Stage 8 verified the autonomous circuit on public-trivial ciphertexts. Stage 9 verified private CKKS transport at context 1 and 2 with IDs 19 and 7 and maximum absolute error 0.000339. This historical HTTP run was reused. Its application overhead and the separately verified public-trivial HTTP path are in the [Stage 9 evidence](stage_09_loopback_evidence.json).

## Security, dependency and release review

The [security source review](SECURITY.md) traces keys, plaintext, logs, result gating and scratch cleanup. It assumes a trusted local host and honest-but-curious evaluator. Remotely exposed service and hostile payloads require independent work.

The repository has no tracked project LICENSE or NOTICE at the reviewed baseline. No license was added. The Python requirements pin the application and research dependencies. The Rust manifest and lockfile pin TFHE-rs 1.4.3, whose installed crate metadata declares BSD-3-Clause-Clear. TenSEAL uses Apache-2.0, Microsoft SEAL MIT and OpenFHE BSD-2-Clause. These are a direct-dependency inventory, rather than a transitive license or artifact-provenance audit. A redistributed bundle needs an explicit project licensing decision, applicable dependency notices and an authorized channel for the pinned checkpoint. [TenSEAL license](https://github.com/OpenMined/TenSEAL/blob/main/LICENSE), [SEAL license](https://github.com/microsoft/SEAL/blob/main/LICENSE), [OpenFHE license](https://github.com/openfheorg/openfhe-development/blob/v1.6.1/LICENSE) and [TFHE-rs crate](https://github.com/zama-ai/tfhe-rs/blob/tfhe-rs-1.4.3/tfhe/Cargo.toml).

Installed Python distribution metadata recorded BSD-3-Clause for PyTorch 2.5.1+cpu, Uvicorn 0.27.0, HTTPX 0.28.1 and psutil 5.9.7, and MIT for PyYAML 6.0.1, pytest 8.3.5, FastAPI 0.115.12 and Pydantic 2.12.5. NumPy 1.26.4 carries a bundled license and third-party notices. Distribution-specific bundled code notices should accompany redistributed binaries where applicable.

Tracked path and private-key header scans found no private key, bearer-token file, compiled Rust archive or checkpoint at the reviewed HEAD. Ignore rules cover local toolchains, build outputs, checkpoints and runs. The repository intentionally tracks compact historical selections and summaries inside the ignored runs hierarchy. The research release is prepared for owner review. Inference from a clean clone depends on obtaining the matching checkpoint and building or preparing the selected backend. Earlier setup and stage commands remain in the baseline README via `git show 67b9276:README.md`. [Reproducibility](REPRODUCIBILITY.md).

## Recommendation

Recommend `v1.0.0-rc.1` as an explicitly qualified research prototype after owner review. Prioritize the [deferred two-token private run](DEFERRED_VALIDATION.md) before broader claims about autonomous generation. Context 16, native numerical coverage, private EOS and sliding, longer runs and independent cryptographic assessment remain open. No commits, tags or pushes were performed.
