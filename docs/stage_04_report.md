# Stage 4 verification report

The preferred Stage 5 starting profile is **higher_precision**, with **row-wise packing**.
The estimated eight-level fused graph remains unverified at the numerical targets. The preferred profile supports independent projections and short chains. Full-graph depth remains an open feasibility issue.

## Implementation and provenance

The laboratory uses real CKKS ciphertexts and keeps the trusted client and public-only evaluator separate. It evaluates isolated primitives from the frozen 1,240-parameter Aevyx-0R model. The environment check verified 11 original artifact hashes, covering the Stage 1 data, the original checkpoints and archives, and the selected Aevyx-0R checkpoint.

Aevyx-0R SHA-256 `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`.

Measured on 64-bit Windows 11 build 26300 with AMD Ryzen 5 5600H and 16 GB RAM. Python 3.12.10, TenSEAL 0.3.16, PyTorch 2.5.1+cpu, NumPy 1.26.4, PyYAML 6.0.1, and pytest 8.3.5. Each native context was configured with two threads. The workers ran sequentially.

The first pip attempt hit Windows socket error 10013 under the network sandbox. The authorized retry installed the published CPython 3.12 Windows x64 wheel into the workspace-only `.crypto-deps` directory. Ambient pip check returned 1 and reported existing unrelated conflicts, which also appeared without the Stage 4 dependency path. Versions and pip output are saved in `runs/stage_04/environment/verified.json`.

## Measured profile comparison

| Profile | Degree / slots | Modulus prime bits / total | Scale | Observed square / plain / alternating | Target-compliant steps | Context ms | Galois keys ms | Public MiB | Fresh ciphertext bytes | Peak MiB | Max measured error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| basic | 8192 / 4096 | 60, 40, 40, 60 / 200 | 2^40 | 2 / 2 / 2 | 2 / 2 / 2 | 579.8 | 304.8 | 33.8 | 334,266 | 491.5 | 4.024e-5 |
| intermediate | 16384 / 8192 | 50, 30, 30, 30, 30, 30, 30, 30, 30, 50 / 340 | 2^30 | 8 / 8 / 8 | 2 / 3 / 3 | 5611.5 | 4731.0 | 385.7 | 1,416,382 | 4555.1 | 2.368e-2 |
| higher_precision | 16384 / 8192 | 60, 40, 40, 40, 40, 40, 40, 40, 60 / 400 | 2^40 | 7 / 7 / 7 | 7 / 7 / 7 | 4366.7 | 3465.4 | 396.4 | 1,647,401 | 3737.7 | 3.664e-4 |

The application checked the standard coefficient-modulus ceilings. The native degree, primes and scale matched the declared profiles and the same native parameters were accepted by an explicit SEAL TC128 context. The Windows qualifier enum could not be read directly from the high-level TenSEAL binding. See [crypto parameters](crypto_parameters.md). All three automatic alignment flags were enabled.

Observed depth counts successful native operations up to the first failure. Target-compliant depth stops at the first failure or breach of mean absolute error 0.001 or maximum absolute error 0.01. The maximum error column covers successful arithmetic benchmark, fixture, and polynomial operations, including stress cases. The depth table reports chain errors separately.

| Profile | Public key only bytes | Relinearization increment bytes | Galois increment bytes | Export ms | Reconstruction ms | Sampled CPU seconds |
| --- | --- | --- | --- | --- | --- | --- |
| basic | 470,625 | 1,406,878 | 33,598,518 | 663.3 | 712.3 | 101.25 |
| intermediate | 1,652,255 | 14,899,767 | 387,923,043 | 9941.2 | 9636.2 | 790.13 |
| higher_precision | 1,909,845 | 15,289,289 | 398,467,621 | 9556.2 | 6354.8 | 669.80 |

The constructor timing includes default asymmetric key generation and native parameter verification. TenSEAL generated relinearization keys during construction. Their size is estimated from separately serialized context variants. Galois generation was timed separately. Public reconstruction includes the profile and secret-exclusion checks.

## Isolated primitives and model fixtures

| Profile | Validation primitives within targets | Stress primitives within targets | Max validation error | Max stress error | Short chains within targets |
| --- | --- | --- | --- | --- | --- |
| basic | 40/40 | 8/8 | 6.175e-6 | 4.024e-5 | residual pass, dot then multiply pass, projection then polynomial fail, polynomial then projection fail |
| intermediate | 40/40 | 3/8 | 4.226e-3 | 1.680e-2 | residual pass, dot then multiply fail, projection then polynomial pass, polynomial then projection pass |
| higher_precision | 40/40 | 8/8 | 6.585e-5 | 2.310e-4 | residual pass, dot then multiply pass, projection then polynomial pass, polynomial then projection pass |

| Isolated layer | Basic max | Intermediate max | Higher precision max |
| --- | --- | --- | --- |
| query | 3.026e-7 | 2.114e-4 | 3.204e-6 |
| key | 4.435e-7 | 3.054e-4 | 4.692e-6 |
| value | 3.179e-7 | 2.190e-4 | 3.386e-6 |
| attention_output | 1.313e-7 | 9.472e-5 | 1.391e-6 |
| expansion | 7.813e-7 | 5.375e-4 | 8.328e-6 |
| contraction | 1.366e-6 | 9.364e-4 | 1.456e-5 |
| head | 6.175e-6 | 4.226e-3 | 6.585e-5 |
| polynomial | 3.679e-6 | 1.538e-3 | 2.111e-5 |

The trusted harness extracted inputs at context lengths 1, 4, 8, 12 and 16 from the first sufficiently long validation sentence. It used Float64 reference arithmetic, full trained biases, and transposed PyTorch weight storage. Stress cases use seeded synthetic inputs and include polynomial inputs up to magnitude 20. Fixture SHA-256 `63c975dc570a4efac8e09966b2b15a02b294149e0a79c05ffb475aabc933e841`.

Each arithmetic result was decrypted only by the trusted harness. Full operations and lifecycle timing tables are in [crypto benchmarks](crypto_benchmarks.md). The polynomial comparison used one ciphertext multiplication and one plaintext multiplication in each form. The direct form computes x + 0.125x² and the factored form computes x(1 + 0.125x). Both consumed the observed modulus levels recorded in the timing table.

## Packing

| Profile | Layout | Logical values | Ciphertexts | Bytes | Encrypt and serialize ms | Max round-trip error | Measured operations | Keys used |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| basic | row | 128 | 16 | 5,349,356 | 210.61 | 4.137e-9 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |
| basic | flat | 128 | 1 | 334,040 | 12.10 | 4.497e-9 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |
| basic | feature | 128 | 8 | 2,675,004 | 111.62 | 2.696e-9 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |
| intermediate | row | 128 | 16 | 22,662,345 | 1129.11 | 6.568e-6 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |
| intermediate | flat | 128 | 1 | 1,416,472 | 66.48 | 1.223e-5 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |
| intermediate | feature | 128 | 8 | 11,330,747 | 558.53 | 9.829e-6 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |
| higher_precision | row | 128 | 16 | 26,358,112 | 1046.19 | 7.048e-9 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |
| higher_precision | flat | 128 | 1 | 1,646,704 | 63.39 | 1.051e-8 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |
| higher_precision | feature | 128 | 8 | 13,178,652 | 512.14 | 6.433e-9 | add_plain ok, dot ok, matrix ok | Galois for dot and matrix, relin for encrypted dot |

Bytes count native serialized ciphertext payloads. Each layout packs the same 128 inputs. The round-trip check covered every ciphertext in the layout. The measured dot and matrix operations used one representative packed vector. Flattened packing reduces transfers but row-independent projection would need a block-diagonal transform or masks and rotations. Row-wise packing offers direct per-row affine projection for the first integrated prototype.

## Depth and branch alignment

| Profile | Chain | Observed remaining moduli | Last successful max error | First native failure |
| --- | --- | --- | --- | --- |
| basic | square | 3 → 2 → 1 | 9.467e-7 | ValueError: scale out of bounds |
| basic | plain | 3 → 2 → 1 | 7.325e-7 | ValueError: scale out of bounds |
| basic | alternating | 3 → 2 → 1 | 7.666e-7 | ValueError: scale out of bounds |
| basic | residual | 3 → 2 → 2 | 1.246e-7 | None in probe |
| basic | dot then multiply | 3 → 2 → 1 | 3.319e-6 | None in probe |
| basic | projection then polynomial | 3 → 2 | 8.455e-8 | ValueError: scale out of bounds |
| basic | polynomial then projection | 3 → 1 | 9.857e-8 | ValueError: scale out of bounds |
| intermediate | square | 9 → 8 → 7 → 6 → 5 → 4 → 3 → 2 → 1 | 7.429e-2 | ValueError: scale out of bounds |
| intermediate | plain | 9 → 8 → 7 → 6 → 5 → 4 → 3 → 2 → 1 | 5.149e-3 | ValueError: scale out of bounds |
| intermediate | alternating | 9 → 8 → 7 → 6 → 5 → 4 → 3 → 2 → 1 | 6.303e-3 | ValueError: scale out of bounds |
| intermediate | residual | 9 → 8 → 8 | 9.343e-5 | None in probe |
| intermediate | dot then multiply | 9 → 8 → 7 | 1.477e-3 | None in probe |
| intermediate | projection then polynomial | 9 → 8 → 6 | 1.044e-4 | None in probe |
| intermediate | polynomial then projection | 9 → 7 → 6 | 3.831e-4 | None in probe |
| higher_precision | square | 8 → 7 → 6 → 5 → 4 → 3 → 2 → 1 | 3.244e-4 | ValueError: scale out of bounds |
| higher_precision | plain | 8 → 7 → 6 → 5 → 4 → 3 → 2 → 1 | 2.050e-5 | ValueError: scale out of bounds |
| higher_precision | alternating | 8 → 7 → 6 → 5 → 4 → 3 → 2 → 1 | 2.517e-5 | ValueError: scale out of bounds |
| higher_precision | residual | 8 → 7 → 7 | 1.350e-6 | None in probe |
| higher_precision | dot then multiply | 8 → 7 → 6 | 1.682e-5 | None in probe |
| higher_precision | projection then polynomial | 8 → 7 → 5 | 1.337e-6 | None in probe |
| higher_precision | polynomial then projection | 8 → 6 → 5 | 2.835e-6 | None in probe |

Traces record native remaining modulus count, ciphertext scale, component count and client-side errors at each successful step. The graph estimate in [Cryptography](cryptography.md) calls for nine levels with separate projections and eight under a proposed affine fusion. Extra masks or explicit public scalings can add depth. No derived inference weights were constructed.

## Separate-process boundary

| Profile | Worker secret key | Fresh ciphertexts differ | Worker evaluate and return ms | Launch and IPC s | Maximum absolute error |
| --- | --- | --- | --- | --- | --- |
| basic | absent | true | 14.07 | 1.993 | 1.448e-5 |
| intermediate | absent | true | 103.43 | 12.158 | 6.049e-3 |
| higher_precision | absent | true | 92.70 | 8.315 | 8.315e-5 |

The spawned evaluator received three frames carrying the operation, public context and ciphertext. It checked that the reconstructed context had no secret key. The parent decrypted the returned ciphertext and evaluated the reference locally. At intermediate precision, the process completed and the mean absolute error of 0.001749 exceeded the 0.001 target. A separate trusted-side test verified that decrypting with only the public context raises an error. The fresh-ciphertext check shows observed randomization. See the [threat model](threat_model.md) for scope, client compromise, and integrity assumptions.

## Verification, failures, and handoff

`pytest -v -m 'not crypto'` passed 80 tests with 11 deselected. The full suite passed 91 tests, including the previous 72. The separately marked native integration suite passed all 11 tests in 12.86 seconds. The missing-backend smoke invocation exited with a clear dependency error.

All configured benchmark operation rows returned ciphertext results. The deliberate depth probes recorded native failures in the chain table.

Reports and benchmarks live under `runs/stage_04/`. Ciphertext and key material stayed ephemeral. The study exercised isolated primitives and selected short chains. Stage 5 owns the integrated transformer schedule and its end-to-end accuracy measurements.

## Files created or modified

- `.gitignore`
- `README.md`
- `aevyx/crypto/__init__.py`
- `aevyx/crypto/client.py`
- `aevyx/crypto/config.py`
- `aevyx/crypto/context.py`
- `aevyx/crypto/diagnostics.py`
- `aevyx/crypto/encrypted_ops.py`
- `aevyx/crypto/evaluator.py`
- `aevyx/crypto/serialization.py`
- `benchmarks/crypto_operations.py`
- `configs/crypto.yaml`
- `configs/stage_04.yaml`
- `docs/crypto_benchmarks.md`
- `docs/crypto_parameters.md`
- `docs/cryptography.md`
- `docs/experiments.md`
- `docs/stage_04_report.md`
- `docs/threat_model.md`
- `experiments/crypto/__init__.py`
- `experiments/crypto/arithmetic_experiment.py`
- `experiments/crypto/compare_profiles.py`
- `experiments/crypto/depth_experiment.py`
- `experiments/crypto/environment_check.py`
- `experiments/crypto/key_experiment.py`
- `experiments/crypto/linear_algebra_experiment.py`
- `experiments/crypto/model_fixtures.py`
- `experiments/crypto/packing_experiment.py`
- `experiments/crypto/polynomial_experiment.py`
- `experiments/crypto/process_isolation.py`
- `experiments/crypto/summarize.py`
- `pyproject.toml`
- `requirements-crypto.txt`
- `scripts/crypto_demo.py`
- `scripts/inspect_crypto.py`
- `tests/test_crypto_config.py`
- `tests/test_crypto_integration.py`
