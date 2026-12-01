# Stage 7.1 verification report

Stage 7.1 retains the frozen Stage 6 and Stage 7 baselines. The preservation check matched the previous 48 identities, recorded 79 total fingerprints, and retained all 47 public selection fixtures. Integration remains gated by verified vocabulary selection.

The recovery work prioritizes public export, derives model bounds, screens comparison encodings and tests numeric failure recovery with the installed OpenFHE releases. The prior 32-slot decryption rejection and separate BOS/EOS memory stop remain in the experiment record. No independent security audit was performed.

- [Resource feasibility](resource_feasibility.md)
- [Public evaluator verification](public_evaluator_verification.md)
- [Numerical precision](selection_precision.md)
- [Selector strategy comparison](selection_recovery.md)

```powershell
python -m experiments.crypto.selection_bounds
python -m experiments.crypto.recovery_selection_analysis
python -m pytest -q -m 'not crypto'
wsl -d Ubuntu --cd /mnt/d/aevyx-0 -- runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.openfhe_recovery
wsl -d Ubuntu --cd /mnt/d/aevyx-0 -- .venv-openfhe/bin/python -m experiments.crypto.openfhe_recovery --precision
wsl -d Ubuntu --cd /mnt/d/aevyx-0 -- .venv-openfhe/bin/python -m experiments.crypto.openfhe_recovery --sharpen
wsl -d Ubuntu --cd /mnt/d/aevyx-0 -- .venv-openfhe/bin/python -m experiments.crypto.openfhe_recovery --sharpen-reserve
wsl -d Ubuntu --cd /mnt/d/aevyx-0 -- runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.openfhe_recovery --vocabulary
```

## Public comparison gate passed

OpenFHE 1.6.1 direct-to-file export recovered public setup and reconstruction under the original guest reserve. The fresh evaluator used only the public archive, and the trusted verifier confirmed both expected signs. End-to-end cost was 370.61 seconds. This is the recovered prerequisite for public selection. Level 3 requires a verified public-only 32-token selector. [Public evaluator measurements](public_evaluator_verification.md).

## Selector and precision recovery

The native precision run used one independent key session, 28 strict comparisons and four equality probes. Scale 512 gave 12/14 strict signs and scale 1024 gave 13/14, with the latter wrapping two natural differences in the idealized range screen. The tightened certified magnitude bound of 19740 does not fit either switching domain. The comparisons covered three absolute offsets. [Numerical results](selection_precision.md).

The depth-16 indicator correction failed decryption. The depth-18 gated test passed at eight candidates, with maximum one-hot error 0.000718 and sum error 0.000435. The eight-slot trial used a synthetic unique winner; fixture-group counts refer to the preserved public manifest only. [Selector results](selection_recovery.md).

Recovery was bounded to two export methods, one packed precision session, the baseline and extra-depth eight-slot indicator trials, and one conditional 32-slot configuration. Every heavyweight child had an 8 GiB process ceiling, a 512 MiB guest reserve and a 600 s timeout. The 32-slot candidate uses depth 19, 34-bit scaling, 48-bit first modulus and five HYBRID digits, with native ring selection and a 32768 preflight guard. The probe uses the frozen natural EOS logits, the public BOS mask and the cubic indicator correction. A matching winner and both one-hot tolerances are required.

## Completion and remaining gates

**Stage 7 remains at Level 1.** Stage 7.1 recovered public-only comparison and eight-slot indicator precision. Its one native 32-slot attempt on the frozen EOS fixture stopped before verification. Sampled process RSS reached 6,926,979,072 bytes (6.45 GiB) and available guest memory fell to 513,609,728 bytes, below the 512 MiB reserve. The trial returned no token or indicator. Its recorded phase combines context setup and selection, so the precise native sub-operation at stop is unavailable. The previous Stage 7 32-slot decryption rejection remains separate evidence.

| Preserved fixture group | Available | Native 32-slot attempts | Verified outputs |
| --- | ---: | ---: | ---: |
| Natural model logits | 31 | 1 | 0 |
| Synthetic policy | 10 | 0 | 0 |
| Stress | 6 | 0 | 0 |

The natural EOS request reached the supervised 32-slot trial. BOS exclusion, EOS selection, exact tie handling, selection accuracy and indicator accuracy at vocabulary width remain unverified. The eight-slot indicator results and the ideal quantization screen cannot supply those measurements. The public evaluator verified two signed comparisons only.

The priorities are an accepted secure 32-slot profile within resource limits, a larger comparison domain with measured margin accuracy, and a public-only 32-slot evaluation on both natural and policy fixtures. There is no selected full-width algorithm yet. OpenFHE transformer migration, direct encrypted transformer-to-selector handoff, the encrypted embedding and EOS bridges, and refresh on actual selector output stay gated. The successful eight-slot output left one nominal usable level and is insufficient to establish Stage 8 readiness.

Raw recovery artifacts are under `runs/stage_07_1`. The existing weights, tokenizer and prior experiment records remain the frozen reference.

## Final verification

The Windows suite passed all 121 tests, including the opt-in Stage 6 native generation test and three new recovery tests. Ruff and git diff whitespace checks passed. All 79 archived fingerprints matched after the runs. The first regression attempt encountered 18 fixture setup errors because Windows denied access to pytest's default temporary directory. It was retained in the evidence. The successful rerun used a workspace-local temporary directory and emitted a third-party import diagnostic without failing pytest.

```powershell
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
$env:AEVYX_NATIVE_GENERATION = '1'
python -m pytest -q --basetemp runs/stage_07_1/preservation/regression-tmp
```

See the [Stage 7.2 verification report](stage_07_2_report.md) for the bounded composition follow-up.
