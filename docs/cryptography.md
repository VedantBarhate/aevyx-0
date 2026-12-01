# CKKS laboratory

Homomorphic encryption lets an evaluator transform ciphertexts so that decryption yields the corresponding numerical result. CKKS encodes batches of real or complex values and provides approximate arithmetic. Each experiment starts with a new asymmetric TenSEAL context. The client keeps the secret key in memory and sends the evaluator a serialized public context and ciphertext envelopes. Relinearization reduces the component count after ciphertext multiplication. Galois keys support slot rotations used by reductions and plaintext matrix multiplication. [TenSEAL documentation](https://github.com/OpenMined/TenSEAL)

Multiplication increases scale. Rescaling drops a coefficient modulus and lowers scale, consuming depth. Modulus switching aligns branches at compatible levels. In this laboratory, TenSEAL automates these operations. The traces record native remaining modulus count, scale, and ciphertext component count. The BFV invariant noise budget has a different interpretation and is outside these CKKS traces. [Microsoft SEAL CKKS example](https://github.com/microsoft/SEAL/blob/main/native/examples/5_ckks_basics.cpp) [Microsoft SEAL BFV example](https://github.com/microsoft/SEAL/blob/main/native/examples/1_bfv_basics.cpp)

CKKS exposes degree divided by two physical complex slots. The pinned TenSEAL vector source replicates a logical chunk into slots on encoding and limits decryption to the declared logical length. The laboratory enforces one ciphertext per logical vector. Rotations were exercised through dot products, reductions, and matrix operations. [Pinned TenSEAL CKKS vector source](https://github.com/OpenMined/TenSEAL/blob/v0.3.16/tenseal/cpp/tensors/ckksvector.cpp)

## Packing and future final-position graph

Row-wise packing holds one row in each of 16 ciphertexts. It directly supports independent public projections. Flattened packing uses one ciphertext and needs block-diagonal public matrices or masks and rotations to avoid mixing rows. Feature-wise packing uses eight ciphertexts and may support computation across aligned time slots. Feature projections then mix ciphertexts with public coefficients. The measured layout operations act on individual packed vectors. See the [measured comparison](stage_04_report.md).

The following graph is an analytical estimate. Parallel nodes consume the maximum depth of their incoming branches.

| Stage | Dependency and arithmetic | Cumulative levels on the longest branch |
| --- | --- | ---: |
| Q, K, V | Three parallel ciphertext-plaintext affine projections | 1 |
| Final-query scores | Ciphertext dot products with reductions and rotations | 2 |
| Value aggregation | Ciphertext-ciphertext products followed by sums | 3 |
| Attention output and H | Public projection, bias, and residual addition | 4 |
| FF expansion to Z | Public affine projection | 5 |
| Polynomial F | Square, public 0.125 multiplication, aligned addition | 7 |
| FF contraction and Y | Public affine projection and aligned residual | 8 |
| Vocabulary head | Public affine projection | 9 |

The estimate assumes public score scaling can be folded into Q's linear coefficients and bias, and the aggregation divisor can be folded into the attention output weights without changing its bias. Explicit scalar multiplications can consume extra levels. By affine linearity, a future implementation could project the H residual branch and compose the FF contraction with the head on the F branch, then align and add them. This suggests an eight-level lower-complexity route under the same assumptions. Derived weights and branch-level agreement would need verification.

Each actual earlier position is visible to the final query. Fixed-length padding would require excluding padded keys and values, keeping final-query placement and learned positional indices consistent, and checking the level cost of any additional masks. No complete encrypted graph was run in this stage.
