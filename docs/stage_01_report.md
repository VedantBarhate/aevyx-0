# Stage 1 verification report

Stage 1 implements configuration, corpus generation and cleaning, category-stratified splitting, fixed character tokenization, shifted PyTorch windows, inspection, and automated tests. The generated data and tokenizer are available locally and can be regenerated with the [README commands](../README.md).

## Measured results

Seed 42 sampled 5,000 unique sentences from 7,125 candidates. The corpus contains 176,052 text characters, excluding line endings. Sentence length averaged 35.21 characters and ranged from 19 to 59. Preparation removed zero duplicates and zero blank lines. The split union matched the raw corpus, with zero pairwise overlap. All eight categories appear in every split.

| Split | Sentences | Text characters | Full windows |
| --- | ---: | ---: | ---: |
| Train | 4,000 | 140,836 | 148,820 |
| Validation | 500 | 17,624 | 18,608 |
| Test | 500 | 17,592 | 18,576 |
| Total | 5,000 | 176,052 | 186,004 |

The 32-token tokenizer round-tripped the demo sentence with BOS 30 and EOS 31. The corpus uses 29 of 30 text characters, with zero question marks. Tests verified 16-token CPU `torch.long` inputs and targets, a one-token shift, ID bounds, indexing, and DataLoader batching.

## Verification environment

The workflow ran on 64-bit Windows 11 build 26300 with an AMD Ryzen 5 5600H, 12 logical CPUs, and 16,473,489,408 bytes of visible physical memory. Verification used Python 3.12.10, PyTorch 2.5.1+cpu, NumPy 1.26.4, PyYAML 6.0.1, and pytest 8.3.5. PyTorch reported neither CUDA nor HIP support.

All four workflow scripts exited successfully. The final `python -m pytest -v` run passed all 28 tests in 9.89 seconds. The tests verified byte-for-byte reproducibility using two independent runs with seed 42.

## Reference SHA-256 hashes

| Artifact | SHA-256 |
| --- | --- |
| `aevyx_corpus_0.txt` | `a0b0d70555e08df0477739e4e82b854e6d57bbb7caaa226e15a02a0d50f7aa45` |
| `train.txt` | `365aa5962e8f31e9937569eea1aa2b285a41ac93af21e51f074bb74b908f1494` |
| `validation.txt` | `afeb07d41e97c2874e663306c33ed4356d3f5aa337c239e19dca7503b336680d` |
| `test.txt` | `b1fff8ead97b2df51c71d267243c5b116245b573ab880145f31567adf0fa69f3` |
| `tokenizer.json` | `350706634668fd2b803c13e79055536b3f771ad34a6f1ec1134e5cc1883183a1` |
| `metadata.json` | `d0ee6e458879bfb71f755213255d4be4d38161a5003f3b46be4072d4a42412ea` |

## Limitations and readiness

The README documents the preferred Python 3.11 virtual environment. The runner had no usable Python 3.11 interpreter, so a fresh 3.11 setup remains unverified. The held-out splits measure new combinations of familiar templates and vocabulary. The corpus also gives the question-mark token no observed examples.

The configuration, tokenizer, and CPU dataset are ready to serve as Stage 2 inputs. There are no known implementation blockers for that handoff. Stage 2 implementation remains outside this work.
