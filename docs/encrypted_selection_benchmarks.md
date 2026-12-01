# Stage 7 encrypted selection benchmarks

These measurements use CPU-only Ubuntu 24.04.3 under WSL2 on the existing Ryzen 5 5600H Windows host. The guest reported 7607 MiB of RAM and 2048 MiB of swap. Native gates run sequentially with two OpenMP threads. The supervised runner samples process RSS, available guest memory, and swap. Its resource guard reserves 512 MiB for the guest and caps native-process RSS at 8 GiB or the smaller available guest budget.

| Experiment | Secure setup | Native operation | Peak RSS | Result |
| --- | --- | ---: | ---: | --- |
| CKKS square, 2 slots | CKKS classical 128-bit | 0.020 s | 0.042 GiB | Max error 2.82e-13 |
| Standard signed comparison, 2 slots | CKKS classical 128-bit and FHEW STD128 | 78.53 s | 6.89 GiB | Both signs correct, max indicator error 2.25e-5 |
| Compact comparison, initial 5 GiB guard | Same security settings | Unreached | 5.000 GiB at stop | Switching-key generation stopped at 76.64 s |

The standard comparison took 148.96 s overall. Switching-key generation took 66.81 s. OpenFHE returned the two sign slots at CKKS level 11. The first native run measured process high-water RSS. The later supervisor samples memory and saves a result even if it terminates the experiment.

## Compact profile comparison precision

The compact comparison used ring dimension 32768, eight signed differences, and a single packed operation. It took 61.98 s, returned level 11, and peaked at 5.68 GiB. The decoded signed comparisons were correct in six of eight lanes.

| Absolute margin | Expected negative/positive indicators | Observed indicators | Decisions correct |
| ---: | --- | --- | ---: |
| 3 and 7 respectively | 1 / 0 | 0.999858 / 0.000289 | 2/2 |
| 0.00423639 | 1 / 0 | 1.000052 / 0.000141 | 2/2 |
| 0.001 | 1 / 0 | 0.000400 / 0.000954 | 1/2 |
| 0.0001 | 1 / 0 | 0.000161 / 0.000463 | 1/2 |

The margin of 0.00423639 matches the smallest Stage 6 reference margin, but the two successful synthetic probes do not establish a reliable encrypted selection envelope. The two failed negative signs are meaningful precision failures.

## Direct switching and CKKS refresh

| Experiment | CKKS ring | Native operation | Peak native RSS | Result |
| --- | ---: | ---: | ---: | --- |
| CKKS-to-FHEW, two signed slots | 16384 | 0.047 s | 0.122 GiB | Residues 131070 and 4 decoded to -2 and 4 |
| Secure CKKS bootstrap, eight slots | 131072 | 82.90 s | 5.55 GiB | Three nominal levels remained, max error 3.06e-5 |

The direct-switch context initially failed with three HYBRID digits over four towers. Setting two digits passed OpenFHE's native parameter checks and completed the switch. The bootstrap used depth 23, 60/59-bit first/scaling moduli, and a [3, 3] transform budget. Its key generation took 27.12 s. The test encoded at level 22 with one nominal level available. The result was at level 19 with three usable levels after accounting for scale degree. Maximum error before refresh was 2.57e-14. This used a separate context for a small numerical vector.

## Packed maximum and one-hot feasibility

| Candidates | Variant | Argmax s | Peak native RSS GiB | Winner agrees | Maximum error | Largest indicator error | Sum error |
| ---: | --- | ---: | ---: | --- | ---: | ---: | ---: |
| 2 | Standard compact | 53.46 | 5.66 | Yes | 0.00519 | 0.00156 | 0.000123 |
| 4 | Standard compact | 49.31 | 5.75 | Yes | 0.01274 | 0.00333 | 0.000202 |
| 8 | Standard compact | 103.29 | 5.83 | Yes | 0.05672 | 0.01161 | 0.000784 |
| 8 | Alternative compact | 151.51 | 5.83 | Yes | 0.03444 | 0.01219 | See raw record |
| 16 | Standard compact, 35-bit scale | Unreached | 6.42 sampled | Unavailable | Unavailable | Unavailable | Unavailable |
| 32 | Standard compact, 32-bit scale | 288.05 | 6.42 | Verification rejected | Unavailable | Unavailable | Unavailable |

The 16-slot gate selected ring dimension 65536 and stopped during switching-key generation at 86.26 s when available guest memory crossed the 512 MiB reserve. The four-slot record was originally classified against an extra maximum-value tolerance. Its measured one-hot and sum errors pass the specified 0.01 targets. Neither eight-slot variant met the maximum one-hot error target, even though both selected the expected index. Native one-hot values are approximate CKKS ciphertext slots.

The 32-slot BOS-highest/EOS probe reached the BOS mask and native argmax. The supervisor stopped it after 197.43 s at about 6.44 GiB sampled RSS when guest availability fell to about 501 MiB. It returned no indicator.
 
For the two-, four-, and eight-slot standard profiles, packed inputs serialized to 9,440,781, 9,965,183, and 10,489,593 bytes respectively. Indicator ciphertexts serialized to 3,148,661, 3,148,709, and 3,148,765 bytes. Their OpenFHE output levels were 12, 13, and 14. Those values are levels consumed within each profile. They do not use TenSEAL's remaining-chain indexing.

The OpenFHE 1.6.1 separate-process prototype did not reach evaluator reconstruction. Its WSL-native retry stopped during public evaluation-key export at 161.49 s and 6.42 GiB sampled process RSS. Full public archive size and separate evaluator latency are unavailable.

See the [Stage 7.1 resource feasibility](resource_feasibility.md) for the follow-up experiments.
