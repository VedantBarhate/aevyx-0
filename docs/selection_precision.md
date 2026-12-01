# Selection precision

Exact-rational interval propagation encloses the real-valued forward equations for the exported binary Float64 weights and every token ID at every position. It accounts for signed affine terms, dot products, attention aggregation and both residuals. The quadratic interval includes its stationary point at -4. The square root of eight is enclosed by two rational bounds and displayed end points are rounded outward.

At length 16 the conservative logit interval is [-524851500, 588045422]. Bounding head differences directly gives an eligible pairwise magnitude bound of 714295484. Independent interval coordinates make these bounds loose. The 31 frozen natural fixtures span [-54.366161, 42.243660], with a maximum within-fixture span of 78.459647. The empirical interval gives no global no-wrap guarantee. The bound concerns model mathematics and does not include inference or switching noise.

A second exact-rational bound fixes the final token and enumerates each allowed token choice in each earlier row. It keeps query/key/value coupling within each row and folds the attention output projection into the value contribution before taking the row extrema. At length 16 it tightens the logit interval to [-15076, 15735] and the eligible difference magnitude to 19740. This stronger bound still exceeds the nominal 128-unit switching half-range. Covering that conservative difference bound at scale 512 would require a nominal signed plaintext modulus above 20,213,760 before adding a rounding reserve. This is arithmetic only. No native parameter support was established at that modulus.

| Modulus | Scale | Nominal step | Signed half-range | Natural dominance / tournament winners | Stress dominance / tournament winners |
| ---: | ---: | ---: | ---: | --- | --- |
| 131072 | 256 | 0.00390625 | 256 | 31/31 / 31/31 | 4/6 / 4/6 |
| 131072 | 512 | 0.001953125 | 128 | 31/31 / 31/31 | 3/6 / 3/6 |
| 131072 | 1024 | 0.0009765625 | 64 | 30/31 / 31/31 | 3/6 / 3/6 |
| 262144 | 1024 | 0.0009765625 | 128 | 31/31 / 31/31 | 3/6 / 3/6 |
| 262144 | 2048 | 0.00048828125 | 64 | 30/31 / 31/31 | 3/6 / 3/6 |

These are quantization-only results. The 64-unit profiles wrapped two natural pair differences. Both 128-unit profiles wrapped 30 stress pair differences. All profiles matched the ten synthetic winners in this idealization. Quantized equality can absorb legitimate margins. With a proven per-logit perturbation bound ε, a top-two margin above 2ε preserves the winner before switching. A separate comparison-error budget is then necessary.

## Native signed comparisons

One standard-security OpenFHE 1.5.1 context used CKKS ring 32768 and FHEW dimension 1305. The native FHEW plaintext modulus was 131072. Each packed call used fresh encryption at offsets -50, 0 and 50. Both scales shared the key session. The native sign convention was 1 for a negative difference.

| Scale | Strict signs correct | Failed differences | Equality probes | Packed-call seconds | Maximum indicator error |
| ---: | ---: | --- | --- | --- | ---: |
| 512 | 12/14 | -0.001, -0.0001 | 2, returned near zero | 57.55, 45.66 | 0.999890 |
| 1024 | 13/14 | -0.0001 | 2, returned near zero | 43.57, 43.56 | 0.999347 |

There were zero invalid native outputs. Both signs at 0.00423639 were correct at either scale. The smallest tested magnitude with both signs correct was 0.00423639 at scale 512 and 0.001 at scale 1024. The equality results describe those four probes. A native selector has no verified exact lower-ID policy from these samples. The full experiment took 260.14 seconds at 5.67 GiB peak RSS. Scale 1024 narrows the domain to about 64, and the frozen natural fixtures contain wider differences. The larger-modulus rows above remain analytical candidates.
