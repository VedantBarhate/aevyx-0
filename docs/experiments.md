# Experiment log

## AE0-S1-001

| Field | Record |
| --- | --- |
| Objective | Verify deterministic corpus generation, sentence isolation, tokenizer round trips, and shifted CPU batches |
| Configuration | `configs/aevyx0.yaml`, seed 42, 5,000 sentences, 80/10/10 split, 32 IDs, context 16, stride 1 |
| Hardware | AMD Ryzen 5 5600H, 12 logical CPUs, 16 GB class memory (16,473,489,408 bytes visible), CPU execution |
| Software | 64-bit Windows 11 build 26300, Python 3.12.10, PyTorch 2.5.1+cpu, NumPy 1.26.4, PyYAML 6.0.1, pytest 8.3.5 |
| Results | 28 tests passed in 9.89 seconds, zero duplicates or split overlap, all recorded data checksums verified |
| Observations | Each of the eight categories appears in all splits. The fixed tokenizer supports 30 text symbols, of which 29 occur in the corpus. |
| Limitations | Coverage tests use shared templates and vocabulary. Python 3.11 setup is documented. Verification used the available Python 3.12 interpreter. |
| Reproducibility | Tests generated two independent copies with the same seed and compared raw, split, metadata, and tokenizer bytes by SHA-256. The [Stage 1 report](stage_01_report.md) records reference hashes and exact counts. |

Run from the repository root with the selected Python environment:

```powershell
python -m scripts.generate_corpus
python -m scripts.prepare_dataset
python -m scripts.inspect_dataset
python -m scripts.test_tokenizer_demo
python -m pytest -v
```

## Stage 2 experiments

All Stage 2 experiments used the CPU on the AMD Ryzen 5 5600H Windows 11 runner, Python 3.12.10, and PyTorch 2.5.1+cpu. The [verification report](stage_02_report.md) records the complete settings, numerical ranges, hashes, and generated text.

### AEVYX-S2-001 — Architecture validation

Ran `python -m scripts.inspect_model` followed by `python -m pytest -v tests/test_activations.py tests/test_attention.py tests/test_model.py`. Inspection counted 1,240 trainable parameters taking 4,960 raw Float32 bytes. All 15 targeted tests passed. They checked independently calculated attention, the quadratic values and derivatives, causal logits, finite gradients, and final-query equivalence at every context length.

### AEVYX-S2-002 — Controlled overfitting

Ran `python -m pytest -s -v tests/test_training.py::test_controlled_overfit`. With six 16-token windows from a repeated `<BOS>cat.<EOS>` stream, seed 42 and 200 AdamW steps, cross-entropy fell from 3.480874 to 0.177387 and accuracy reached 100%. This measures memorization of the six windows. Pytest printed a Windows access-violation trace from an optional Triton import during optimizer initialization. The process recovered and the test exited successfully using CPU PyTorch.

### AEVYX-S2-003 — Smoke training

Ran `python -m training.train --smoke` on 2,048 training windows and 1,024 validation windows. Two epochs processed 4,096 training windows in 128 updates. The online training loss was 3.286257 and 2.845795. Validation loss was 3.036868 and 2.708965, down from 3.479564 at initialization. Epoch 2 validation accuracy was 21.72%, perplexity 15.0137, and bits per character 3.9082. Epochs took 1.49 seconds total, with a peak working set of 262,795,264 bytes. The run wrote smoke-specific best and last checkpoints and a separate history.

A second run using `python -m training.train --smoke --run-dir runs/smoke-repeat --checkpoint-dir checkpoints/smoke-repeat` matched the original model weights, training and validation metrics, and sampled tensor ranges exactly.

### AEVYX-S2-004 — Full-corpus training

Ran `python -m training.train` with 148,820 training and 18,608 validation windows per epoch. The run completed 10 epochs, 46,510 updates, and 1,488,200 training-window visits. Training loss was 3.478710 at initialization and 1.603042 during the final epoch. Validation loss fell from 3.478175 to 1.605436, selecting epoch 10. Timed epoch passes took 481.84 seconds. Peak working set was 270,016,512 bytes. All sampled tensors were finite, and the largest pre-clipping gradient norm was 2.8186.

### AEVYX-S2-005 — Final evaluation

Ran `python -m training.evaluate --checkpoint checkpoints/aevyx0_best.pt --split test --output runs/full/test.json` after checkpoint selection. Evaluation over 297,216 tokens produced loss 1.598950, accuracy 49.87%, perplexity 4.9478, and 2.3068 bits per character. The maximum absolute difference between optimized and full logits was 4.578e-5 and passed the combined Float32 tolerances. The sampled logits ranged from -84.43 to 156.76.

Ran `python -m scripts.generate_text --prompt "the sky is" --max-new-tokens 24` and generated four additional prefixes with the same checkpoint and token budget. The output for `the sky is` was `the sky isead the trend the tre tr`. All samples, including malformed words and repetitions, are recorded in the [verification report](stage_02_report.md).

## Stage 3 experiments

| Experiment | Result |
| --- | --- |
| AEVYX-S3-001 | Verified and archived Stage 2 checkpoints and outputs. All 54 previous tests passed before implementation. |
| AEVYX-S3-002 | Reproduced original validation loss 1.6054 and measured context, generation, attention, ranges, margins and CPU timing. |
| AEVYX-S3-003 | Selected order 5 with smoothing 0.01 at validation loss 0.5769. |
| AEVYX-S3-004 | Aevyx-Ref best validation loss 1.4184 after 10 epochs. |
| AEVYX-S3-005 | Completed all five comparisons at epoch three. |
| AEVYX-S3-006 | Evaluated matched prompts across generation policies and fixed seeds. |
| AEVYX-S3-007 | Screened strengths at a fixed one-epoch budget and selected 0.01. |
| AEVYX-S3-008 | Range training completed 10 epochs with best validation loss 1.6055. |
| AEVYX-S3-009 | Completed the principal model comparison and CPU timing. |
| AEVYX-S3-010 | Selected Aevyx-0R with SHA-256 `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`. |

See the [Stage 3 verification report](stage_03_report.md) for training budgets, measured tables, numerical results, and the decision criteria.

## Stage 4 CKKS laboratory

| Experiment | Measured result |
| --- | --- |
| AEVYX-S4-001 | Native TenSEAL 0.3.16 on Windows CPU, 11 artifact hashes verified, and 91 tests passed. |
| AEVYX-S4-002 | All profiles exported public-only contexts. The basic serialized context was 35,476,021 bytes. |
| AEVYX-S4-003 | Basic length-eight round trip had maximum absolute error 2.530e-9. |
| AEVYX-S4-004 | Real encrypted arithmetic executed across all three profiles. |
| AEVYX-S4-005 | Dot products, widening and narrowing public projections, and affine operations returned ciphertexts. |
| AEVYX-S4-006 | Both exact polynomial formulations ran on ciphertext and consumed two moduli on the tested profiles. |
| AEVYX-S4-007 | Intermediate supported eight native repeated steps and accumulated error. Higher precision met the targets through seven steps in each repeated probe. |
| AEVYX-S4-008 | Measured row, flattened and feature layouts with 16, 1 and 8 ciphertexts respectively. |
| AEVYX-S4-009 | Each profile ran 40 frozen-model validation primitives and eight stress cases. |
| AEVYX-S4-010 | The basic profile exhausted its chain in both projection/polynomial compositions. Native SEAL chain indices were read directly in a supplemental square probe. |
| AEVYX-S4-011 | All spawned evaluators reported the absence of a secret key. Intermediate process accuracy missed a numerical target despite successful protocol execution. |
| AEVYX-S4-012 | Measured 195 length-specific benchmark rows and selected higher precision with row-wise packing. |

See the [Stage 4 verification report](stage_04_report.md) for timings, errors, memory, and the future depth estimate.

## Stage 5 encrypted inference

| Experiment | Measured result |
| --- | --- |
| AEVYX-S5-001 | Rechecked frozen model, corpus and prior checkpoint identities. The prior 91 tests passed. |
| AEVYX-S5-002 | Exported independently hashed Float64 client, original-reference and derived-decoder archives. |
| AEVYX-S5-003 to 004 | The original and fused NumPy references agreed with their comparison paths to maximum errors 3.638e-11 and 1.455e-11. |
| AEVYX-S5-005 | The 432-bit extended profile passed native TC128 parameter validation and executed eight successive squarings. |
| AEVYX-S5-006 | Native scalar broadcast consumed an extra level and did not preserve the carrier needed by chained projections. |
| AEVYX-S5-007 to 009 | Homogeneous biases and periodic 32-lane carriers yielded a complete encrypted graph at native depth eight. |
| AEVYX-S5-010 | 16/16 screening requests agreed with Float64 greedy selection. Maximum absolute logit error 4.572e-4. |
| AEVYX-S5-011 | Selected extended precision. Higher precision exhausted the chain at the fused branch. |
| AEVYX-S5-012 to 013 | The spawned public-only evaluator served 7 benchmark requests under one worker PID. Length-16 median warm end-to-end time was 59.31 s. |
| AEVYX-S5-014 | Verified test evidence, benchmark results, and frozen Stage 5 output artifacts. |

See the [Stage 5 verification report](stage_05_report.md) for per-fixture accuracy, the full native operation trace, and benchmark limitations.

## Stage 6 experiments

| Experiment | Measured result |
| --- | --- |
| AEVYX-S6-001 | Verified 22 preserved SHA-256 fingerprints and recorded host and runtime versions. |
| AEVYX-S6-002 to 003 | Tested trusted-client state and decoding, and cross-checked NumPy and PyTorch Float64 continuations across 7 public prompts. |
| AEVYX-S6-004 to 005 | A single public worker processed three encrypted predictions in the separate smoke session, producing `the`. |
| AEVYX-S6-006 to 007 | Verified 15→16→16→16 context sizes and natural EOS ID 31. |
| AEVYX-S6-008 | Observed 7/7 exact trajectories and 21/21 local greedy agreement. Maximum logit error 0.000975. |
| AEVYX-S6-009 to 010 | Measured 1.19 warm visible characters/min in the baseline and compared native thread counts 1, 2, and 4 in matched sessions. |
| AEVYX-S6-011 | Float64 reassociation maximum error 7.11e-15 over 32 cases. |
| AEVYX-S6-012 | Sliding projection reuse had error up to 0.138 without position correction and 4.44e-16 with correction. Considered alternate carriers. |
| AEVYX-S6-013 | Retained the Stage 5 graph and two-thread profile. The short-window thread study does not establish a full-window speedup. |
| AEVYX-S6-014 | See the verification report for regression, native integration, and outstanding research limits. |

See the [Stage 6 verification report](stage_06_report.md).

## Stage 7 experiments

| Experiment | Evidence |
| --- | --- |
| AEVYX-S7-001 | Rechecked 48 fingerprints, including previously protected files and Stage 6 result JSON. |
| AEVYX-S7-002 | Installed OpenFHE 1.5.1.0.24.4 in an isolated Ubuntu 24.04.3 environment. |
| AEVYX-S7-003 to 005 | Verified native secure CKKS arithmetic and encrypted signed comparison. The compact near-tie probe misclassified the negative 0.001 and 0.0001 differences. |
| AEVYX-S7-006 to 007 | Verified two- and four-slot indicators. The eight-slot probes missed the slot-error target, the 16-slot gate stopped on memory, and 32-slot verification failed. |
| AEVYX-S7-008 to 009 | Added stable plaintext eligibility checks and exported deterministic original Float64 model logits. |
| AEVYX-S7-010 to 011 | The 32-slot BOS/EOS probe stopped on memory. Secure CKKS refresh increased usable depth from one to three in the standalone numerical test. |
| AEVYX-S7-012 | Probed both Python bindings. The newer public-process prototype stopped during evaluation-key export under the guest memory guard. |
| AEVYX-S7-013 to 016 | The 32-slot gate blocked migration and the embedding bridge. Verified the Windows regression and preserved the raw gate outputs. |

See the [Stage 7 verification report](stage_07_report.md) for measured argmax gates and completion status.

## Stage 7.1 recovery

| Experiment | Evidence |
| --- | --- |
| AEVYX-S7R-001 to 002 | Verified the previous 48 fingerprints, captured 79 total and sampled host and guest resources. |
| AEVYX-S7R-003 to 004 | Identified the buffered rotation-key export peak and recovered a verified 1.6.1 separate-process signed comparison with direct file I/O. |
| AEVYX-S7R-005 to 006 | Added exact-rational model bounds and evaluated 28 strict native comparisons plus four equality probes. Scale 1024 improved the tested signs and narrowed signed range. |
| AEVYX-S7R-007 | The depth-16 cubic correction failed verification. A secure depth-18 eight-slot trial passed the two indicator targets. |
| AEVYX-S7R-008 to 010 | Screened idealized tournaments and pairwise dominance without simulator noise. These are mathematical results. |
| AEVYX-S7R-011 to 015 | The natural 32-slot attempt stopped on guest memory. Public vocabulary, integration, embedding and refresh gates stayed open. |

See the [Stage 7.1 verification report](stage_07_1_report.md) for native selector and integration status.

## Stage 7.2 selection composition

| Experiment | Evidence |
| --- | --- |
| S7.2-001 to 003 | Preserved the original artifacts, added phase/resource supervision, and reused one switching-key setup across packed calls. |
| S7.2-004 | The native logQ-26 profile accepted the larger domain and matched six of eight signed probes. |
| S7.2-005 to 006 | Verified encrypted packing, reconstruction and dominance for four candidates. |
| S7.2-007 | The eight-candidate path stopped during its first comparison. A four-slot rank-count run returned a large off-target indicator. |
| S7.2-008 | Native two-round tournament finished and produced the wrong ID on the close-margin fixture. |

See the [Stage 7.2 verification report](stage_07_2_report.md) for the benchmarks, rank-count experiment and gated integration.

## Stage 7.3 integer-domain selection

Native OpenFHE tournament gates passed at 2, 4, 8, 16 and 31 candidates. An independent public-only 31-candidate run verified token, score, one-hot and EOS on the BOS-highest fixture. The plaintext format matrix covers all 47 frozen fixtures. Separate experiments measure CKKS-to-LWE switching, encrypted digit conversion and small native fixed-point arithmetic. [Stage 7.3 report](stage_07_3_report.md) and [integer selection benchmarks](integer_selection_benchmarks.md).

## Stage 7.4 integer transformer

The integer model export, interval-width analysis, exact word-level checks and symbolic operation counts are separate from the guarded native affine and arithmetic experiments. The full-context native graph is gated on measured runtime. [Stage 7.4 report](stage_07_4_report.md).

## Stage 7.5 TFHE-rs radix experiments

Stage 7.5 pins TFHE-rs 1.4.3, runs guarded release probes, and measures the eight-lane frozen affine projection in a separate evaluation process. See the [radix workload and benchmarks](radix_transformer_benchmarks.md) for the distinction between native measurements and the full-model projection.

## Stage 7.6 capped integration

Mixed-width and batched radix arithmetic were evaluated with the frozen Q16 query and attention fixtures. The public-trivial suite tested complete context-1 and context-16 shapes. The private context-1 evaluator stopped at the 600-second cap during value projection. [Stage 7.6 report](stage_07_6_report.md).

## Stage 8 autonomous generation

The bounded public-trivial tests cover complete one-, two- and three-step trajectories, position-correct sliding, stable selection and encrypted EOS masking. The two-step private benchmark from the frozen BOS context is deferred to Stage 10. [Autonomous generation benchmarks](autonomous_generation_benchmarks.md).
