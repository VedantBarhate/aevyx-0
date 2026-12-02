# Aevyx-0

Aevyx-0 is a small research prototype for running autoregressive transformer computations on encrypted data. It uses a 1,240-parameter character decoder with vocabulary 32, context 16, one attention head and one block. Its synthetic-language model serves as a cryptographic feasibility testbed. General-purpose language modeling and production deployment are outside its intended use.

## What the experiments establish

| Path | Verified result |
| --- | --- |
| Private CKKS | Native encrypted logits and client-assisted generation. Stage 6 matched 21 of 21 trusted greedy decisions. Stage 9 reproduced two decisions over authenticated loopback HTTP. |
| Private TFHE-rs | One native BOS-only integrated prediction returned token ID 19, all 32 exact Q16 logits, encrypted selection and embedding, and a subsequent encrypted query witness. The run took 51 min 54 s end to end. |
| Experimental autonomy | The fixed-budget encrypted loop passed one through three public-trivial steps, with an independent two-step archive and HTTP test. Genuine private multi-token and private full-context TFHE verification remain deferred. |

The client owns the private key. The public evaluator sees ciphertexts, public weights, public evaluation material and operational metadata. The system assumes an honest-but-curious evaluator and a trusted local OS. [Security review](docs/SECURITY.md).

## Quick start

Windows CPU environment with Python 3.12 and the matching frozen artifacts. The [reproducibility guide](docs/REPRODUCIBILITY.md) documents artifact identities, dependencies, WSL and testing.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m scripts.aevyx_server --create-token
python -m scripts.aevyx_server
```

In a separate trusted terminal with the same environment, inspect modes and run bounded requests.

```powershell
python -m scripts.aevyx_client capabilities
python -m scripts.aevyx_client generate --mode private_ckks --prompt= --max-new-tokens 1
python -m scripts.aevyx_client generate --mode autonomous_tfhe --prompt= --max-new-tokens 2 --prepare-only
```

The CKKS command requires the frozen evaluator and trusted bundles. The autonomous command prepares a reference locally. To run the opt-in public-trivial diagnostic, follow the [local deployment guide](docs/local_deployment.md). To rebuild the deterministic corpus use `python -m scripts.generate_corpus` and `python -m scripts.prepare_dataset`. Ordinary tests run with `python -m pytest`. The [Windows verification command](docs/REPRODUCIBILITY.md#verify-and-launch-locally) covers the CPU Triton workaround and optional native test.

## Documentation

| Topic | Document |
| --- | --- |
| Research questions, model, methods and results | [Main research report](docs/AEVYX_Research_Report.md) |
| Final verification and release recommendation | [Stage 10 report](docs/stage_10_report.md) |
| Model and data limitations | [Model card](docs/MODEL_CARD.md), [research limitations](docs/LIMITATIONS.md) |
| Architecture and trust boundary | [Diagrams](docs/AEVYX_Architecture_Diagrams.md), [security review](docs/SECURITY.md) |
| Reproduction, tests and API | [Reproducibility](docs/REPRODUCIBILITY.md), [local deployment](docs/local_deployment.md) |
| Benchmark and capability records | [Stage 10 tables](results/stage_10/README.md), [verification matrix](results/stage_10/verification_coverage.csv) |
| Future research | [Deferred validation register](docs/DEFERRED_VALIDATION.md) |
| Historical milestones | [Experiment index](docs/experiments.md), [changelog](CHANGELOG.md) |

## AEVYX Playground

Try the frozen checkpoint in the terminal with `python -m scripts.demo --mode plaintext --prompt "the cat" --max-new-tokens 20`. The local Streamlit dashboard adds a computation inspector, numerical comparison and archived benchmark replay. [Playground setup and usage](docs/PLAYGROUND.md).
