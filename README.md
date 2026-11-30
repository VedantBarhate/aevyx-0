# Aevyx-0

Aevyx is an independent research project studying whether an autoregressive language model trained from scratch can generate text over encrypted inputs while keeping conversation data and the secret decryption key on the client.

Stage 1 delivers a deterministic synthetic corpus, a fixed character tokenizer, and CPU-ready next-character data. Model training, text generation, and encrypted inference are planned for later stages.

## Windows setup

The development target is 64-bit Windows 11 and Python 3.11 on an AMD Ryzen 5 5000H-class CPU with 16 GB of RAM. The Radeon RX 6500M is optional. The workflow runs on CPU with no CUDA, ROCm, Docker, WSL, or cloud services.

From the repository root in PowerShell, with 64-bit Python 3.11 installed and registered with the Python launcher, run:

```powershell
py -3.11-64 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import sys, torch, numpy, yaml, pytest; print(sys.version); print(torch.__version__, numpy.__version__, yaml.__version__, pytest.__version__); assert torch.version.cuda is None and torch.version.hip is None"
```

The explicit interpreter path works without activating the virtual environment or changing PowerShell's execution policy. The verification environment and its package versions are recorded in the [Stage 1 report](docs/stage_01_report.md).

The pinned PyTorch wheel comes from the [official PyTorch CPU wheel index](https://pytorch.org/get-started/previous-versions/).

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
| `configs/aevyx0.yaml` | Stage 1 settings and planned model defaults |
| `aevyx/` | Configuration loader and fixed tokenizer |
| `scripts/` | Corpus generation, splitting, inspection, and tokenizer demo |
| `training/` | CPU PyTorch dataset and shifted windows |
| `data/raw/`, `data/processed/` | Reproducible generated data |
| `tests/` | Configuration, tokenizer, corpus, and DataLoader tests |
| `docs/` | Research design, dataset rules, experiment log, and report |

The corpus uses a small set of curated English templates. Held-out sentences can reuse the same words and templates as training examples, so the split measures performance on new combinations within this corpus. See the [dataset documentation](docs/dataset.md) and [planned architecture](docs/architecture.md).
