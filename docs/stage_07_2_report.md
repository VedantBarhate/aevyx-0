# Stage 7.2 verification report

The Stage 7 and 7.1 reference trials remain intact. Stage 7.2 moves to packed pairwise composition and tests lower memory footprints, encrypted rank counts, and two-round score and identity propagation. The previous full-width native argmax was left as a reference. The model, decoder policy and all 47 fixtures remain frozen. The Aevyx-0R checkpoint SHA-256 is `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`. Preservation checks cover the 79 existing identities and 13 additional Stage 7.1 JSON records.

- [Selection circuit and alternative designs](selection_algorithm.md)
- [Integrated selection status](integrated_selection.md)
- [Stage 8 readiness](stage_08_readiness.md)
- [Stage 7 report](stage_07_report.md)
- [Stage 7.1 recovery report](stage_07_1_report.md)

## Bounded native gates

The standard-security profiles use CKKS HEStd_128_classic and FHEW STD128. Parameter acceptance is not an independent audit. Tests ran sequentially with a 512 MiB WSL guest reserve, 8 GiB process ceiling, and 600-second child limit. The improved supervisor records process-tree RSS, guest RAM, swap, disk usage and active phase. Where Windows interop is available it applies a separate 384 MiB host reserve. No WSL settings were changed.

The initial eight-slot packing profile for four candidates stopped during its first native comparison after 194.32 s. Peak sampled child RSS was 6,898,442,240 bytes, and only 533,823,488 bytes were available in the guest. Switching-key generation was completed and showed a peak of 6,588,592,128 bytes. The retry uses four slots and a smaller CKKS chain. The first lean diagnostic found a packing-width mismatch. The old mask length eight reached a four-slot plaintext encoder and was corrected before the rerun.

## Reproduction

```powershell
python -m experiments.crypto.selection_domain_analysis
python -m benchmarks.selector_completion
wsl -d Ubuntu --cd /mnt/d/aevyx-0 -- .venv-openfhe/bin/python -m experiments.crypto.selection_domain
wsl -d Ubuntu --cd /mnt/d/aevyx-0 -- .venv-openfhe/bin/python -m experiments.crypto.selection_domain --native
wsl -d Ubuntu --cd /mnt/d/aevyx-0 -- .venv-openfhe/bin/python -m experiments.crypto.packed_dominance 4 --lean
```

Additional measured routes use `python -m experiments.crypto.packed_dominance 8 --lean`, `python -m experiments.crypto.packed_dominance 4 --lean --rank`, and `python -m experiments.crypto.selection_tournament` inside the same WSL virtual environment.

The eight-candidate circuit is gated by the four-candidate native result. The two-round encrypted tournament provides a bounded alternative. Results are under `runs/stage_07_2`.

## Four-candidate composition verified

The four-slot run used depth 17, scale 33 bits, first modulus 48 bits, ring 32768, five HYBRID digits, and only three packing rotations. It encrypted one score vector, reused the same standard-security switching keys for two comparison calls, and verified encrypted dominance for an exact-tie fixture. The lower tied ID 1 won this trial.

| Phase | Measured seconds | Native output level |
| --- | ---: | ---: |
| Switching-key generation | 63.49 | ? |
| Pack six usable lanes across two calls | 2.71 | 0 before deferred rescale |
| Native comparison | 38.54 + 34.47 | 11 |
| Reconstruction | 0.65 | 12 |
| Balanced product | 0.14 | 14 |
| Cubic correction | 0.07 | 16 |

The raw indicator maximum error was 0.003396 and sum error 0.001984. Cubic correction yielded maximum error 0.002464 and sum error 0.002459. Both meet the 0.01 targets. Final ciphertext payloads were 3,673,343 and 2,624,531 bytes. The full run was 147.37 s and 6.22 GiB peak child RSS. The minimum observed Windows availability was 1021 MiB and guest availability was about 707 MiB, with zero sampled swap use.

## Range and alternative comparison

The previous conditioned difference bound of 19740 tightened to 18735. Exact-rational interval propagation splits the widest post-attention coordinate into four subintervals for each fixed final token, preserves all branches and rounds the results outward. The certified width-16 logit interval is [-14287, 14570]. This still exceeds the nominal 128-unit switching half-range. It also excludes CKKS and switching error. The observed natural fixture span remains 78.459647.

An ideal CKKS-only composed cubic would need 28 rounds and 56 ideal multiplicative layers to move a 0.00423639 margin scaled into [-128, 128] to 0.98 of its signed endpoint. Using the certified half-range takes 40 rounds and 80 layers. These are mathematical feasibility figures. A numerical native CKKS-only selector was not established.

## Eight-candidate gate and scaling

The lean eight-slot profile stopped on the guest reserve at its first comparison after 126.52 s. The child reached 6,885,318,656 bytes RSS and guest available memory fell to 535,232,512 bytes. Setup had reached 6,418,456,576 bytes RSS. Rank-count summation and its encrypted midpoint comparison were downstream of this stop and returned no outputs. The four-slot path is the verified composition reference.

No full 465-comparison schedule was executed. Even using the working four-slot profile, 117 calls at the observed 36.50 s mean project to about 71 minutes of comparison work before packing or reconstruction. The eight-slot path would require 59 calls, and its current memory test stopped on the first call. The dimensions and thresholds are public. The implementation never chooses its comparison batches based on private logits.

### Native larger-modulus results

| Setup | Native setup | Nominal half-range | Strict signs correct |
| --- | --- | ---: | ---: |
| logQ 25, scale 512 | Accepted, (p=131072) | 128 | Stage 7.1 reference |
| logQ 26, scale 1024 | Accepted, (p=262144) | 128 | 6/8 |
| logQ 29 and 30 | Rejected by the CKKS switching-modulus relation | ? | ? |

The logQ-26 test recycled one standard-security context for two fresh four-slot encryptions. Ring dimension was 32768 and LWE dimension 1305. The comparisons returned at level 11 and took 39.82 and 33.63 s. Decoded threshold signs were correct for both directions at magnitudes 78.459647 and 0.001. The negative probes at 0.00423639 and 0.0001 failed. Maximum observed indicator error was 0.969983 on the missed 0.00423639 probe. Correct sign readings include some indicators far from exact Boolean values. The experiment took 143.32 s and peaked at 5.72 GiB RSS. It establishes a tested wide-gap capability, with significant gaps in precision.

## Native two-round tournament

The circuit used one encrypted vector with a cross-group gap of 0.00423639 and carried scores and original scalar IDs through both encrypted rounds. The first comparison took 36.42 s and the final comparison took 38.93 s. Both returned at level 11. The original-score mux produced first-round level 12 scores. Final scalar identity returned at level 12 and the final score at level 13. No decryption happened until the final outputs were available.

The final decoded ID was 0.02468, nearest ID 0, with reference ID 2. First-round score error reached 0.24734 and first-round comparison indicator error reached 0.05128. That perturbation was greater than the model-scale gap. Final selected-score error was 0.04360. The complete run took 146.71 s and about 6.22 GiB peak RSS. This variant fails the close-margin composition gate.

## Native rank-count comparison

The four-slot rank run reused the same encrypted favorable factors for dominance and rank. The encrypted sum reached level 12. Comparing it with the public 2.5 cutoff took 39.40 s and returned level 11, scale degree 2. Although lane 1 remained the largest, lane 3 leaked an indicator of 0.776410. Maximum indicator error was 0.776410 and sum error was 0.758118. Both miss the acceptance target. In the same key session the raw and cubic dominance outputs both passed, with errors of 0.009250 and 0.002682 respectively. The test took 244.90 s with 6.23 GiB peak RSS. The rank variant used fewer output levels and delivered a poorer indicator.

## Integration and completion

**Stage 7 remains at Level 1.** The four-candidate secure dominance circuit is the selected small composition reference. The eight-candidate memory stop and the tournament's close-margin error prevent selecting a viable full-width strategy. The prior 32-slot native argmax failures are still the applicable full-width evidence. No Stage 7.2 native full-width profile was launched.

| Frozen fixture group | Preserved | Stage 7.2 full-width attempts | Verified full-width results |
| --- | ---: | ---: | ---: |
| Natural model logits | 31 | 0 | 0 |
| Synthetic policy | 10 | 0 | 0 |
| Stress | 6 | 0 | 0 |

The four- and eight-candidate probes used separate synthetic values. The public schedule structurally excludes BOS ID 30 and includes EOS ID 31. The actual encrypted BOS, EOS, and tie acceptance requirements at vocabulary width remain open. The existing independent two-value public-only trial is the verified boundary. The new composition work has no full-width public archive or verified reduction in public key bytes. Four-slot packing requested three rotations, with the underlying switching-key material retained.

No transformer migration or integrated logits-to-token experiment was run because full-width selection remains gated. Full-width encrypted embedding, EOS extraction and actual-output refresh are unverified. The four-slot raw and corrected outputs reached levels 14 and 16 at depth 17, respectively. Available ordinary depth is at most three or one levels before accounting for scale degree. These are small experimental outputs. [Integrated status](integrated_selection.md) and [bridge assessment](stage_08_readiness.md).

The next materially different research direction is an integer-domain comparison and identity-propagation design that avoids soft CKKS selected-score drift. It needs an independently verified fixed-point range, measurable close-margin behavior and public-only key material within the host budget. The Stage 7.2 changes are a partial cryptography research milestone.

## Regression and preservation

All 92 preserved artifact fingerprints matched after the runs. All 128 Windows tests passed in 146.10 s, including opt-in Stage 6 native generation and seven new composition and supervision tests. Pytest emitted two cache-write warnings. The suite used workspace-local temporary storage. Ruff and whitespace checks passed.

```powershell
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
$env:AEVYX_NATIVE_GENERATION = '1'
python -m pytest -q --basetemp runs/stage_07_2/preservation/regression-tmp
```

Stage 7.3 subsequently verified full-vocabulary selection with directly encrypted integers and a public-only evaluator. [Stage 7.3 report](stage_07_3_report.md).
