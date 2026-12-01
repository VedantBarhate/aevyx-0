# Stage 7.3 fixed-point analysis

The encoding rounds the exact binary input value times 2^f to the nearest integer with ties to even. Signed scores outside the selected width raise an overflow error. No clipping or modular wrapping is applied. Selection uses the lower eligible ID on quantized equality. The Boolean comparison does not subtract signed operands.

The analysis sweeps widths 16, 24, 32, 40 and 48 against 8, 12, 16 and 20 fractional bits. At width 32 and 16 fractional bits, both the established score enclosure [-14287, 14570] and the eligible difference bound 18735 fit, including a one-code rounding allowance for differences.

| Fixture group | Fixed-point agreement with Float64 | Overflow | Quantized top ties | Maximum representation error |
| --- | ---: | ---: | ---: | ---: |
| Natural | 31/31 | 0 | 0 | 0.000007627 |
| Synthetic policy | 10/10 | 0 | 2 | 0 |
| Stress | 5/6 | 0 | 1 | 0.000006812 |

The original Float64, rounded fixed-point and native encrypted results are separate denominators. The stress disagreement exists before encryption. Empirical representation errors do not bound later homomorphic conversion.

## Fixed-point transformer fallback

The plaintext fallback evaluates the original frozen equations using arbitrary-size integer accumulators. It separately rounds encoded weights, embeddings and inverse square root, then performs ties-to-even rescaling after linear maps, the score product, attention aggregation and the quadratic term.

| Fractional bits | Natural greedy agreement | Maximum logit error | Peak observed accumulator magnitude bits |
| ---: | ---: | ---: | ---: |
| 8 | 29/31 | 0.491161 | 23 |
| 12 | 31/31 | 0.0380091 | 31 |
| 16 | 31/31 | 0.00247603 | 39 |
| 20 | 31/31 | 0.000117523 | 47 |

These accumulator figures are empirical magnitude bits and exclude a sign bit. They are not certified accumulator widths. The simulation is independent numerical evidence for a fallback. Native word probes do not implement the full transformer.
