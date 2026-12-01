# Integer selection benchmarks

The standalone gates reused one BinFHE STD128 context and evaluation key under OpenFHE Python 1.6.1.0.24.4. The native small LWE dimension was 554 and ciphertext modulus 2048. The bootstrap key took 5.74 seconds to generate and occupied 915,010,125 serialized bytes. Peak child RSS was 0.93 GiB across the complete 360.50-second run.

| Candidates | Score width | Trial | Expected / selected ID | Tournament seconds | Native binary gate calls |
| ---: | ---: | --- | ---: | ---: | ---: |
| 2 | 8 | Tie | 0 / 0 | 2.88 | 71 |
| 4 | 8 | Tie and negative entries | 1 / 1 | 9.36 | 213 |
| 8 | 8 | Tie and negative entries | 3 / 3 | 19.19 | 497 |
| 16 | 8 | Tie and negative entries | 7 / 7 | 42.32 | 1065 |
| 31 | 32 | Frozen natural EOS | 31 / 31 | 273.37 | 7170 |

Binary calls count XOR and AND. NOT calls are reported separately in the raw record. The 31-token run returned the expected encrypted fixed-point score 2768480. The five-bit identity occupied 22,425 serialized bytes.

## Direct conversion probes

| logQ | Scale | Nominal plaintext modulus | Exact integer codes | Overflow cases | Maximum real-equivalent error |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 25 | 1024 | 131072 | 4/4 | 0 | 0.000481 |
| 26 | 1024 | 262144 | 3/4 | 0 | 0.000496 |
| 26 | 65536 | 262144 | 2/4 | 2 | 55.999996 |

The secure CKKS ring was 16384 in the probe. The switched LWE dimension was 1305. Both model-scale values overflowed at scale 65536. The full three-probe process took 4.10 s and peaked at about 0.22 GiB. No output was decrypted to prepare an encrypted selector input.

The artifact summarizer is `python -m benchmarks.integer_selection`.


## Public-only full-vocabulary run

The trusted setup serialized 920,159,138 bytes of public inputs and evaluation material. The 915,010,125-byte bootstrapping key dominated the archive. Setup took 11.13 s. A distinct evaluator restored the public context and key, evaluated the tournament and produced one-hot output in 263.44 s. The evaluator phase including restore took 271.13 s and peaked at about 0.94 GiB RSS. End-to-end latency was 284.34 s. The returned 69 ciphertexts occupied 309,465 bytes.

The verifier obtained token 31 and score 327680 on the BOS-highest/EOS fixture, with exactly one set bit at EOS. The EOS output reuses lane 31. The public circuit adds 128 AND and five NOT calls for one-hot encoding to the 7,170 binary and 60 NOT calls in the same 31-candidate tournament. The Stage 7.1 public CKKS comparison had a 5,661,855,323-byte archive.

The 31 natural vectors in the forward conversion diagnostic took 5.76 s total and peaked at 187,637,760 bytes. The separate native arithmetic process took 26.71 s and peaked at 993,759,232 bytes.

## Encrypted decomposition

Arbitrary-function mode rejected the decomposition input at about 4.97 GiB peak RSS. Large-precision mode completed four decompositions in 57.05 s and peaked at approximately 4.97 GiB RSS. The next Boolean lookup was rejected by the backend modulus check. The first large-precision attempt stopped at the host memory reserve after 30.33 s.
