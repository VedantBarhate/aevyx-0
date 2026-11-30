
# Stage 2 verification report

Stage 2 implements the Aevyx-0 decoder, CPU training and validation, resumable checkpoints, held-out evaluation, numerical diagnostics, and greedy generation for smoke testing. The controlled experiment demonstrated that the model can learn, and the full run improved validation cross-entropy from 3.478175 to 1.605436. Stage 1's artifact hashes and 28 tests were preserved.

## Environment and configuration

Experiments used 64-bit Windows 11 build 26300, an AMD Ryzen 5 5600H with 12 logical CPUs, and 16,473,489,408 bytes of visible memory. The software was Python 3.12.10, PyTorch 2.5.1+cpu, NumPy 1.26.4, PyYAML 6.0.1, and pytest 8.3.5. The experiments used four CPU threads.

The model uses one decoder block with one causal attention head, a width-8 token embedding and learned position embedding, 32 token IDs, maximum context 16, and feed-forward width 16. Attention multiplies scores by the causal mask and uses the fixed divisors sqrt(8) and 16. The quadratic is x + 0.125x². Residuals and linear biases are enabled. Layer normalization, dropout, and weight tying are disabled. Embeddings start from a zero-mean normal distribution with standard deviation 0.1. Linear weights use Xavier uniform initialization with gain 1 and zero biases. The 1,240 trainable parameters occupy 4,960 raw Float32 bytes. The [architecture document](architecture.md) gives the tensor interfaces and parameter breakdown.

Training used seed 42, batch size 32, AdamW at learning rate 0.001 and weight decay 0.01, a gradient clipping threshold of 1.0, cross-entropy loss, and an epoch limit of 10. Early stopping used patience 3 and minimum improvement 0.0001. Validation selected the lowest actual loss. Training shuffled windows using a seeded generator and DataLoader used zero workers. The unchanged Stage 1 corpus supplied 148,820 training windows, 18,608 validation windows, and 18,576 test windows from the 4,000/500/500 sentence splits at stride 1.

## Training and held-out results

The architecture tests passed before training. In the controlled overfit experiment, 200 updates on six windows reduced loss from 3.480874 to 0.177387 and produced 100% accuracy. In the smoke run, 2,048 training and 1,024 validation windows over two epochs produced 128 updates. Smoke validation loss fell from 3.479564 to 2.708965. See the [experiment log](experiments.md).

The full run completed the configured epoch limit after 10 epochs, processing 1,488,200 windows and 46,510 optimizer updates. The train and validation passes took 481.84 s in total, plus 13.86 s for the initialization measurements. Peak process working set during the training run was 270,016,512 bytes (257.5 MiB). The best validation loss was 1.605436 at epoch 10.

| Epoch | Online train loss | Train accuracy | Validation loss | Validation accuracy | Cumulative steps | Max gradient norm | Duration |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1.964635 | 41.78% | 1.818911 | 43.98% | 4,651 | 1.4786 | 58.26 s |
| 2 | 1.767541 | 45.56% | 1.739544 | 46.35% | 9,302 | 1.4672 | 51.38 s |
| 3 | 1.715586 | 46.94% | 1.708998 | 47.10% | 13,953 | 1.7356 | 45.74 s |
| 4 | 1.690565 | 47.77% | 1.684496 | 47.86% | 18,604 | 1.7156 | 46.86 s |
| 5 | 1.669462 | 48.38% | 1.664996 | 48.35% | 23,255 | 1.9304 | 49.48 s |
| 6 | 1.652075 | 48.62% | 1.650199 | 48.36% | 27,906 | 2.3617 | 49.88 s |
| 7 | 1.637484 | 48.84% | 1.636535 | 48.72% | 32,557 | 2.3489 | 54.49 s |
| 8 | 1.625328 | 49.17% | 1.627722 | 49.02% | 37,208 | 2.8186 | 36.92 s |
| 9 | 1.613945 | 49.62% | 1.612876 | 49.46% | 41,859 | 2.2003 | 38.77 s |
| 10 | 1.603042 | 49.85% | 1.605436 | 49.66% | 46,510 | 2.4889 | 50.05 s |

Metrics use token counts, including sequence boundary IDs. Training metrics for an epoch are measured during its updates. Initialization, validation, and test metrics use fixed weights during each pass. The uniform 32-class reference is loss ln(32) ≈ 3.4657, accuracy 3.125%, perplexity 32, and 5 bits per character.

| Measurement | Loss | Accuracy | Perplexity | Bits per character | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training at initialization | 3.478710 | 1.90% | 32.4179 | 5.0187 | 2,381,120 |
| Validation at initialization | 3.478175 | 1.84% | 32.4005 | 5.0179 | 297,728 |
| Training at final epoch | 1.603042 | 49.85% | 4.9681 | 2.3127 | 2,381,120 |
| Validation at selected epoch | 1.605436 | 49.66% | 4.9800 | 2.3162 | 297,728 |
| Final held-out test | 1.598950 | 49.87% | 4.9478 | 2.3068 | 297,216 |

The final test split was scored using the validation-selected epoch-10 checkpoint. Evaluation took 1.79 s, including the equivalence check. Maximum absolute difference between optimized and full logits was 4.578e-5 on trained weights and 2.980e-8 at initialization. Both checks used all 16 context lengths and batch sizes 1 and 32, with absolute and relative tolerances of 1e-5.

## Numerical diagnostics

The largest pre-clipping gradient norm observed in training was 2.8186. Clipping applied in 14,670 of 46,510 updates. Saved epoch snapshots had model weight extrema -8.0667 and 3.3027. All sampled training and validation tensors were finite. The full traces include extrema, mean, population standard deviation, and finiteness for the first batch of each pass. The training column below is the largest sampled absolute value across epochs. Test columns describe the first held-out batch.

| Tensor | Train max abs | Test min | Test max | Test max abs | Test mean | Test std | Test finite |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| token_embeddings | 2.6380 | -1.9776 | 2.8334 | 2.8334 | 0.0312 | 0.6150 | yes |
| positional_embeddings | 0.4859 | -0.3929 | 0.5013 | 0.5013 | -0.0066 | 0.1894 | yes |
| combined_embeddings | 2.6376 | -2.1810 | 2.8540 | 2.8540 | 0.0247 | 0.6453 | yes |
| query | 3.4163 | -3.3475 | 3.0984 | 3.3475 | -0.0431 | 1.1482 | yes |
| key | 3.8331 | -3.9490 | 3.8447 | 3.9490 | -0.0226 | 1.1984 | yes |
| value | 4.4502 | -4.8674 | 3.0508 | 4.8674 | -0.1670 | 1.0445 | yes |
| attention_scores | 9.8286 | -9.4388 | 6.1535 | 9.4388 | -1.0660 | 2.2331 | yes |
| masked_attention_scores | 8.0268 | -6.6045 | 6.1535 | 6.6045 | -0.2932 | 1.4309 | yes |
| attention_aggregation | 1.0682 | -1.0129 | 1.1912 | 1.1912 | -0.0471 | 0.2221 | yes |
| attention_projection | 2.6789 | -2.3562 | 0.9051 | 2.3562 | -0.2561 | 0.4215 | yes |
| attention_residual | 2.8967 | -3.2422 | 2.8142 | 3.2422 | -0.2314 | 0.7447 | yes |
| feed_forward_pre_activation | 9.6965 | -9.5089 | 9.2202 | 9.5089 | -0.4125 | 2.3399 | yes |
| polynomial_activation | 19.9370 | -2.0000 | 19.8467 | 19.8467 | 0.2931 | 2.3622 | yes |
| feed_forward_residual | 34.2345 | -38.6544 | 17.1799 | 38.6544 | -0.6541 | 5.3209 | yes |
| logits | 162.7098 | -84.4330 | 156.7645 | 156.7645 | -3.1092 | 12.0044 | yes |

These observed plaintext ranges can guide CKKS experiments. The chosen scale, precision, depth, and encrypted agreement still require evaluation.

## Greedy smoke outputs

The selected checkpoint produced the following text with a budget of 24 new tokens per prompt. These are the actual normalized prompt and continuation.

| Prompt | Output |
| --- | --- |
| `the sky is` | `the sky isead the trend the tre tr` |
| `the cat` | `the cate seads the the fa fa th` |
| `the king` | `the king the sead treads a the t` |
| `a bird` | `a birde brets the treats the t` |
| `once upon` | `once upon the brorets the tis the` |

## Checkpoints, tests, and files

| Checkpoint | Epoch | SHA-256 |
| --- | ---: | --- |
| `checkpoints/aevyx0_best.pt` | 10 | `305900ac0bfe34f7422eb6def1358e2e72550875cfeb4e1e3c31f51190176301` |
| `checkpoints/aevyx0_last.pt` | 10 | `305900ac0bfe34f7422eb6def1358e2e72550875cfeb4e1e3c31f51190176301` |

The held-out split SHA-256 is `b1fff8ead97b2df51c71d267243c5b116245b573ab880145f31567adf0fa69f3`. Machine-readable statistics are in `runs/full/history.json`, `runs/full/test.json`, and `runs/full/samples.json`. Each checkpoint stores its architecture, effective configuration, optimizer and RNG states, epoch and step, dataset hashes, tokenizer identity, and software versions.

All 54 tests passed in 23.39 seconds, including the 28 original tests. The suite verified exact CPU checkpoint restoration, deterministic resumption, polynomial mathematics, causal logits, and rejection of non-finite losses and gradients. An independent smoke replay matched the original weights, metrics, and sampled ranges exactly.

- Model and persistence files added under `aevyx/`: `activations.py`, `attention.py`, `model.py`, `checkpoint.py`, and `generation.py`.
- Training files added under `training/`: `train.py`, `evaluate.py`, and `metrics.py`.
- Inspection and generation scripts added under `scripts/`: `inspect_model.py` and `generate_text.py`.
- Tests added under `tests/`: `test_activations.py`, `test_attention.py`, `test_model.py`, `test_training.py`, `test_checkpoint.py`, and `test_generation.py`.
- Updated `configs/aevyx0.yaml`, `aevyx/config.py`, `.gitignore`, `README.md`, `docs/architecture.md`, and `docs/experiments.md`. Added this report. The original Stage 1 report is preserved.

## Deviations, limitations, and readiness

The architecture, dataset, dependency versions, and full-training defaults followed the specification. Pytest emitted an optional Triton import access-violation trace during the controlled experiment on the existing Windows environment, then completed successfully. CPU training and evaluation completed using the pinned PyTorch build.

Held-out sentences share templates and vocabulary with training. Windows overlap within their own splits. The question mark is supported by the tokenizer and has zero training occurrences. Greedy samples are limited smoke tests and may include repetition, malformed words, or abrupt endings. A self-contained context restarts positional indices at each inference window.

Stage 2 satisfies the architectural and learning checks. The selected checkpoint and reproducible training workflow are available for Stage 3. There are no known implementation blockers for the prescribed plaintext baseline and generation evaluation. Those experiments remain future work.
