# Stage 7.2 selection algorithm

## Packed dominance

The public schedule covers all 465 unordered pairs among IDs 0 to 29 and 31. Each candidate has exactly 30 incident comparisons. The native gates use four or eight synthetic candidates. At full vocabulary the output would have to be reconstructed into 32 lanes, with lane 30 set to zero by public wiring. Rotations and plaintext masks construct both operands of each packed comparison from one encrypted score vector. The greater score wins. With the observed negative-difference indicator, the lower-ID lane uses the complement and the higher-ID lane uses the indicator directly. A native exact zero can still be perturbed by conversion and ciphertext noise.

A second sparse public slot map reconstructs favorable indicators. A balanced ciphertext product reduces the factors for each candidate and returns the encrypted indicator. The circuit can also apply the cubic t²(3 − 2t) after reduction. Each output is built before trusted verification. No plaintext score or indicator is fed back into the circuit. Completed native calls provide level and runtime measurements.

## Rank count and tournament

Ranking sums favorable indicators and compares the encrypted rank with the midpoint between 29 and 30 for the full vocabulary. If every favorable factor has absolute error at most ε, the rank error is at most 30ε. A sufficient pre-threshold condition is ε < 1/60 before switching or threshold error. A product winner requires much tighter factors. Holding its indicator above 0.99 requires ε ≤ 1 − 0.99^(1/30), about 0.000335. Those bounds do not turn an incorrect comparison into a correct result.

The tournament candidate carries the original score and scalar ID through two encrypted multiplexers. After each native comparison, the bit selects between the original encrypted alternatives. A scalar ID offers a low footprint and leaves one-hot conversion for another encrypted circuit. It cannot directly index an embedding.

## Comparison scope

The standard-security setup probe accepted logQ 26, which gives a nominal 262144 plaintext modulus and restores the ±128 signed window at scale 1024. The tested logQ 29 and 30 settings were rejected for the CKKS switching-modulus relation. An accepted setup establishes parameter support for that context. Numerical support depends on the native comparison results.

A positive common affine map preserves exact order but scales small gaps along with the full domain. For CKKS-only comparison, the composed cubic g(z) = z(3 − z²)/2 preserves sign and maps [-1, 1] into itself. At small z its slope is 1.5, so margins take many rounds to amplify. The ideal arithmetic measurements exclude CKKS noise and refresh. [OpenFHE 1.5.1 native BinFHE setup](https://github.com/openfheorg/openfhe-development/blob/v1.5.1/src/binfhe/lib/binfhecontext.cpp).


At 2, 4 and 8 usable comparisons per batch, vocabulary-wide dominance needs 233, 117 and 59 comparison calls respectively. At the measured 36.50 s mean for a four-slot call, all 117 calls would take about 71 minutes before packing and reduction. The estimate assumes similar batches and is not a native full-width measurement.
