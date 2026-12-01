# Stage 7.1 selection recovery

Stage 7.1 screened three approaches against the preserved 47-fixture manifest. The screen uses exact rational logit differences, nearest ties-to-even integer quantization, signed modular decoding and lower eligible ID on quantized equality. BOS ID 30 is excluded and EOS ID 31 is eligible. This is a mathematical experiment. Native ciphertext tests have a separate evidence record.

| Design | Work for 31 eligible IDs | Remaining gate |
| --- | --- | --- |
| OpenFHE native argmax | One packed call and five tournament rounds | Verified 32-slot indicator, sufficient depth and supported signed range |
| Hierarchical tournament | 30 pairwise decisions over five rounds, potentially batched | Carry the original winner identity and its maximum as encrypted values through every round |
| Pairwise dominance | 465 directed pair outcomes, using one result per unordered pair, then reduction | Resolve ties consistently and reconstruct the encrypted indicator under the available comparison and multiplication budget |

A hierarchical circuit can propagate two disjoint child indicator vectors with an encrypted choice bit and its complement. This requires aligned levels, a switchable encrypted winning score, relocation to the next packing layout, and verified noise at every round. An exact Boolean dominance circuit multiplies the 30 favorable comparison indicators for each eligible token. A balanced product takes five multiplication layers after comparison. A wrapped or misclassified comparison can create cycles or remove the unique unbeaten token. There is no encrypted composition, bridge or refresh measurement on actual selector outputs.

The measured Stage 7 comparison profile remains a laboratory reference. The recovery work provides no verified full-vocabulary configuration to select for migration.

## Native indicator recovery

The ciphertext polynomial f(t) = t?(3 - 2t) contracts small errors near zero and one. It cannot fix an incorrect winning region. All results below are separate key sessions and therefore report observed outcomes rather than a controlled before-and-after difference.

| Eight-slot trial | Result | Maximum indicator error | Sum error | Native argmax s | RSS GiB |
| --- | --- | ---: | ---: | ---: | ---: |
| Stage 7 standard, no correction | Correct winner, exceeds slot target | 0.011607 | 0.000784 | 103.29 | 5.83 |
| Stage 7.1 cubic, depth 16 | OpenFHE rejected the corrected ciphertext at verification | Unavailable | Unavailable | 74.19 | 5.82 |
| Stage 7.1 cubic, depth 18 | Correct winner and both indicator targets met | 0.000718 | 0.000435 | 83.29 | 6.34 |

The successful profile kept HEStd_128_classic and STD128 and selected CKKS ring 32768, scale modulus 35 bits, first modulus 48 bits and five HYBRID digits. The correction took 0.086 s. The indicator moved from native level 14 to level 16, with noise-scale degree 2. With depth 18 this leaves one nominal usable level, subject to testing on downstream operations. The decrypted maximum value had error 0.05584. The selected index was 7. The comparison against depth 16 changes the first modulus and key-switch partition alongside depth, so the data does not isolate a single cause.
