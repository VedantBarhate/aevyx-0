# Reproducing Aevyx-0

The Stage 10 evidence baseline is `67b9276` at local tag `v0.9.0-beta.1`. The frozen Aevyx-0R checkpoint SHA-256 is `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7` and the Q16 JSON SHA-256 is `e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94`. The six dataset identities and split counts are in the [Stage 1 report](stage_01_report.md). Compare identities before using a locally held copy. Full run archives and checkpoints are ignored by Git. Selected compact historical records are tracked. A clean checkout includes code and compact evidence and requires the matching frozen checkpoint for inference.

The historical CPU host was Windows 11, Ryzen 5 5600H, 12 logical CPUs and approximately 16 GB RAM. The Ubuntu 24.04 WSL2 guest had about 7.4 GiB available as nominal guest capacity at the Stage 7.5 inspection. Windows used Python 3.12.10 and PyTorch 2.5.1+cpu. TenSEAL is pinned to 0.3.16. Historical OpenFHE Ubuntu wheel environments used 1.5.1.0.24.4 and 1.6.1.0.24.4. Native radix used Rust 1.90.0 and TFHE-rs 1.4.3 on Linux x86-64. [Environment details](openfhe_parameters.md) and [Rust provenance](stage_07_5_report.md).

## Install and inspect

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-app.txt
python -m pip install --only-binary=:all: --target .crypto-deps -r requirements-crypto.txt
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
python -m scripts.inspect_model
```

For corpus regeneration in an empty workspace run `python -m scripts.generate_corpus` and `python -m scripts.prepare_dataset`, then compare all six recorded hashes. With the matching frozen checkpoint and prepared validation data, run `python -m experiments.crypto.stage5 prepare` in a fresh working copy to export CKKS weights, then verify the evaluator digest in `configs/stage_09.json`. For the Q16 preparation workflow see the [Stage 7.4 report](stage_07_4_report.md). Historical full reproducibility also requires the archived Q16 bundle, Stage 7 fixtures and local Stage 7.6 evidence. Their digests are checked by the Stage 8 preflight. Keep those files separate from publishable source. [Frozen archive design](integer_transformer.md).

| Local artifact | Expected location or verification |
| --- | --- |
| Frozen trusted checkpoint | `checkpoints/stage_03/regularization/selected/aevyx0_best.pt`. Compare the SHA-256 above before export. |
| CKKS bundles | `runs/stage_05/weights`. Only `evaluator.npz` belongs to the evaluator. The manifest checks the reference and client bundles. |
| Q16 weights and numerical bounds | `runs/stage_07_4/model.json` and `bounds.json`. Compare the Q16 digest above. |
| Frozen selection fixtures | `runs/stage_07/manifests/logits.json`. The baseline tracks 47 fixture IDs. |
| Full preservation and native evidence | Local Stage 7.3–7.6 preservation manifests, `runs/stage_07_6/one_hour_verification.json` and ciphertexts under `prediction-short-one-hour`. |

On a workspace with these historical archives, run `python -c "from experiments.crypto.stage08 import preflight; preflight()"` to check the 128 preserved fingerprints and 32 native logit digests. The function refreshes ignored preservation summaries.

## Verify and launch locally

Run the default tests first. The Windows command suppresses an optional Triton import that previously crashed on the CPU host.

```powershell
New-Item -ItemType Directory -Force runs/stage_10 | Out-Null
Remove-Item Env:AEVYX_NATIVE_GENERATION -ErrorAction SilentlyContinue
python -c "import sys, pytest; sys.modules['triton']=None; sys.exit(pytest.main(['-ra','-p','no:cacheprovider','--basetemp','runs/stage_10/pytest-default']))"
python -m scripts.aevyx_server --create-token
python -m scripts.aevyx_server
```

In the trusted terminal, use the same environment.

```powershell
python -m scripts.aevyx_client capabilities
python -m scripts.aevyx_client generate --mode autonomous_tfhe --prompt= --max-new-tokens 2 --prepare-only --verify-reference
```

The preparation result is a trusted reference. Opt in to bounded native CKKS tests by setting `AEVYX_NATIVE_GENERATION=1` and using a new pytest scratch path. For native HTTP reproduction use `python -m experiments.crypto.stage09_smoke private_ckks`. For TFHE-rs, the existing Linux build can be reproduced with `cargo +1.90.0 build --release --locked --manifest-path native/tfhe_backend/Cargo.toml --bins` in WSL. The initial cached-toolchain build historically took about 22 minutes. To stage the smoke, place the release `autonomous` and `trivial_guard` executables in the ignored `runs/stage_08` directory, use the existing Ubuntu project Python environment, and follow the [local deployment guide](local_deployment.md). Run `python -m experiments.crypto.stage09_smoke autonomous_tfhe` for the bounded public-trivial HTTP test.

## Approval-gated native experiments

The commands below require fresh authorization and the historical prepared artifacts. Run only in WSL with the pinned release binaries and under the existing resource supervisor. Limits are planning caps. Use a new evidence location or label to preserve the historical run.

```bash
# Private BOS-only, two tokens. Up to 3 h. Estimated 1 h 55 min.
runs/stage_07/environment/openfhe-1.6/bin/python -m scripts.encrypted_autonomous_generate --run --approved --max-new-tokens 2 --timeout-seconds 10800
# Private context 16. Historical forward projection is 3.61 h, plus integration overhead.
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.stage76 --case full --approved-extended --timeout 28800 --threads 8 --run-label followup
```

Retain the existing guard reserves and keep trusted setup and final verification local. The private replay acceptance criteria are in the [deferred register](DEFERRED_VALIDATION.md).

The Stage 8 command refuses to overwrite its fixed `private-two-step` directory. If an earlier run occupies that location, reproduce in a distinct prepared workspace. Keep the original evidence.
