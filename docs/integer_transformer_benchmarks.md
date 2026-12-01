# Integer transformer benchmarks

Native measurements use OpenFHE Python 1.6.1 and BinFHE STD128 under the existing WSL2 environment. Binary gate counts include XOR, AND and OR. NOT counts are separate.

| Native isolated operation | Binary gates | NOT | Evaluation seconds | Exact |
| --- | ---: | ---: | ---: | --- |
| Frozen query lane 0, eight input coordinates | 7,127 | 935 | 280.63 | Yes |
| Signed six-bit product | 292 | 14 | 14.67 | Yes |
| Negative halfway rescale, ties-to-even | 40 | 0 | 1.94 | Yes |
| Signed six-bit addition | 28 | 0 | 1.05 | Yes |
| Signed six-bit subtraction | 28 | 8 | 1.11 | Yes |
| Specialized signed six-bit square | 120 | 14 | 5.42 | Yes |

The guarded arithmetic and query process took 310.24 seconds end to end. It peaked at 999,481,344 bytes RSS, about 0.93 GiB. Key generation took 5.29 seconds. The evaluation key occupied 915,010,125 bytes. The signed addition, subtraction and square ran in a separate arithmetic-only process. The harness decrypted each probe output only after evaluation.

The measured signed-digit query circuit has 7,127 binary gates. A symbolic unsigned-magnitude binary shift/add baseline with final sign handling uses 6,738 gates for the same lane. The signed-digit representation is sparser for some coefficients, but its subtraction overhead outweighed the savings in this lane. The baseline difference is about 5.5 percent and would leave the full computation outside the budget. This was a gate-count comparison.

## Public-only affine verification

The separate-process query lane agreed exactly with the independent integer reference. Evaluation took 267.37 seconds and the complete experiment took 283.44 seconds. The worker peaked at 1,000,919,040 bytes RSS, about 0.93 GiB. The public archive contained 915,692,078 bytes. The 21 encrypted output bits occupied 94,185 bytes. No intermediate value was decrypted.

## Projected full prediction

The total counts below come from executing the same Boolean schedule with opaque symbolic input bits and public constant folding. Only the query and arithmetic probes above are native timing measurements. Runtime projection uses 280.63 seconds per 7,127 binary gates, approximately 39.4 milliseconds per binary gate. It excludes setup and serialization and assumes a similar serial gate mix.

| Context | Forward binary gates | Selector binary gates | Projected hours |
| ---: | ---: | ---: | ---: |
| 1 | 1,015,208 | 8,207 | 11.19 |
| 2 | 1,221,792 | 8,627 | 13.46 |
| 4 | 1,603,629 | 9,047 | 17.64 |
| 8 | 2,366,820 | 9,467 | 25.99 |
| 16 | 3,831,055 | 9,887 | 42.01 |

At context 16, Q/K/V projections account for about 1.86 million binary gates, attention for 1.13 million, feed-forward for 410,360 and the output head for 427,014. At context 1, Q/K/V and attention alone need 296,682 binary gates, roughly 3.25 hours at the measured rate. That estimate gated the native attention and full-transformer trials. The context-16 selector accounts for roughly a quarter of one percent of forward gate volume.

Reproduce symbolic counts with `python -m benchmarks.integer_transformer` and the public constant comparison with `python -m experiments.crypto.integer_arithmetic_profiles`. Raw results are under `runs/stage_07_4`.
