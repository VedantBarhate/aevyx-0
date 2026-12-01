# Stage 7 verification report

Stage 7 adds an independent OpenFHE laboratory. It uses the frozen Aevyx-0R checkpoint and leaves the Stage 6 Windows/TenSEAL implementation intact. The original Float64 decoder produced the public logit fixture manifest. Native key generation and ciphertext evaluation run in the separate Ubuntu environment.

## Completion classification

**Level 1 achieved.** Secure native comparison, signed switching, small packed maximum and indicator output, and a standalone CKKS refresh were verified. The secure 32-slot argmax failed output verification. The follow-up BOS-highest/EOS probe stopped at the guest memory guard after reaching native evaluation. Level 2 and the later integration gates remain open. The synthetic and natural fixture groups have zero completed encrypted token selections.

## Preservation and evidence

The Windows regression reported 113 passing tests, including Stage 6 native generation. Its log also contains a Windows access-violation diagnostic during the Triton AMD backend import, while pytest reported an overall pass. Five new plaintext policy tests passed separately. All 48 SHA-256 fingerprints matched. The original Stage 6 fingerprints and additional Stage 6 JSON artifacts are recorded in `runs/stage_07/preservation.json`. The fixture manifest retained 31 distinct natural vectors, 10 synthetic vectors and six stress vectors.

The laboratory verified Python import, secure CKKS arithmetic, and secure combined scheme-switching comparison. The installed API inventory, native results, and resource stops are saved under `runs/stage_07`. See the [parameters](openfhe_parameters.md), [scheme switching notes](scheme_switching.md), and [benchmarks](encrypted_selection_benchmarks.md).

## Implementation files

| Area | Files |
| --- | --- |
| Native setup and lab | `aevyx/crypto/openfhe_backend/context.py`, `experiments/crypto/stage7.py` |
| Public comparison and resource gates | `experiments/crypto/openfhe_public_compare.py`, `experiments/crypto/openfhe_gate.py` |
| Fixtures and environment | `experiments/crypto/model_logit_fixtures.py`, `experiments/crypto/openfhe_environment.py`, `requirements-openfhe.txt` |
| Entrypoints and benchmark | `scripts/encrypted_select.py`, `scripts/inspect_openfhe.py`, `benchmarks/encrypted_selection.py` |
| Tests and documents | `tests/test_selection_policy.py`, README, threat model, experiment log, and the four Stage 7 technical notes |

## Running the experiments

On Windows the existing WSL2 installation provides Ubuntu. These commands use its already-installed Python and keep the environment local to the checkout.

```bash
cd /mnt/d/aevyx-0
python3 -m venv .venv-openfhe
.venv-openfhe/bin/python -m pip install -r requirements-openfhe.txt
.venv-openfhe/bin/python -m scripts.inspect_openfhe
.venv-openfhe/bin/python -m scripts.encrypted_select ckks
.venv-openfhe/bin/python -m scripts.encrypted_select comparison
.venv-openfhe/bin/python -m scripts.encrypted_select switch
.venv-openfhe/bin/python -m scripts.encrypted_select comparison --slots 8 --compact
.venv-openfhe/bin/python -m scripts.encrypted_select argmax --slots 2 --compact
.venv-openfhe/bin/python -m scripts.encrypted_select bootstrap --slots 8
.venv-openfhe/bin/python -m benchmarks.encrypted_selection
```

Run `python -m experiments.crypto.model_logit_fixtures` using the existing Windows project Python to regenerate the trusted experimental fixtures. The lightweight policy tests run with `python -m pytest -q tests/test_selection_policy.py`.

## Gates and Stage 8 readiness

The 16-slot probe with 35-bit scaling reached the guest's stop threshold during key generation. A 32-slot probe with 32-bit scaling, 48-bit first modulus and four HYBRID digits selected ring dimension 32768 and ran the argmax kernel. It took 288.05 s. OpenFHE then rejected trusted-client decryption with an approximation-error diagnostic. The result was excluded from correctness counts. Peak RSS was 6.42 GiB and the minimum sampled guest availability was about 520 MiB. Runtime and resource results are retained even when the candidate fails verification.

The last smaller probe meeting both one-hot targets was the four-slot standard argmax. The eight-slot standard and alternative runs returned the expected winner with excessive maximum slot error. No tested natural-logit agreement rate follows from the plaintext fixture export.

A Stage 8 bridge needs a verified 32-slot CKKS indicator, a depth and scale check after native selection, a public linear map from the token indicator to the frozen embedding table, and an encrypted EOS-slot read. The small numerical refresh experiment restored CKKS capacity in a separate compatible context. The bridge still needs refresh testing on actual selector outputs, plus window insertion, position handling, and a subsequent encrypted forward pass. No CKKS chain interoperability with TenSEAL was established.

The OpenFHE transformer, encrypted model-logit handoff, and encrypted embedding projection remain unimplemented. The Stage 6 client-assisted Windows path remains available with the frozen model.
 
## Public evaluator feasibility
 
OpenFHE 1.5.1 provides the native comparison and argmax operations, but the installed Python binding lacks the restoration hooks used by the C++ public serialization example. OpenFHE 1.6.1 exposed those CKKS switching setters plus BinFHE context and evaluation-key serialization methods. A separate prototype explicitly exports only public material, holds the CKKS verification secret in a pipe between trusted processes, and starts the evaluator after the setup process exits. The FHEW secret stays in trusted setup. The evaluator's allowlist admits only the expected public context, evaluation keys, and ciphertext files.
 
The first 1.6.1 attempt stopped in export at 6,477,565,952 bytes sampled RSS under the initial 6 GiB process cap. The follow-up used WSL-native temporary storage for public evaluation material, retained the 512 MiB available-memory reserve, and used the Stage 7 experimental 8 GiB cap. The public comparison prototype is limited to a two-slot signed probe.
 
```bash
python3 -m venv runs/stage_07/environment/openfhe-1.6
runs/stage_07/environment/openfhe-1.6/bin/python -m pip install openfhe==1.6.1.0.24.4
runs/stage_07/environment/openfhe-1.6/bin/python -m scripts.inspect_openfhe --candidate
runs/stage_07/environment/openfhe-1.6/bin/python -m experiments.crypto.openfhe_public_compare
```

The WSL-native retry stopped during public export after 161.49 s at 6,891,765,760 bytes sampled RSS (6.42 GiB) when the guest memory reserve was crossed. Neither attempt reached evaluator reconstruction. The public-only boundary was implemented as a prototype and remains unverified at runtime. Both resource stops are recorded under `runs/stage_07/public_roundtrip`.

See the [Stage 7.1 recovery report](stage_07_1_report.md) for the follow-up experiments.

See the [Stage 7.2 verification report](stage_07_2_report.md) for the bounded composition follow-up.
