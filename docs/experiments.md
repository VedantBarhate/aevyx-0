# Experiment log

## AE0-S1-001

| Field | Record |
| --- | --- |
| Objective | Verify deterministic corpus generation, sentence isolation, tokenizer round trips, and shifted CPU batches |
| Configuration | `configs/aevyx0.yaml`, seed 42, 5,000 sentences, 80/10/10 split, 32 IDs, context 16, stride 1 |
| Hardware | AMD Ryzen 5 5600H, 12 logical CPUs, 16 GB class memory (16,473,489,408 bytes visible), CPU execution |
| Software | 64-bit Windows 11 build 26300, Python 3.12.10, PyTorch 2.5.1+cpu, NumPy 1.26.4, PyYAML 6.0.1, pytest 8.3.5 |
| Results | 28 tests passed in 9.89 seconds, zero duplicates or split overlap, all recorded data checksums verified |
| Observations | Each of the eight categories appears in all splits. The fixed tokenizer supports 30 text symbols, of which 29 occur in the corpus. |
| Limitations | Coverage tests use shared templates and vocabulary. Python 3.11 setup is documented. Verification used the available Python 3.12 interpreter. |
| Reproducibility | Tests generated two independent copies with the same seed and compared raw, split, metadata, and tokenizer bytes by SHA-256. The [Stage 1 report](stage_01_report.md) records reference hashes and exact counts. |

Run from the repository root with the selected Python environment:

```powershell
python -m scripts.generate_corpus
python -m scripts.prepare_dataset
python -m scripts.inspect_dataset
python -m scripts.test_tokenizer_demo
python -m pytest -v
```
