# Radix transformer workloads

The scheduler counts the frozen graph's operations before benchmarking. Rows count final-position affine operations, all per-context keys and values, the two attention product families and one activation square per feed-forward coordinate. The vocabulary head computes all 32 lanes. The selector performs 30 matches over 31 eligible IDs.

| Context | Affine lanes | Public affine products | Private attention products | Squares | Rounding operations |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 88 | 768 | 16 | 16 | 114 |
| 2 | 104 | 896 | 32 | 16 | 132 |
| 4 | 136 | 1,152 | 64 | 16 | 168 |
| 8 | 200 | 1,664 | 128 | 16 | 240 |
| 12 | 264 | 2,176 | 192 | 16 | 312 |
| 16 | 328 | 2,688 | 256 | 16 | 384 |

These are graph operations rather than programmable bootstrap counts. The memory and power-of-two rounding costs depend on the chosen ciphertext width and backend. The benchmark generator uses exact native query, dot and weighted-value component timings when they are available.

## Verified public-only query

The optimized query used multiplication by the magnitude of each negative public coefficient followed by encrypted negation. It returned all eight exact signed Q16 outputs using the same security parameters. The evaluation took 328.03 seconds and the complete run took 352.25 seconds, with a peak process-tree RSS of 222,048,256 bytes. The combined baseline probe reached the 600-second guard in the private-dot phase and returned no verified combined output.

The measured eight-lane query alone gives a rough affine-only projection of 3,936 seconds at context 1 and 13,777 seconds at context 16, treating the 768 and 2,688 public affine products as query-equivalent work. Those estimates exclude attention, activation products, selector work and fixed protocol costs. The 600-second guard was retained.

## Native full-vocabulary selector

Two TFHE-rs standalone trials each processed 31 eligible encrypted signed scores. The BOS-highest case selected EOS, and the equal-maximum case kept the lower eligible ID. Both returned the exact selected score and encrypted one-hot output. The two tournaments took 51.75 and 51.90 seconds. The one-hot operations took 2.21 and 2.11 seconds. The guarded process completed both trials with around 0.16 GiB peak RSS. These inputs were encrypted independently of a transformer, and the selector verifier ran in the trusted process.

## Verified private attention component

A separate guarded native process encrypted the frozen reference query, key and first value coordinate. TFHE-rs used its native batched ciphertext sum for the eight private products. The exact Q16 query-key dot took 164.02 seconds. The normalized weighted-value contribution took 28.86 seconds. The process peaked at 183,226,368 bytes RSS and used no guest swap. The probe verified its final diagnostics after evaluation and performed no intermediate decryption. The query inputs were prepared independently of the native public-affine worker.

## Measured-component full-forward projection

The projection uses the verified four-thread query and private attention rates, the four-thread arithmetic timings, and the graph operation counts above. It scales affine products by the frozen query's measured throughput and scales private products by the measured dot and weighted component costs. Different coefficients, affine fan-ins and carry states can change actual latency. The selector, setup, serialization and verification are excluded.

| Context | Estimated forward seconds | Estimated forward hours | Multiple of 600 s |
| ---: | ---: | ---: | ---: |
| 1 | 4,773 | 1.33 | 8.0 |
| 4 | 7,891 | 2.19 | 13.2 |
| 8 | 12,047 | 3.35 | 20.1 |
| 12 | 16,204 | 4.50 | 27.0 |
| 16 | 20,361 | 5.66 | 33.9 |

The complete model did not run. At the measured radix rates, full affine work dominates at every context. The 26.03-second private product and 23.91-second square also make the private workload substantial. The independent selector's approximately 52-second tournament is small relative to the forward estimate.

## Thread measurements

All four arithmetic runs used the same release binary and parameter set. Each row checks an encrypted addition, subtraction, negative public scalar product, private product, square and nine signed nearest-even cases. Times are seconds on this machine. Each primitive is a single sample. Rounding is the nine-case batch.

| Rayon threads | Add | Subtract | Public scalar | Private product | Square | Rounding batch |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2.32 | 2.23 | 27.88 | 61.51 | 68.11 | 44.29 |
| 2 | 1.38 | 1.40 | 16.37 | 39.15 | 33.89 | 23.73 |
| 4 | 1.31 | 1.38 | 10.18 | 26.03 | 23.91 | 22.07 |
| 8 | 0.84 | 0.88 | 6.72 | 15.17 | 14.86 | 16.63 |

The public scalar sample uses the library's direct negative-scalar operation. The frozen public query uses the magnitude-and-negate optimization. The measured four-thread projection is based on complete four-thread query and attention runs. The eight-thread microprofile alone cannot establish full-model speedup.

Stage 7.4's public-only OpenFHE query benchmark verified one output lane in 267.37 seconds. The Stage 7.5 TFHE-rs run verified eight lanes in 328.03 seconds, or about 41.00 seconds per lane when averaged across that query. The inputs and security configurations are described in the respective reports, and the measurements use different output geometry. [Stage 7.4 benchmarks](integer_transformer_benchmarks.md).
