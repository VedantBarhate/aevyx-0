# Aevyx-0

Aevyx is an independent research project studying whether an autoregressive language model trained from scratch can generate text over encrypted inputs while keeping conversation data and the secret decryption key on the client.

Stage 5 implements encrypted single-token prediction with the frozen 1,240-parameter Aevyx-0R decoder. The client embeds and encrypts the prompt, and a persistent public evaluator computes encrypted logits. Final decryption and token selection run on the client.

## Windows setup

The verified Stage 2 environment is 64-bit Windows 11 and Python 3.12.10 on an AMD Ryzen 5 5600H with 16 GB of RAM. The Radeon RX 6500M is optional. Use an existing working environment if it has the pinned dependencies. The workflow uses the CPU.

To create a fresh environment with your Python 3.12 interpreter, run these commands from the repository root in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import sys, torch, numpy, yaml, pytest; print(sys.version); print(torch.__version__, numpy.__version__, yaml.__version__, pytest.__version__); assert torch.version.cuda is None and torch.version.hip is None"
```

The explicit interpreter path works without activating the virtual environment or changing PowerShell's execution policy. The verification environment and its package versions are recorded in the [Stage 1 report](docs/stage_01_report.md).

The pinned PyTorch wheel comes from the [official PyTorch CPU wheel index](https://pytorch.org/get-started/previous-versions/).

## Stage 4 CKKS laboratory

The optional Windows x64 TenSEAL wheel can be installed in a workspace directory. In the following PowerShell session, the existing plaintext dependencies remain available.

```powershell
python -m pip install --only-binary=:all: --target .crypto-deps -r requirements-crypto.txt
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
python -m pip check
python -m experiments.crypto.environment_check
python -m scripts.crypto_demo
python -m pytest -v
python -m experiments.crypto.compare_profiles
python -m experiments.crypto.summarize
python -m scripts.inspect_crypto
```

The smoke command explicitly requires TenSEAL. Without it, the ordinary plaintext suite can still run. Use `python -m pytest -v -m 'not crypto'` to select the plaintext and backend-independent tests. The environment check records any ambient pip dependency conflicts.

Run an individual experiment by supplying `--section` and optionally `--profile basic`. Supported sections include `keys`, `arithmetic`, `linear_algebra`, `polynomial`, `packing`, `model_fixtures`, `depth`, and `isolation`. Run operation benchmarks with `python -m benchmarks.crypto_operations`. Profile workers run sequentially with bounded time and optional resident-memory monitoring. The evaluator uses public/evaluation keys and local framed IPC. See the [threat model](docs/threat_model.md) and [Stage 4 results](docs/stage_04_report.md).

Higher precision with row-wise packing is the preferred starting point for Stage 5. It met the isolated numerical targets and supported seven measured levels. The estimated eight-level integrated schedule remains unverified.

## Stage 5 single prediction

Use the Windows TenSEAL environment above. Prepare the split inference archives and deterministic evaluation manifests before running the demo.

```powershell
python -m experiments.crypto.stage5 prepare
python -m experiments.crypto.stage5 smoke --profile extended_precision
python -m scripts.encrypted_predict --prompt "the sky is" --profile extended_precision
python -m experiments.crypto.stage5 full --profile extended_precision
python -m benchmarks.encrypted_inference
python -m scripts.inspect_encrypted_model
```

The selected Stage 5 profile is `extended_precision`. Stage 5's fixed-width row carriers use eight rescaling levels. The Stage 4 `higher_precision` profile reached the fused head and exhausted its seven-level chain. The larger 108-context study can resume from finished fixtures with `python -m experiments.crypto.stage5 main --profile extended_precision`. Each bounded worker invocation uses new keys.

The evaluator receives encrypted rows and public decoder weights. The visible number of rows reveals the context length. The demo stops after one prediction. See the [Stage 5 verification report](docs/stage_05_report.md) and the [encrypted architecture](docs/encrypted_architecture.md).

## Stage 6 encrypted generation

A trusted client now maintains the token history and streams generated characters. It rebuilds the latest context with positions starting at zero, encrypts it afresh, and sends the encrypted rows to one persistent evaluator. The evaluator loads the public decoder and evaluation keys once. The client decrypts the returned logits and selects the next token locally.

From the repository root, install the optional crypto requirements with `python -m pip install -r requirements-crypto.txt`. If TenSEAL is already installed in the repository-local `.crypto-deps` directory, set `$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path` in PowerShell. The Stage 5 split archives under `runs/stage_05/weights` are required.

```powershell
python -m scripts.encrypted_generate --prompt "the sky is" --max-new-tokens 5 --strategy greedy --verify-reference
python -m scripts.encrypted_generate --max-new-tokens 3 --verify-reference --verbose
python -m scripts.encrypted_generate --prompt "the cat" --max-new-tokens 3 --strategy sample --temperature 0.8 --top-k 5 --seed 42
```

Greedy decoding is the default. Sampling also supports `--top-p`. `--verify-reference` runs an independent Float64 reference locally. The verified encrypted empty-prompt smoke run streamed `the` in three predictions. The evaluator can observe context lengths, traffic sizes and timing. The demonstration assumes a trusted client and an honest-but-curious local evaluator.

Across the frozen public suite, the baseline averaged 1.19 visible characters per minute after a 40.5 s setup. Full-context steps had a median latency of 62.1 s.

See the [Stage 6 verification report](docs/stage_06_report.md), [generation architecture](docs/encrypted_generation.md), and [measured latency and throughput](docs/encrypted_generation_benchmarks.md).

## Stage 7 OpenFHE laboratory

Stage 7 adds a separate experimental backend on Ubuntu 24.04 in WSL2. The pinned OpenFHE release has verified secure CKKS arithmetic and an encrypted signed comparison. The Stage 6 TenSEAL generation path still runs on Windows. The trusted laboratory decrypts final outputs for verification.

```bash
cd /mnt/d/aevyx-0
python3 -m venv .venv-openfhe
.venv-openfhe/bin/python -m pip install -r requirements-openfhe.txt
.venv-openfhe/bin/python -m scripts.inspect_openfhe
.venv-openfhe/bin/python -m scripts.encrypted_select comparison --slots 2
```

The first secure comparison peaked at 6.89 GiB RSS. Stage 7 reached Level 1. The 32-slot selector failed trusted-client verification, and a follow-up probe stopped at the guest memory guard. The monitored commands enforce guest memory and runtime limits. See the [Stage 7 report](docs/stage_07_report.md) for completion status, supported tests, and the security boundary.

## Stage 7.1 recovery

Stage 7.1 recovered a two-value public-only encrypted comparison using direct key-file I/O. The study also measured signed switching precision and tested indicator correction on the existing secure profile. The completion level remains Level 1 until a full 32-slot encrypted token selector verifies successfully. [Stage 7.1 verification report](docs/stage_07_1_report.md).

## Stage 7.2 encrypted selection composition

Stage 7.2 verified a four-candidate encrypted pairwise selector built from one encrypted score vector. The eight-candidate composition stopped at the WSL memory reserve. The full vocabulary and integrated selector remained open at the end of Stage 7.2, which reached Level 1. [Stage 7.2 report](docs/stage_07_2_report.md).

## Generate and verify the dataset

Run these commands from the repository root after setup:

```powershell
.\.venv\Scripts\python.exe -m scripts.generate_corpus
.\.venv\Scripts\python.exe -m scripts.prepare_dataset
.\.venv\Scripts\python.exe -m scripts.inspect_dataset
.\.venv\Scripts\python.exe -m scripts.test_tokenizer_demo
.\.venv\Scripts\python.exe -m pytest -v
```

The first two commands regenerate the ignored raw corpus, split files, metadata, and tokenizer vocabulary. Inspection prints sample encodings and shifted windows, validates the split union and overlap, and checks the recorded file hashes.

## Repository layout

| Path | Contents |
| --- | --- |
| `configs/aevyx0.yaml` | Corpus, model, training, and reproducibility settings |
| `aevyx/` | Configuration, tokenizer, decoder, checkpoints, and greedy inference |
| `scripts/` | Corpus tools, tokenizer demonstration, model inspection, and generation |
| `training/` | PyTorch dataset, CPU training, evaluation, and metrics |
| `data/raw/`, `data/processed/` | Reproducible generated data |
| `tests/` | Configuration, tokenizer, corpus, and DataLoader tests |
| `docs/` | Research design, dataset rules, experiment log, and report |

## Inspect, train, and evaluate

Aevyx-0 uses a 16-token context, width-8 learned embeddings, one polynomial causal attention head, and a width-16 feed-forward layer with a quadratic activation. The two residual paths and output head produce raw next-character logits. See the [architecture](docs/architecture.md).

Run these commands from the repository root with the verified environment. If using the virtual environment without activation, substitute `.\.venv\Scripts\python.exe` for `python`.

```powershell
python -m scripts.inspect_model
python -m pytest -v
python -m training.train --smoke
python -m training.train
python -m training.evaluate --checkpoint checkpoints/aevyx0_best.pt --split test --output runs/full/test.json
python -m scripts.generate_text --prompt "the sky is" --max-new-tokens 24
```

Full training writes `runs/full/history.json` and stores the validation-selected and last completed models in `checkpoints/aevyx0_best.pt` and `checkpoints/aevyx0_last.pt`. Use `python -m training.train --resume` to continue from the last completed epoch. Use `--epochs` to set the total epoch limit. Use `--config`, `--run-dir`, and `--checkpoint-dir` for a separately configured run. Smoke training uses deterministic prefixes of the training and validation window sets and writes to `runs/smoke/` and `checkpoints/smoke/`. Train and select using validation data before evaluating the held-out test split.

Evaluation and generation require modern PyTorch ZIP checkpoints, load weights onto CPU, and validate the architecture and tokenizer mapping. Use only trusted checkpoints. Numerical diagnostics are enabled for the first batch of each measured pass and can be disabled during training with `--no-diagnostics`.

Held-out sentences reuse words and grammatical templates from training. Greedy generation may repeat patterns, stop abruptly, or produce malformed text. See the [dataset documentation](docs/dataset.md) and the [Stage 2 verification report](docs/stage_02_report.md).

## Stage 3 research workflow

Aevyx-Ref uses softmax attention, GELU, and two pre-normalization layers. The character n-gram comparison uses training-only counts and validation-selected smoothing. Aevyx-0R keeps the Aevyx-0 inference architecture and adds a training-only range penalty. The frozen protocol is in [stage_03.yaml](configs/stage_03.yaml).

```powershell
python -m scripts.generate_text --prompt "the sky is" --strategy greedy
python -m scripts.generate_text --prompt "the sky is" --temperature 0.7 --top-k 5 --seed 42
python -m scripts.generate_text --prompt "the sky is" --temperature 0.8 --top-p 0.9 --seed 42
python -m scripts.inspect_model --config configs/aevyx_ref.yaml
python -m experiments.preserve
python -m experiments.original
python -m experiments.compare_models all
python -m benchmarks.plaintext_inference
python -m scripts.inspect_experiments
python -m experiments.plot_results
```

Sampling options select the sampling strategy when `--strategy` is omitted. Temperature is positive. Combined filtering applies top-k before top-p. Use `--context-limit` to study sliding suffixes within the trained context. To load Aevyx-Ref in the generation CLI, supply its config and checkpoint with `--config configs/aevyx_ref.yaml --checkpoint checkpoints/stage_03/conventional/aevyx0_best.pt`.

Experiments use separate output directories under `runs/stage_03` and `checkpoints/stage_03`. The Stage 2 copies are under `checkpoints/stage_02`. Re-running an individual training phase resumes from its last completed epoch. The [Stage 3 report](docs/stage_03_report.md) records measured results and the selected checkpoint.

The optional plotting command uses Matplotlib and writes PNGs under `runs/stage_03/figures`.

Aevyx-0R was selected for Stage 4 feasibility work. With the same inference architecture and a ten-epoch budget, it reduced sampled absolute-logit p99.9 from 98.58 to 68.82. Validation loss changed from 1.605436 to 1.605475. Its weights are at `checkpoints/stage_03/regularization/selected/aevyx0_best.pt`.

To reproduce the isolated CPU measurements, run each command in its own Python process.

```powershell
python -m benchmarks.plaintext_inference --output benchmarks/original.json
python -m benchmarks.plaintext_inference --checkpoint checkpoints/stage_03/conventional/aevyx0_best.pt --output benchmarks/conventional.json
python -m benchmarks.plaintext_inference --checkpoint checkpoints/stage_03/regularization/selected/aevyx0_best.pt --output benchmarks/range.json
python -m benchmarks.plaintext_inference --ngram --output benchmarks/ngram.json
```

## Stage 7.3 integer-domain selection

Stage 7.3 reached Level 3 for directly encrypted fixed-point scores. A fresh evaluator used public evaluation material to select among all 31 eligible tokens and return encrypted token, score, one-hot and EOS outputs. The public-only run peaked at 0.94 GiB evaluator RSS. The milestone verified 133 regression tests and 114 preserved artifact fingerprints. CKKS-to-LWE conversion was verified on frozen score vectors. Transformer-to-selector integration and Stage 8 readiness remain open. [Stage 7.3 report](docs/stage_07_3_report.md).

## Stage 7.4 fixed-point transformer research

Aevyx-0I reproduces the frozen Aevyx-0R equations in integer arithmetic. A fresh public-only OpenFHE evaluator verified one frozen query projection lane. The full Boolean forward graph connects to the existing selector in plaintext circuit tests, with a native computation cost above the experiment budget. Stage 7 remains at Level 3 for directly encrypted integer scores. [Stage 7.4 report](docs/stage_07_4_report.md).

## Stage 7.5 TFHE-rs radix research

A fresh public-only TFHE-rs evaluator verified all eight frozen query outputs exactly. A projection from the measured affine cost exceeds the full native inference budget at existing widths. Stage 7 remains Level 3 for directly encrypted integer scores. [Stage 7.5 report](docs/stage_07_5_report.md).

## Stage 7.6 capped TFHE-rs integration

The complete Rust transformer, selector and embedding bridge matched the Q16 reference in public-trivial tests at contexts 1 and 16. A private public-only run under the 600-second cap completed encrypted query and key projections before stopping during value projection. Stage 7 remains Level 3 for directly encrypted integer scores. [Stage 7.6 report](docs/stage_07_6_report.md).

## Stage 8 autonomous generation

The fixed-budget TFHE-rs loop passed up to three public-trivial steps and a separate-process two-step archive verification. Stage 8 is implementation-complete at Level 3, with private multi-token verification deferred to Stage 10. The experimental client/server handoff is ready for Stage 9. [Stage 9 handoff](docs/stage_09_deployment_handoff.md). [Stage 8 report](docs/stage_08_report.md).

## Stage 9 local research application

The authenticated loopback API and trusted CLI expose two modes for the frozen 1,240-parameter research model. Private Mode uses native TenSEAL CKKS with client-assisted token selection. Experimental Autonomous Mode uses the existing TFHE-rs pipeline and offers preparation plus an opt-in public-trivial diagnostic. Private autonomous multi-token and full-context TFHE verification remain deferred to Stage 10.

- [Local deployment and API](docs/local_deployment.md)
- [Stage 9 verification report](docs/stage_09_report.md)
