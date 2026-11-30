# Stage 3 verification report

The selected Stage 4 candidate is **Aevyx-0R**. It preserves the original polynomial inference architecture.

Checkpoint `checkpoints\stage_03\regularization\selected\aevyx0_best.pt`  
SHA-256 `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`

## Preservation, environment, and protocol

The two Stage 2 checkpoint files matched the Stage 2 report before training. Both original locations and archived copies have SHA-256 `305900ac0bfe34f7422eb6def1358e2e72550875cfeb4e1e3c31f51190176301`. All six Stage 1 data hashes matched the recorded values. The Stage 2 history, evaluation, generation examples, default model configuration, and both previous reports were preserved.

Measured on 64-bit Windows 11 build 26300 with AMD Ryzen 5 5600H, 12 logical CPUs and 16 GB RAM. CPU experiments used four PyTorch threads, Python 3.12.10, PyTorch 2.5.1+cpu, NumPy 1.26.4, PyYAML 6.0.1, and pytest 8.3.5.

Stage 3 used the same 32 tokens and Stage 1 splits throughout. Architecture comparisons used seed 42, batch size 32, AdamW with learning rate 0.001 and weight decay 0.01, clipping at 1.0, and a validation-selected checkpoint. Generation used seeds 42, 43, and 44. Architecture screening ran one seed because additional full-budget runs would substantially increase the CPU experiment time. The test results are already known from Stage 2. Stage 3 used validation for every comparison and did not rescore test.

## Principal comparisons

|Model|Parameters or count storage|Validation loss|Accuracy|Perplexity|Bits/token|Known words|Repeated words|EOS|
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Uniform | N/A | 3.4657 | 3.13% | 32.0000 | 5.0000 | N/A | N/A | N/A |
| Aevyx-0 | 1,240 | 1.6054 | 49.66% | 4.9800 | 2.3162 | 46.85% | 7.12% | 8.33% |
| N-gram | 1,298,335 bytes | 0.5769 | 78.25% | 1.7805 | 0.8323 | 94.55% | 0.00% | 50.00% |
| Aevyx-Ref | 1,272 | 1.4184 | 55.70% | 4.1305 | 2.0463 | 68.40% | 20.86% | 4.17% |
| Aevyx-0R | 1,240 | 1.6055 | 49.67% | 4.9802 | 2.3162 | 47.31% | 8.71% | 8.33% |

Prediction metrics use all 297,728 validation targets. The uniform row is a mathematical reference. Generation columns use the same 24 greedy prompts. Statistical storage is the exported JSON count file, and neural parameter counts refer to trainable scalars.

|Model|Sampled activation max|Abs-logit p95 / p99 / p99.9|Margin p5 / p50 / p95|Optimized median µs|Characters/s|Process peak MiB|
| --- | --- | --- | --- | --- | --- | --- |
| Uniform | N/A | N/A | N/A | N/A | N/A | N/A |
| Aevyx-0 | 35.1876 | 27.6975 / 56.9554 / 98.5756 | 0.0462 / 0.7893 / 6.4491 | 423.35 | 1309.53 | 186.43 |
| N-gram | N/A | N/A | 0.0685 / 7.6967 / 12.7827 | 28.45 | 3813.09 | 185.73 |
| Aevyx-Ref | 19.1979 | 33.3643 / 87.6481 / 201.3485 | 0.0643 / 0.9594 / 6.6198 | 646.95 | 1040.00 | 187.09 |
| Aevyx-0R | 34.4475 | 20.7512 / 38.7985 / 68.8195 | 0.0455 / 0.7877 / 5.7607 | 406.30 | 1231.43 | 185.63 |

Optimized latency uses the 1×16 median excluding embedding lookup. Characters per second includes text encoding, generation, and decoding for a fixed prompt. Each comparison benchmark starts a fresh process. Peak working set includes the interpreter, runtime, loaded model, and validation-manifest setup. Statistical margins use selectable log probabilities. Absolute-logit ranges and neural activation magnitudes apply to the decoders. Measured embedding, full-context and last-position latency at other lengths and batch sizes is in the JSON benchmarks.

### CPU timing at batch 1 and context 16

|Model|Embedding median µs|Full decoder median µs|Final mean µs|Final median µs|Final p95 µs|Final std µs|Timed iterations|Raw weight bytes|
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Aevyx-0 | 73.20 | 392.35 | 445.27 | 423.35 | 620.01 | 74.86 | 100 | 4,960 |
| Aevyx-Ref | 72.40 | 725.45 | 667.32 | 646.95 | 846.99 | 214.49 | 100 | 5,088 |
| Aevyx-0R | 72.90 | 392.10 | 431.48 | 406.30 | 642.60 | 113.56 | 100 | 4,960 |
| N-gram | 0.20 | N/A | 38.87 | 28.45 | 59.62 | 17.57 | 100 | N/A |

For the trained checkpoints, full versus optimized inference had maximum absolute difference 6.104e-5 for Aevyx-Ref and 7.629e-6 for Aevyx-0R. Both passed the original combined Float32 tolerances.

## Training budgets and ablations

|Experiment|Epochs completed|Updates|Best epoch|Best validation loss|Final validation loss|Timed epoch passes (s)|Peak MiB|
| --- | --- | --- | --- | --- | --- | --- | --- |
| Aevyx-0 (preserved Stage 2) | 10 | 46,510 | 10 | 1.6054 | 1.6054 | 481.84 | 257.5 |
| smoke/ref | 1 | 8 | 1 | 3.4081 | 3.4081 | 0.14 | 427.32 |
| smoke/range | 1 | 8 | 1 | 3.4400 | 3.4400 | 0.13 | 427.32 |
| conventional | 10 | 46,510 | 10 | 1.4184 | 1.4184 | 503.05 | 427.32 |
| ablations/b | 3 | 13,953 | 3 | 1.5793 | 1.5793 | 131.46 | 427.32 |
| ablations/c | 3 | 13,953 | 3 | 1.7134 | 1.7134 | 137.35 | 427.32 |
| ablations/d | 3 | 13,953 | 3 | 1.6663 | 1.6663 | 149.38 | 427.32 |
| regularization/screen-0 | 1 | 4,651 | 1 | 1.8189 | 1.8189 | 38.49 | 427.32 |
| regularization/screen-0.0001 | 1 | 4,651 | 1 | 1.8189 | 1.8189 | 47.49 | 427.32 |
| regularization/screen-0.001 | 1 | 4,651 | 1 | 1.8189 | 1.8189 | 45.57 | 427.32 |
| regularization/screen-0.01 | 1 | 4,651 | 1 | 1.8189 | 1.8189 | 46.15 | 427.32 |
| regularization/selected | 10 | 46,510 | 10 | 1.6055 | 1.6055 | 479.55 | 427.32 |

Epoch times include each epoch's validation pass. Initialization measurements are recorded separately in each history. The two smoke runs used 256 training and 128 validation windows. They completed eight updates apiece. The equal-budget ablations use epoch three over the full training split.

|Variant|Change|Validation loss|Accuracy|Perplexity|Bits/token|
| --- | --- | --- | --- | --- | --- |
| A | Original | 1.7090 | 47.10% | 5.5234 | 2.4656 |
| B | Softmax only | 1.5793 | 51.31% | 4.8514 | 2.2784 |
| C | GELU only | 1.7134 | 46.64% | 5.5480 | 2.4720 |
| D | Pre-LayerNorm only | 1.6663 | 48.30% | 5.2926 | 2.4040 |
| E | Aevyx-Ref | 1.5165 | 53.08% | 4.5562 | 2.1878 |

## Statistical baseline

|Order|Selected smoothing at that order|Loss|Accuracy|Perplexity|
| --- | --- | --- | --- | --- |
| 1 | 1 | 2.9013 | 16.08% | 18.1970 |
| 2 | 0.01 | 1.8516 | 42.61% | 6.3698 |
| 3 | 0.01 | 1.1364 | 59.35% | 3.1155 |
| 4 | 0.01 | 0.7069 | 73.40% | 2.0277 |
| 5 | 0.01 | 0.5769 | 78.25% | 1.7805 |

The selected count model used order 5 and smoothing 0.01. It was fit on training only and scored at the same positions as the decoder. Export SHA-256 is `ff606c847ddfdc5acb27dc77841530de07347243ee71ca041b564befbb3a091f`.

## Context analysis

|Tokens of context|Cross-entropy|Accuracy|Perplexity|Mean µs per target|
| --- | --- | --- | --- | --- |
| 1 | 1.9446 | 41.49% | 6.9910 | 62.56 |
| 2 | 1.7413 | 45.22% | 5.7049 | 61.53 |
| 4 | 1.5974 | 50.59% | 4.9402 | 73.15 |
| 8 | 1.5510 | 50.65% | 4.7164 | 76.11 |
| 12 | 1.5502 | 51.17% | 4.7126 | 56.44 |
| 16 | 1.6398 | 49.26% | 5.1544 | 55.84 |

Each row scores the same final target of all 18,608 validation windows. Shorter suffixes also reassign learned position indices from zero. The polynomial attention divisor remains 16. This measures the effect of shortening inference context on the existing checkpoint. Actual examples at context lengths 1, 4, 8 and 16 are saved in `runs/stage_03/context/original.json`.

## Numerical diagnostics and range screening

Original characterization sampled 19 validation batches systematically. It found fixed-context absolute-logit p99.9 of 98.5756 and maximum 195.7068. Short-context p99.9 was 87.0972. The first sampled Float32 forward pass differed from the Float64 reference by at most 1.478e-5. Full per-tensor statistics, attention examples, margin thresholds, and perturbation results are under `runs/stage_03/numerical_ranges/` and summarized in [Numerical analysis](numerical_analysis.md).

|Strength|Validation loss|Abs-logit p99.9|Margin p5|
| --- | --- | --- | --- |
| 0 | 1.8189 | 43.7293 | 0.0525 |
| 0.0001 | 1.8189 | 43.7250 | 0.0525 |
| 0.001 | 1.8189 | 43.6866 | 0.0526 |
| 0.01 | 1.8189 | 43.3731 | 0.0519 |

The selected screening strength was 0.01. Aevyx-0R was initialized from seed 42 and trained under the same full epoch budget as the unregularized original. The penalty and total objective are recorded separately from cross-entropy.

Full-budget absolute-logit p99.9 changed by -30.19%. Observed sampled maximum changed from 195.7068 to 108.8662. Validation loss changed by 0.00%.

- loss passed.
- logit p999 passed.
- margin p5 passed.
- finite passed.
- known words passed.
- repeated words passed.
- eos passed.

## Generation findings

Generation learned common spellings and fragments, with repetition, abrupt EOS, and malformed continuations still present. Scoring is on synthetic templates. The measured strategy table, results by reference and raw examples are in [Generation evaluation](generation_evaluation.md) and its linked artifacts.

## Verification, deviations, and readiness

The final `python -m pytest -v` run passed **72 tests in 21.67 seconds**, including all 54 previous tests. All six data hashes and the preserved checkpoint hashes were rechecked. The initial development suite exposed a misplaced forward method, which was restored before rerunning characterization and training. A recoverable optional Triton import trace may appear in Windows pytest output.

Completed runs are reflected in the measured budget table.

Repeat the study from the repository root with `python -m experiments.original` and `python -m experiments.compare_models all`. To resume one stage, use `python -m experiments.compare_models conventional`, `ablations`, `screen`, or `range` with the corresponding phase name. Reproduce plots with `python -m experiments.plot_results`.

The checkpoint and measured plaintext reference are ready for Stage 4 feasibility experiments. The study uses one training seed, template-sharing validation sentences, and sampled activation ranges. The perturbation experiments simulate bounded plaintext noise. Stage 4 still needs to measure encrypted precision and arithmetic cost.

## Files created or modified

- `README.md`
- `aevyx/attention.py`
- `aevyx/baselines/__init__.py`
- `aevyx/baselines/conventional.py`
- `aevyx/baselines/ngram.py`
- `aevyx/checkpoint.py`
- `aevyx/config.py`
- `aevyx/diagnostics.py`
- `aevyx/generation.py`
- `aevyx/model.py`
- `benchmarks/__init__.py`
- `benchmarks/plaintext_inference.py`
- `configs/aevyx0_range.yaml`
- `configs/aevyx_ref.yaml`
- `configs/stage_03.yaml`
- `docs/architecture.md`
- `docs/baseline_comparison.md`
- `docs/generation_evaluation.md`
- `docs/numerical_analysis.md`
- `docs/stage_03_report.md`
- `experiments/__init__.py`
- `experiments/analyze_attention.py`
- `experiments/analyze_ranges.py`
- `experiments/compare_models.py`
- `experiments/evaluate_context.py`
- `experiments/evaluate_generation.py`
- `experiments/evaluate_ngram.py`
- `experiments/original.py`
- `experiments/plot_results.py`
- `experiments/preserve.py`
- `experiments/protocol.py`
- `scripts/generate_text.py`
- `scripts/inspect_experiments.py`
- `scripts/inspect_model.py`
- `tests/test_baselines.py`
- `tests/test_benchmarks.py`
- `tests/test_diagnostics.py`
- `tests/test_regularization.py`
- `tests/test_sampling.py`
- `training/dataset.py`
- `training/regularization.py`
- `training/train.py`
