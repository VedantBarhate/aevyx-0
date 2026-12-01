# Stage 7.3 verification report

Stage 7.3 replaces approximate selected-score propagation with a standard-security Boolean tournament. The model, tokenizer and 47 fixture definitions remain frozen. See the [Stage 7.2 reference](stage_07_2_report.md), [integer circuit](integer_selection.md), [fixed-point analysis](fixed_point_analysis.md) and [hybrid architecture](hybrid_fhe_architecture.md).

Stage 7.2 verified a four-candidate approximate CKKS composition. Its eight-candidate experiment stopped at the guest memory reserve, and earlier selected-score propagation lost precision between rounds. Stage 7.3 moves score and ID propagation to exact Boolean gates.

## Measured scope

- Standard-security BinFHE selector with signed 8-bit screening gates and a signed 32-bit complete-vocabulary gate.
- Direct CKKS-to-LWE conversion across both signs and several scales.
- Separate native resource supervision and public-only verification where supported.
- An exact-integer plaintext transformer simulation across 31 frozen natural cases.

All native children run sequentially with the existing 512 MiB guest reserve, 384 MiB host reserve where measurable, 8 GiB process limit and 600-second per-child budget. The two existing WSL backend environments were retained. There were no WSL memory changes.

Run the native experiments using the existing OpenFHE 1.6.1 environment under WSL.

```bash
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.stage73 selector
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.stage73 conversion
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.stage73 fixture_conversion
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.stage73 decomposition
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.stage73 decomposition_arbitrary
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.public_integer_selection
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.integer_arithmetic_probe
```

Generate the plaintext format matrix and fallback analysis in the default Windows project environment with `python -m experiments.crypto.fixed_point_analysis`.

## Standalone and public-only selection

**Level 3 is verified for directly encrypted integer inputs.** The standalone native tournament passed at 2, 4, 8, 16 and 31 candidates. At full vocabulary it returned the frozen natural EOS token 31 and exact fixed-point score 2768480. The separate public-only evaluator passed the full-width BOS-highest/EOS fixture, returning token 31 and score 327680, with exact 32-lane one-hot output and encrypted EOS bit. The public inputs omitted BOS structurally. The fresh evaluator loaded allowlisted public material and never received a private key or the trusted expected result.

| Frozen group | Available | Completed full-width integer tests | Exact fixed-point results |
| --- | ---: | ---: | ---: |
| Natural | 31 | 1 | 1 |
| Synthetic policy | 10 | 0 | 0 |
| Stress | 6 | 1 | 1 |

The public BOS-highest/EOS fixture is in the manifest's stress group. Separate synthetic tie probes at smaller widths agreed with the lower-ID rule. All 47 fixtures were analyzed in plaintext. Two full-width native cases establish the capability and do not characterize the 47-fixture native success rate. Repeating at the measured standalone rate would take roughly 3.6 hours for 47 cases before setup and bookkeeping. [Native and public benchmarks](integer_selection_benchmarks.md).

## Direct conversion scope

Native CKKS-to-LWE conversion at scale 1024 returned 4/4 and 3/4 exact codes in the two four-value probes, with no overflow. At logQ 26 and scale 1024, all 31 natural CKKS fixture conversions gave the same trusted diagnostic winner as both the rounded 10-fractional-bit reference and Float64. The maximum native discrepancy was one code and the maximum measured real-equivalent error was 0.000617. This is conversion evidence only. The 31 diagnostic winners were computed after decryption for measurement.

The directly encrypted 16-fractional-bit selector format exceeded the tested switching domain: two model-scale probe values wrapped at scale 65536. The smaller scale-1024 range of approximately [-128, 128) fits the natural samples and falls short of the conservative model range. The format and empirical error results do not imply a globally compatible encrypted conversion.

## Native API and fixed-point fallback

The installed OpenFHE 1.6.1 bindings ran CKKS `EvalCKKStoFHEWSetup`, `EvalCKKStoFHEWKeyGen`, `EvalCKKStoFHEWPrecompute` and `EvalCKKStoFHEW`. Native discrete `KeyGen`, `BTKeyGen`, `Encrypt`, `EvalBinGate` and `EvalNOT` verified the compare and select circuit, including encrypted original-ID propagation. Native serialization and bootstrapping-key restore verified the separate evaluator. `EvalDecomp`, `GenerateLUTviaFunction` and `EvalFunc` form the experimental digit bridge. Binding availability alone establishes no compatible encrypted conversion.

The fixed-point matrix evaluates all 47 archived fixtures. At 32 bits and 16 fractional bits, it agreed with Float64 on 31/31 natural, 10/10 synthetic and 5/6 stress fixtures. The largest natural per-score representation error was 7.627 ? 10??. The stress disagreement follows a quantized tie. A plaintext integer implementation of the frozen transformer agreed on 31/31 natural winners at 16 fractional bits, with maximum observed logit error 0.002476 and peak measured accumulator magnitude of 39 bits.

Small native STD128 arithmetic independently verified signed addition and unsigned multiply with nearest-even fractional rescaling. Addition used 30 gates in 1.46 s and returned 4. The product used 433 gates in 15.00 s and returned 10. This measures arithmetic primitives and gives no whole-model encrypted latency or depth guarantee. No model migration was performed. [Fixed-point analysis](fixed_point_analysis.md).

## Encrypted digit bridge

The arbitrary-function configuration returned a small-modulus ciphertext and OpenFHE rejected it at `EvalDecomp`. OpenFHE sets the switch output modulus to the BinFHE base modulus in this configuration. The large-precision configuration uses a larger switch output modulus. Its first attempt stopped during key generation at the host memory reserve after 30.33 s. The retry ran encrypted decomposition at radix 16 on four values in 57.05 s. The decrypted digits reconstructed 3/4 switched residues and 2/4 ideal rounded codes. One half-step probe gave switched residue 15 and reconstructed residue 31, exposing a carry discrepancy.

The large-precision run reached digit-to-Boolean conversion, where OpenFHE rejected the bit lookup because the digit ciphertext modulus exceeded the bootstrapping ring dimension. Peak process RSS was about 4.97 GiB. No compatible Boolean word reached the tournament, so the full-width hybrid trial remained gated. The independent integer selector and direct CKKS-to-LWE measurements still stand. [BinFHE operation constraints](https://github.com/openfheorg/openfhe-development/blob/v1.6.1/src/binfhe/lib/binfhe-base-scheme.cpp).

## Integration, readiness and remaining work

The conservative score enclosure from the prior stage spans approximately ?14,287 to 14,570. At 16 fractional bits its signed encoding needs a power-of-two plaintext modulus of at least 2??. The direct standard-security probe used 2??. Even the 10-fractional-bit natural-sample setting covers only about ?128. A narrower certified model range or a conversion that preserves a larger signed range is required. Increasing the requested CKKS switch modulus on this profile does not supply the missing bits. [OpenFHE switching implementation](https://github.com/openfheorg/openfhe-development/blob/v1.6.1/src/pke/lib/scheme/ckksrns/ckksrns-schemeswitching.cpp).

The encrypted transformer has yet to supply scores to the selector. No encrypted embedding projection or CKKS refresh has been verified from its actual output. The selector returns discrete ciphertexts, so there is no measured remaining CKKS level or scaling state for that output. Stage 8 readiness remains open.

The integer-only fallback changes where quantization occurs. It would compute the frozen transformer directly on encrypted integers with explicit rescaling and signed widths, removing the CKKS residue conversion from the data path. The first meaningful gate is a frozen-model block in the discrete domain with end-to-end ciphertext evaluation, checked accumulator bounds and measured per-block cost. The plaintext simulation and native arithmetic probes provide references for that gate. [Stage 8 readiness](stage_08_readiness.md).

## Preservation and tests

All 114 recorded fingerprints matched, including the prior 92-file manifest. The Windows suite passed 133 tests, including opt-in native Stage 6 generation, in 152.35 s. The first attempt hit an access violation while importing the optional Windows Triton AMD backend. The retry disabled Triton for that process and used workspace-local temporary storage. Ruff and whitespace checks passed. No checkpoints, model weights, tokenizer or frozen fixtures changed.

The passing regression command on Windows was:

```powershell
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
$env:AEVYX_NATIVE_GENERATION = '1'
python -c "import sys, pytest; sys.modules['triton'] = None; sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--basetemp', 'runs/stage_07_3/preservation/regression-retry']))"
```

Native evidence is archived under `runs/stage_07_3`. `python -m benchmarks.integer_selection` builds a consolidated JSON record from the native outputs and resource telemetry.
