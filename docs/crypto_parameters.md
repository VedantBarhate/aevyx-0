# CKKS parameters

| Profile | Degree | Coefficient-modulus bits | Total bits | Scale | Nominal rescaling levels |
| --- | ---: | --- | ---: | ---: | ---: |
| Basic | 8192 | 60, 40, 40, 60 | 200 | 2^40 | 2 |
| Intermediate | 16384 | 50, eight 30-bit primes, 50 | 340 | 2^30 | 8 |
| Higher precision | 16384 | 60, seven 40-bit primes, 60 | 400 | 2^40 | 7 |

Application validation compares requested modulus bits with the standard 128-bit SEAL limits of 109, 218, 438, and 881 at degrees 4096, 8192, 16384, and 32768. The backend constructs the requested context without a security override. The Windows wheel exposes native parameters but fails to convert the high-level security qualifier enum. The laboratory checks native degree, modulus prime bit sizes, and scale, then rebuilds the actual native parameters through the SEAL binding with TC128 explicitly selected and checks parameter acceptance. Independent security assurance would require a separate audit. [Microsoft SEAL parameter limits](https://github.com/microsoft/SEAL/blob/main/native/src/seal/util/hestdparms.h)

The final modulus prime is reserved for key switching at setup. Native starting modulus counts and the longest measured chains are in the [Stage 4 report](stage_04_report.md). Rescaling levels are operation-dependent. The deepest feasible workflow also depends on precision, rotations and residual alignment.

## Preferred Stage 5 starting profile

Higher precision met all isolated validation and stress targets and all four short-chain targets. It supported 7 target-compliant repeated squarings. Intermediate reached eight native steps and missed error limits in deep chains and the dot-then-multiply probe. Row-wise packing keeps the first integrated projections and residual layouts straightforward. The estimated eight-level fused schedule remains unverified.

The separate native SEAL index probe read each ciphertext's parameter ID and matching context-data chain index.

- basic used indices 2 → 1 → 0.
- intermediate used indices 8 → 7 → 6 → 5 → 4 → 3 → 2 → 1 → 0.
- higher_precision used indices 7 → 6 → 5 → 4 → 3 → 2 → 1 → 0.

Reproduce these indices with `python -m experiments.crypto.depth_experiment --native-index`. The probe generates a separate key session without rotation keys.
