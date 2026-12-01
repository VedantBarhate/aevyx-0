# Stage 7.4 verification report

Aevyx-0I evaluates the frozen Aevyx-0R equations in fixed-point arithmetic. Stage 7.4 focuses on the feasibility of running the word-compatible Boolean model and selector without a CKKS-to-Boolean bridge. The verified completion level remains **Level 3 for directly encrypted integer scores**.

## Environment and preservation

Native probes use the existing WSL2 Ubuntu 24.04 environment, Python 3.12, OpenFHE Python 1.6.1.0.24.4 and STD128 BinFHE. The supplied host profile is Windows 11 on a Ryzen 5 5600H with 16 GB nominal RAM. Evaluation used the CPU. The inherited supervisor limits native children to 600 seconds, 8 GiB process-tree RSS, a 512 MiB guest reserve and a 384 MiB host reserve where measured. No environment or OS settings were changed.

The 114 prior fingerprints were checked against the archived manifest, including Aevyx-0R checkpoint SHA-256 `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`. The Q16 integer model archive SHA-256 is `e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94`. Both Float64 source bundle identities are recorded in the export.

## Numerical results

All 31 natural fixtures matched the independent Stage 7.3 integer implementation exactly at each tested precision. Recomputed Float64 winners matched the archived fixtures, and each recomputed Float64 logit agreed within 1e-10. Greedy agreement with the original Float64 predictions and worst logit error follow.

| Fractional bits | Float64 winner agreement | Maximum absolute logit error |
| ---: | ---: | ---: |
| 8 | 29/31 | 0.491161 |
| 12 | 31/31 | 0.0380091 |
| 16 | 31/31 | 0.00247603 |
| 20 | 31/31 | 0.000117523 |

Sixteen fractional bits maintained the natural winner agreement while cutting measured error versus 12 fractional bits and requiring fewer bits than 20. The context-16 conservative table uses up to 63 bits before head rounding and 47 signed bits after bias. [Arithmetic bounds](integer_arithmetic_bounds.md).

## Reproduction

Run `python -m experiments.crypto.integer_width_analysis` to export and verify the local frozen files. Run `python -m experiments.crypto.integer_model_equivalence` and `python -m benchmarks.integer_transformer` for non-native verification. Under the existing WSL OpenFHE environment, run `python -m experiments.crypto.stage74`, `python -m experiments.crypto.stage74 --arithmetic-only` and `python -m experiments.crypto.integer_affine_feasibility` using that environment's Python. The trusted prompt status command is `python -m scripts.encrypted_integer_predict --prompt "the cat" --verify-reference`.

The first native launch failed to create telemetry because its output directory did not exist. The runner now creates the directory before launching. The initial error is preserved in the evidence directory. The first public-only query trial stopped at the host reserve after 181.63 seconds while Windows regression was also running. The isolated retry after regression exited verified the exact encrypted query result. The worker received an allowlisted public context, evaluation key and encrypted embedding inputs. The trusted client retained the secret and checked the final result after the worker exited.

## Feasibility decision

A real frozen query lane reproduced the exact integer result in 280.63 seconds over 7,127 native binary gates. The complete context-16 forward schedule requires about 3.83 million binary gates. Its serial estimate is 42 hours, excluding input packaging, key restore and other fixed costs. The one-token case is already about 11 hours. The benchmark separates measured component results from projected full-model cost. [Benchmark tables](integer_transformer_benchmarks.md).

The forward graph and direct tournament wiring were verified with plaintext Boolean words on all 31 frozen natural fixtures, including 12 at context 16. Every output logit matched the independent integer reference, and all selected tokens matched Float64. A separate frozen-prefix check covered every supported context length from 1 through 16 with exact integer logits and selection. For the demonstration prompt "the cat", both trusted references returned token 4. No client-decrypted integrated token or native complete inference metrics are available. [Integration evidence](integrated_selection_verification.md).

The remaining blocker is executing wide arithmetic by bootstrapping nearly every Boolean gate. Keep the verified BinFHE selector as the baseline and end full-model trials on the bit-serial transformer at this gate. The next architecture should evaluate affine dot products and attention products with a packed exact integer or multi-bit radix representation, with a public, experimentally verified nearest-even rescale for signed accumulators. Its first gate should reproduce a complete eight-coordinate query projection and a full signed dot product under public evaluation. It must produce a selector-compatible score representation without intermediate decryption. This replaces the millions of per-bit arithmetic bootstraps. A direct backend compatibility run remains necessary for the handoff. Meeting the existing 600-second budget at context 16 would require about a 250-fold end-to-end improvement over the serial projection. The current 47-bit selector is about 390 seconds on the same projected gate rate, leaving about 210 seconds for the forward path within that budget.

The appropriate Git milestone remains v0.7.0-beta.1 at Level 3. Stage 7.4 is a research checkpoint. Stage 8 readiness remains open.

## Alternative integer backend decision

OpenFHE 1.6.1 BFV demonstrates packed modular additions, multiplications and rotations. The example does not supply a signed nearest-even rescale across encrypted residues or a transition into the verified BinFHE selector. Modular division alone cannot apply the rounding rule because the discarded bits determine the result. [OpenFHE 1.6.1 BFV example](https://github.com/openfheorg/openfhe-development/blob/v1.6.1/src/pke/examples/simple-integers.cpp).

The more direct follow-on candidate is a single radix-integer context. TFHE-rs documents scalar and private multiplication, shifts and comparisons for radix integers. Version 1.4.3 exposes encrypted Boolean conditional selection for signed encrypted integers. An evaluation should use encrypted arithmetic shift, a half-and-sticky test, and a conditional increment to implement the reference rounding. It should benchmark an actual frozen affine and attention dot before porting the graph. If the backend passes the arithmetic gate, implement an equivalent tournament under the same radix context. Verify lower-ID ties, structural BOS exclusion, and encrypted EOS in that implementation. The existing OpenFHE selector remains the Stage 7.3 reference. No radix backend was installed or timed. [Radix operations](https://docs.zama.org/tfhe-rs/references/fine-grained-apis/integer/operations) and [TFHE-rs 1.4.3 conditional selection](https://docs.rs/tfhe/1.4.3/tfhe/struct.FheBool.html).

## Regression

All 160 tests passed on Windows in 157.68 seconds. This includes the opt-in Stage 6 native generation checks and 27 integer transformer tests. The test process disabled the optional Triton import to avoid the Windows backend failure recorded in Stage 7.3. Ruff and Git whitespace checks passed. The public query and arithmetic measurements are separate WSL experiments, so their results are reported separately from the automated suite.

The passing Windows command was:

```powershell
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
$env:AEVYX_NATIVE_GENERATION = '1'
python -c "import sys, pytest; sys.modules['triton']=None; sys.exit(pytest.main(['-q','-p','no:cacheprovider','--basetemp','runs/stage_07_4/regression-final-tmp']))"
```
