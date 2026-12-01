# Encrypted Aevyx-0R forward pass

The client uses the frozen token and position tables to embed the last 16 tokens, including BOS when it fits. Each valid row has one CKKS ciphertext. Its logical carrier has width 32 with the eight embedding values in lanes 0–7, a public constant one in lane 8, and zeros in the remaining lanes. The carrier repeats across physical slots. This padding applies to feature storage within a row. The number of context rows stays equal to the actual token count.

The trusted original reference computes q, K and V by affine projection. It computes the final query's scores as Kq divided by sqrt(8), aggregates scores against V with divisor 16, and adds the attention output affine projection to the last embedding. The feed-forward activation is z + z²/8. The final residual goes through the original language head.

The derived graph divides the query matrix and bias by 16 sqrt(8). It divides the expansion matrix and bias by eight, yielding t. Squaring and adding give U = t + t², and the original activation is 8U. The fused polynomial branch uses 8 W2 Whead. The residual branch uses Whead. A single final bias b2 Whead + bhead completes their sum.

## Packing and operation ledger

TenSEAL's unequal-size multiply replicates a scalar into the requested logical slots using a mask and rotations. The initial eight-lane experiment decoded accurate weighted values but left other slots inconsistent with the next matrix multiplication. Fixed-width carriers alone also produced large errors when intermediate vector biases were added. TenSEAL's vector plaintext addition encodes the supplied logical vector, so it does not repeat the bias across the physical slot carrier. The validated graph encodes intermediate affine biases in each projection matrix via the homogeneous constant lane. The final bias can use ordinary vector addition because the result goes to client decryption. [Pinned TenSEAL CKKS vector implementation](https://github.com/OpenMined/TenSEAL/blob/v0.3.16/tenseal/cpp/tensors/ckksvector.cpp)

| Longest-branch depth | Operation | Treatment |
| ---: | --- | --- |
| 0 | Load ordered encrypted rows | Check session, profile, and logical width |
| 1 | Q, K, V and attention residual affine | Ciphertext–plaintext diagonal products and rotations. The parallel residual affine adds the attention bias and preserves lane 8. |
| 2 | Q and K entrywise products | Ciphertext multiplication and automatic relinearization |
| 3 | Packed score reduction | A public matrix sums the first eight entries and writes the score in each of the first eight lanes |
| 4 | Weighted value and streaming sum | Ciphertext multiplication, automatic alignment and relinearization, and ciphertext addition |
| 5 | Attention output and residual | Public projection followed by automatic alignment and addition |
| 6 | Scaled expansion | Public projection with homogeneous bias |
| 7 | Square and quadratic residual | Ciphertext square, relinearization, rescaling, and alignment. The H-head branch independently projects at level 6. |
| 8 | Fused polynomial head, residual head addition and final bias | Public matrix multiplication, alignment, and additions |

The packed reduction consumes the extra level relative to the seven-level ideal. It avoids a scalar encryption round trip and preserves the periodic carrier required by later rotations. The evaluator only holds the accumulated weighted value and the active projected row, in addition to the final query and residual inputs.

The native trace records dimensions, chain index, remaining moduli, scale, component count, and pre-operation argument snapshots. Plaintext matrix multiplication contains native rotations and diagonal masks. TenSEAL does not expose individual internal rotation counts in this interface. Branch alignment is visible from the input and output native levels. The implementation uses TenSEAL alignment and does not set ciphertext scale metadata manually.

Each request returns one 32-logit ciphertext. The persistent evaluator loads only the derived decoder bundle and the serialized public context. It returns ciphertext and diagnostics on the same local pipe. The client performs final decryption and greedy selection with BOS excluded and EOS allowed.
