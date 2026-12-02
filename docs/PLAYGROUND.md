# AEVYX Playground

The Playground is a trusted local interface for the frozen Aevyx-0R model. It includes a terminal demo and a Streamlit dashboard. The Stage 9 evaluation API runs separately and receives only the approved encrypted artifacts and operational metadata.

## Frozen artifacts

| Artifact | Repository-relative path | Size | Verified SHA-256 |
| --- | --- | ---: | --- |
| Aevyx-0R checkpoint | `checkpoints/stage_03/regularization/selected/aevyx0_best.pt` | 90,768 bytes | `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7` |
| Aevyx-0I Q16 archive | `runs/stage_07_4/model.json` | 21,880 bytes | `e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94` |

The model loaded with 1,240 trainable parameters. The architecture and tokenizer come from [model.py](../aevyx/model.py) and [tokenizer.py](../aevyx/tokenizer.py). The demo reuses the [checkpoint loader](../aevyx/checkpoint.py), [greedy inference](../aevyx/generation.py), [Q16 loader](../experiments/crypto/stage74.py), [trusted CKKS client](../aevyx/research_client.py), and [Stage 9 evaluator](../scripts/aevyx_server.py). A missing or altered checkpoint produces an error. Obtain the original frozen artifact through an authorized channel. [Reproducibility guide](REPRODUCIBILITY.md).

## Start locally

Install the existing project and application dependencies plus Streamlit 1.45.0 in the research Python environment. The Playground adds no separate plotting dependency. Streamlit supplies the chart and table rendering. [Streamlit configuration](https://docs.streamlit.io/develop/api-reference/configuration/config.toml).

```powershell
python -m pip install -r requirements.txt
python -m scripts.demo
python -m scripts.demo --mode plaintext --prompt "the cat" --max-new-tokens 20
python -m streamlit run playground/app.py --server.address 127.0.0.1
```

Open `http://127.0.0.1:8501` for the default Streamlit port. The dashboard has Playground, Computation Inspector, Model Architecture, Benchmarks and Research Status sections. The tokenizer view shows the original token IDs plus BOS, the retained window and reset positions. Unsupported characters follow the existing tokenizer behavior. The inspector displays measured timings, actual logits, and at most 24 ciphertext bytes per preview along with byte length and SHA-256. Benchmarks load the tracked Stage 10 tables and the replay viewer reads fixed, public evidence paths.

## Execution modes

| Mode | What runs |
| --- | --- |
| Plaintext | Frozen local PyTorch inference with deterministic greedy selection, rolling context, BOS exclusion and EOS stopping. |
| Private CKKS | Stage 9 TenSEAL client-assisted generation over authenticated loopback HTTP. Trusted decryption, comparison and selection occur after each prediction. A run reuses its public context across steps. |
| Experimental Autonomous TFHE-rs | Local Q16 preparation by default. The separately selected diagnostic runs the frozen public-trivial fixture with an enabled Stage 9 TFHE backend. The replay viewer displays historical evidence without running native inference. |

For CKKS, set the existing TenSEAL import path if installed in `.crypto-deps`, create the Stage 9 token once, and start the evaluator. The browser UI reads the local token file without displaying its contents. Run the trusted terminal from the same Python environment.

```powershell
$env:PYTHONPATH = (Resolve-Path .crypto-deps).Path
python -m scripts.aevyx_server --create-token
python -m scripts.aevyx_server
python -m scripts.demo --mode ckks --prompt "the cat" --max-new-tokens 1 --verify-reference
```

Use separate terminals for the evaluator and either client. A missing or stopped evaluator produces a connection error. For the optional public-trivial TFHE diagnostic, follow the native setup in the [local deployment guide](local_deployment.md), start the evaluator with `--enable-tfhe`, and explicitly select the diagnostic in the UI or terminal. The diagnostic always runs the empty prompt with two steps.

```powershell
python -m scripts.demo --mode tfhe --prompt= --max-new-tokens 2 --prepare-only --verify-reference
python -m scripts.demo --mode tfhe --prompt= --max-new-tokens 2 --public-trivial
```

The browser and demo CLI do not expose a launch action for long private TFHE experiments. With separate authorization, the existing native CLI and its bounded reproduction commands provide that route. The historical single-token runtime was 51m 54s. Approximately 1h 55m for two tokens is an estimate, and 3.61h at context 16 is a forward projection. [Approval-gated commands](REPRODUCIBILITY.md#approval-gated-native-experiments).

## Observed demo results

The terminal ran frozen plaintext inference for `the cat` and returned `e seads the the fa f` as its 20-token continuation. The token IDs were `[4, 26, 18, 4, 0, 3, 18, 26, 19, 7, 4, 26, 19, 7, 4, 26, 5, 0, 26, 5]`. Preparation of the BOS-only Q16 fixture displayed trusted reference IDs 19 and 7 with zero tokens actually generated. The Streamlit interaction test ran the frozen plaintext model and displayed its two-token continuation `th` for an empty prompt.

The encrypted modes use the previously verified Stage 9 integration. No new private CKKS HTTP experiment, public-trivial TFHE experiment or deferred private TFHE experiment was launched for Playground development. Live CKKS ciphertext and numerical views are populated only when the user runs the enabled local evaluator.

## Verification results

- The focused suite passed all nine tests. Streamlit AppTest exercised real plaintext generation and all five sections. Adapter failure paths were tested without launching native jobs.
- The bounded regression collected 201 tests, with 200 passed and one skipped in 90.93 seconds. The skipped test was the existing opt-in, two-step native CKKS generation test. The only warning came from Streamlit's Altair chart adapter.
- The Streamlit launcher responded to a loopback health check and served the application document. The existing Stage 9 server advertised its CKKS mode through an authenticated capability request. After shutdown, the demo reported the unavailable evaluator and emitted no generated continuation.

## Privacy and test scope

Streamlit runs on IPv4 loopback with usage telemetry disabled. Prompt, private key, embeddings and decoded values are local to the trusted UI. Session results are in memory and are cleared through the UI. Downloads contain aggregate metrics by default. Including prompt text, continuation and generated IDs requires an explicit opt-in. Downloads never contain private keys or complete ciphertexts. CKKS and TFHE jobs keep the evaluator's existing cancellation and resource guards. Cancellation during synchronous key setup takes effect at the next checked boundary.

New files live under `playground/`, `.streamlit/config.toml`, `scripts/demo.py`, `tests/test_demo.py`, `tests/test_playground.py` and this guide. The existing plaintext generator, trusted HTTP client and public-trivial diagnostic gained optional observation hooks. Frozen model weights, tokenizer, cryptographic implementations and archived evidence were left in place.
