# Stage 5 verification report

The complete Aevyx-0R encrypted forward pass met all proposed numerical targets on the frozen screening sample. The selected configuration is **extended_precision with periodic 32-lane row carriers**. It consumed eight rescaling levels.

## Frozen inputs and environment

The preserved Aevyx-0R checkpoint SHA-256 is `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`. Prior Stage 1 data and Stage 2 checkpoints matched the Stage 4 preservation manifest. The Stage 4 report and configurations were recorded separately. The public bundle excludes the training checkpoint and optimizer state. No model weights were retrained or changed.

Windows 11 x64, AMD Ryzen 5 5600H, 16 GB RAM, Python 3.12.10, TenSEAL 0.3.16, PyTorch 2.5.1+cpu, NumPy 1.26.4, PyYAML 6.0.1. The native CKKS contexts were configured for two threads and used the workspace-only Stage 4 install.

| Weight archive | SHA-256 |
| --- | --- |
| client | `665d02553ca5b01fa3dbb12b75f072f6cbcb52132758aa0ced7e0a075784f914` |
| original | `198ea1cce832bc1bd01f827047303f409e451ceaf904463ba90790fc3272a599` |
| evaluator | `a7724d9063bdbc9abd5e1d13eb2cd7ed4eeae8df740f2f17a15e028bae218761` |

## Float64 verification and graph changes

The independent NumPy reference was compared with the frozen Float64 PyTorch path over 32 cases covering contexts 1 through 16. Maximum and mean absolute differences were 3.638e-11 and 1.074e-12. Original versus fused NumPy differences were 1.455e-11 maximum and 8.101e-13 mean.

The derivation folds attention scaling into Q, factors the activation into eight times t + t² with t = Z/8, and folds the compensating factor into the fused polynomial head. The residual projection and fused bias implement the original head exactly. See [encrypted architecture](encrypted_architecture.md) for the equations and ledger.

Native scalar-to-vector multiplication consumed two levels and its standalone visible-slot errors were within 2.896e-5. The original eight-lane graph and a fixed-width carrier with direct intermediate vector biases ran natively and produced inaccurate logits. Their observed maxima were smoke/extended_precision 1.291e+1, carrier/smoke/extended_precision 2.034e+1. Trusted intermediate checks localized the first eight-lane error to the attention output projection. The resulting layout uses homogeneous bias lanes and a packed reduction so intermediate features remain periodic across the rotation domain.

## Profile selection and observed depth

| Profile | Modulus bits | Supported tested graph | Observed result |
| --- | --- | --- | --- |
| higher_precision | 400 | Seven native levels | One screening attempt failed at fused: scale out of bounds |
| extended_precision | 432 | Eight native levels | 16 successful encrypted screening requests |

Both context constructors validate actual native parameters via explicit SEAL TC128 acceptance. Extended precision uses degree 16384, eight 39-bit intermediate primes, scale 2^39 and two 60-bit endpoint primes. The isolated extension run observed 8 successive squarings. Its largest arithmetic, polynomial, and model-projection errors were 1.528e-4, 1.037e-4, 1.299e-5.

The table uses the first row's occurrences in a context-16 trace. The JSON contains every repeated row operation and its timing. Parallel branch input levels are shown separately.

| Operation | Carrier lanes | Input chain indices | Output index | Consumed since fresh | Moduli | Components | Scale |
| --- | --- | --- | --- | --- | --- | --- | --- |
| load | 32 | serialized input | 8 | 0 | 9 | 2 | 5.498e+11 |
| q | 32 | 8 | 7 | 1 | 8 | 2 | 5.498e+11 |
| k | 32 | 8 | 7 | 1 | 8 | 2 | 5.498e+11 |
| v | 32 | 8 | 7 | 1 | 8 | 2 | 5.498e+11 |
| score_products | 32 | 7, 7 | 6 | 2 | 7 | 2 | 5.498e+11 |
| packed_score_reduce | 32 | 6 | 5 | 3 | 6 | 2 | 5.498e+11 |
| weighted_value | 32 | 7, 5 | 4 | 4 | 5 | 2 | 5.498e+11 |
| aggregate | 32 | 4, 4 | 4 | 4 | 5 | 2 | 5.498e+11 |
| residual_affine | 32 | 8 | 7 | 1 | 8 | 2 | 5.498e+11 |
| o | 32 | 4 | 3 | 5 | 4 | 2 | 5.498e+11 |
| attention_residual | 32 | 3, 7 | 3 | 5 | 4 | 2 | 5.498e+11 |
| up | 32 | 3 | 2 | 6 | 3 | 2 | 5.498e+11 |
| square | 32 | 2 | 1 | 7 | 2 | 2 | 5.498e+11 |
| quadratic_residual | 32 | 1, 2 | 1 | 7 | 2 | 2 | 5.498e+11 |
| fused | 32 | 1 | 0 | 8 | 1 | 2 | 5.498e+11 |
| head | 32 | 3 | 2 | 6 | 3 | 2 | 5.498e+11 |
| head_residual | 32 | 0, 2 | 0 | 8 | 1 | 2 | 5.498e+11 |
| bias | 32 | 0 | 0 | 8 | 1 | 2 | 5.498e+11 |

The original unfused encrypted graph was outside the executed matrix. Its explicit scaling and separate output projections need additional levels under this layout. The measured competitor was the fused graph under the seven-level profile.

## Accuracy and screening coverage

The manifest SHA-256 is `426b33b16d37c138097a78049cb12be0009e1ffe7658fb664073a25a2c21d33c`. It includes 12 unique validation prefixes, including both natural and deliberately selected low-margin cases. The one-token evaluation is the BOS-only case. The larger prepared manifest has 108 fixtures and was deferred because each long-context native request took roughly a minute. It can resume by completed fixture.

| Fixture group | Unique inputs | Attempts | Successes | Failures | Successful agreement | End-to-end agreement | MAE | Maximum error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All | 12 | 16 | 16 | 0 | 100.00% | 100.00% | 5.551e-5 | 4.572e-4 |
| natural | 9 | 13 | 13 | 0 | 100.00% | 100.00% | 5.311e-5 | 4.572e-4 |
| low_margin | 3 | 3 | 3 | 0 | 100.00% | 100.00% | 6.589e-5 | 4.470e-4 |

| Fixture | Context | Group | Attempts with output | Reference margin | Max error across trials | Greedy agreement | Sufficient gap count |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1-58 | 1 | natural | 3 | 1.341e+0 | 1.318e-4 | 3/3 | 3 |
| 12-177 | 12 | low_margin | 1 | 4.236e-3 | 2.355e-4 | 1/1 | 1 |
| 12-404 | 12 | natural | 1 | 7.801e-1 | 3.194e-4 | 1/1 | 1 |
| 12-418 | 12 | natural | 1 | 5.611e-1 | 1.032e-4 | 1/1 | 1 |
| 16-346 | 16 | natural | 1 | 9.085e-1 | 3.377e-4 | 1/1 | 1 |
| 16-463 | 16 | low_margin | 1 | 7.010e-3 | 6.403e-5 | 1/1 | 1 |
| 16-471 | 16 | natural | 1 | 2.190e+0 | 3.799e-4 | 1/1 | 1 |
| 4-302 | 4 | natural | 1 | 2.115e-1 | 1.642e-4 | 1/1 | 1 |
| 4-355 | 4 | natural | 3 | 2.410e+0 | 2.912e-4 | 3/3 | 3 |
| 8-382 | 8 | natural | 1 | 6.390e-1 | 1.368e-4 | 1/1 | 1 |
| 8-489 | 8 | natural | 1 | 4.619e-1 | 4.572e-4 | 1/1 | 1 |
| 8-89 | 8 | low_margin | 1 | 7.040e-3 | 4.470e-4 | 1/1 | 1 |

There were 0 non-finite logit values. Classification counts were agreement with sufficient margin 16. The minimum observed reference margin was 4.236e-3.

Repeated fresh encryptions held the same key session and produced these request-level maximum errors.

- 1-58 1.318e-4, 1.305e-4, 1.315e-4
- 4-355 2.887e-4, 2.912e-4, 2.886e-4

The separate smoke session also evaluated lengths 1 and 16 with new keys. Small empirical samples leave the population agreement rate uncertain.

## Separate-process execution and benchmarks

The separate evaluator acknowledged a public-only context and independently checked the decoder archive hash. It served 7 benchmark predictions under worker PID 3832 with one initialization. Only final output decryption ran on the client. The worker never loaded client embeddings or the checkpoint.

The one-request separate-process demo used context 11 and selected `e`. Its maximum logit error was 1.134e-4 and its greedy token agreed with Float64.

The persistent run serialized 510,327,420 public-context bytes once. Key construction and Galois generation took 6.401 s and 5.495 s. Export, transfer and evaluator reconstruction took 17.175, 0.447, 12.382 s respectively. Evaluator weight-load time was 0.052 s. Sampled client, worker and combined peak working sets were 1.96, 3.56, 5.52 GiB.

| Context | Warm requests | Encryption median s | Native evaluator median s | Evaluator with IPC median s | Total median s | Float64 PyTorch median µs | Native overhead |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 0.099 | 8.026 | 8.036 | 8.132 | 411.20 | 19,519× |
| 4 | 1 | 0.375 | 18.432 | 18.455 | 18.833 | 629.20 | 29,295× |
| 8 | 1 | 0.718 | 31.262 | 31.305 | 32.025 | 400.00 | 78,154× |
| 12 | 1 | 0.941 | 45.298 | 45.360 | 46.305 | 185.70 | 243,932× |
| 16 | 1 | 1.444 | 57.781 | 57.863 | 59.310 | 415.60 | 139,030× |

| Context | Input ciphertext bytes (median) | Output ciphertext bytes (median) | Tokenization µs | Embedding µs | Decrypt and load ms |
| --- | --- | --- | --- | --- | --- |
| 1 | 1,824,540 | 262,291 | 293.50 | 790.20 | 3.51 |
| 4 | 7,296,324 | 262,291 | 43.80 | 649.00 | 3.07 |
| 8 | 14,593,795 | 262,291 | 40.30 | 61.00 | 1.70 |
| 12 | 21,891,344 | 262,291 | 34.00 | 51.50 | 3.25 |
| 16 | 29,186,848 | 262,291 | 58.50 | 125.10 | 3.48 |

See [encrypted inference benchmarks](encrypted_inference_benchmarks.md) for the timing definitions. Earlier Stage 3 optimized plaintext inference had median 406.30 µs. The table compares fresh Float64 PyTorch measurements with the current encrypted graph and excludes encrypted setup from the ratios.

## Tests and handoff

The previous 91 tests passed before the larger encrypted runs. The completed suite reported **96 passed in 73.21 seconds**. The selected artifact and prior-stage hashes were rechecked after execution.

Stage 5 establishes a local single-prediction reference for Stage 6. It exposes context length and request metadata. Secure host isolation, authenticated ciphertexts, and proof of evaluator correctness require separate controls. The broader validation manifest and sustained autoregressive performance remain open measurements. The evaluator and client currently stop after a single prediction in the demonstration.

## Files created or modified

- `README.md`
- `aevyx/crypto/encrypted_model.py`
- `aevyx/crypto/protocol.py`
- `aevyx/crypto/weights.py`
- `aevyx/crypto/worker.py`
- `benchmarks/encrypted_inference.py`
- `configs/stage_05.yaml`
- `docs/crypto_parameters.md`
- `docs/encrypted_architecture.md`
- `docs/encrypted_equivalence.md`
- `docs/encrypted_inference_benchmarks.md`
- `docs/experiments.md`
- `docs/stage_05_report.md`
- `docs/threat_model.md`
- `experiments/crypto/compare_graphs.py`
- `experiments/crypto/profile_extension.py`
- `experiments/crypto/stage5.py`
- `scripts/encrypted_predict.py`
- `scripts/inspect_encrypted_model.py`
- `tests/test_crypto_stage5.py`
