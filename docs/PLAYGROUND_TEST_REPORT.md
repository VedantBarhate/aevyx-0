# AEVYX Playground functional testing and model output evaluation

## Overall verdict

The Playground works as a local research demonstration. It makes the difference between ordinary inference, genuinely private client-assisted CKKS and public-trivial TFHE-rs visible. The trained model reliably produces supported characters and occasional recognizable fragments. On these prompts it did not produce coherent long completions, conversational answers or useful factual or mathematical responses. Use it to demonstrate the computation and privacy boundary.

## Checkpoint and startup

The actual `checkpoints/stage_03/regularization/selected/aevyx0_best.pt` loaded in evaluation mode. Its SHA-256 matched `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`. The model has 1,240 trainable parameters, vocabulary 32 and context 16. The unchanged Q16 archive matched `e806b5cb0eb7297c0972591aadedb17b55819a1faaeb05271b5379b88af2fa94`. No model training or weight changes were made.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run playground/app.py --server.address 127.0.0.1
python -m scripts.demo --mode plaintext --prompt "the cat" --max-new-tokens 32
```

Use a separate terminal for the Stage 9 server. Create a local token once if needed.

```powershell
python -m scripts.aevyx_server --create-token
python -m scripts.aevyx_server
```

For the opt-in public-trivial TFHE diagnostic, use the existing WSL setup and the evaluator's `--enable-tfhe` option. [Playground setup](PLAYGROUND.md) and [native deployment](local_deployment.md).

## Browser and first-use experience

Automated Edge Chromium opened the real Streamlit server on IPv4 loopback. It verified prompt editing, default generation, rendered output and metrics, stale-result labeling, Clear and prompt reset, TFHE preparation, and navigation across all five sections. This was automated browser interaction. The default plaintext workflow is one page and advanced token details are expandable. Runtime metrics are shown ahead of token IDs. [Browser screenshot](../results/playground/playground.png) and [application checks](../results/playground/application_tests.json).

Actual browser testing found that Clear removed the prior output but left the edited prompt in the textarea. The callback now restores widget values explicitly. Changing settings used to leave the old continuation beside the new controls. It is now labeled as a previous run. The app also gates submission across browser sessions to keep one active run and prevent an unbounded background queue. Streamlit's file watcher logged a PyTorch introspection traceback, so the local config disables the watcher. Restart the app after changing its source.

## Prompt evaluation

All 50 specified prompts were submitted to deterministic greedy plaintext inference with a maximum of 32 new tokens. There were 46 accepted as entered, two normalized and two rejected. The all-space prompt normalized to empty. The 129-character supported test was built by repeating the supplied long bird prompt three times with spaces. Trailing space normalized away. Its retained context produced the same continuation as the shorter bird prompt. `Hello! 123` and `@#$%` were rejected by the existing tokenizer. Rejections are tracked separately from model runs.

| Prompt | Exact continuation | Observation |
| --- | --- | --- |
| Empty | `the bore sead the tread the tre ` | Recognizable opening followed by repetition |
| `the little boy` | `the seats the treads the treads` | Readable words and recurring local patterns, with a broken prompt boundary |
| `the cat` | `e seads the the fa fa the farere` | Stable live demo of raw output and repetition |
| `who are you?` | `s the father far the father f fa` | No appropriate response |
| `what is the sun?` | `te the sets the tron an an thead` | No identifiable factual answer |
| `two plus two is` | `arom an an thetse tron the the ` | No arithmetic result |
| `the capital of india is` | `the fthe fatst tom the tror the` | No identifiable factual claim |
| `humans need` | `.` | EOS arrived after the period and the clause remained incomplete |

The CSV contains every exact continuation and token ID, including spaces, as well as effective prompts, EOS and context behavior. [Complete prompt evaluation](../results/playground/prompt_evaluation.csv).

The strongest relative examples were the empty prompt and `the little boy`. Both contain recognizable words and both lose coherence. The weakest task responses include the arithmetic and capital-city prompts, which produced neither answers nor identifiable claims. The shortest failure was `humans need`, which returned only a period and EOS.

The five 0–5 scores are qualitative judgments of these fixed outputs. A zero indicates no evidence, one indicates weak fragments, three indicates partial evidence, and five indicates strong performance. Repetition control measures repetition alone, so a single premature period can score well on that axis and poorly elsewhere. The respective means were grammar 0.63, relevance 0.23, recognizable words 3.06, structure 0.60 and repetition control 1.65. These are neither standardized metrics nor independent human ratings. A separate mechanical score checked lowercase generated or boundary-overlapping word forms against the distinct lowercase training-corpus words. Its mean was 44.9% on continuations with word forms. It rewards forms seen in training, with no claim about general vocabulary or semantic meaning. All output characters were in the supported vocabulary. Forty-seven of 48 runs repeated at least one four-character sequence, and one emitted EOS.

## Existing validation split

Used 30 distinct row positions from the original 500-sentence validation split, selected without replacement with Python RNG seed 42 and sorted by one-based index. Prefixes comprise the first half of each sentence's whitespace-delimited words. The split SHA-256 was `afeb07d41e97c2874e663306c33ed4356d3f5aa337c239e19dca7503b336680d`. This was an already used validation split and no training occurred.

Exact suffix match was 0/30. Twenty-four had a positive shared-prefix length, which can count a leading space, and the longest was five characters. Two emitted EOS. Review did not find a plausible complete alternative sentence, although some continuations contain readable fragments. A different valid suffix would have counted as plausible independently of exact match. [Validation fixtures and generated continuations](../results/playground/dataset_evaluation.csv).

## Generation length, repeatability and performance

Five prompts ran with budgets 1, 5, 10, 20, 32 and 50. They retained a rolling 16-token window. None of these length probes stopped at EOS. Across the five prompts, repeated four-gram occurrences were 0, 0, 0, 11, 34 and 65 as the budget increased. Mean elapsed time was 9.3, 12.6, 15.9, 23.3, 32.8 and 47.2 ms. Short budgets reveal useful readable fragments, including `the` at the start of the empty prompt. Fifty tokens exposed repetition and no coherent long continuation. All ten greedy fixtures matched across three repeats. The Playground uses greedy decoding, so sampling was outside this evaluation. [Length sweep](../results/playground/generation_length_tests.csv).

Model load and verification took 53.2 ms. The first measured inference took 84.9 ms. Across 47 warm accepted or normalized prompts, mean latency was 32.0 ms, median 30.9 ms, nearest-rank p95 42.1 ms and maximum 45.3 ms. Aggregate throughput was 947 tokens/s and peak sampled trusted Python-process RSS was 195.5 MiB. These are local Playground adapter measurements including trace collection. Streamlit HTTP readiness was 4.34 s, measured separately before checkpoint rendering. [Performance and repeatability](../results/playground/performance.json).

## Private CKKS comparison

Three separate single-token predictions ran through the real Playground adapter and independent authenticated Stage 9 server. Each used a fresh run session. The selected token matched both the independent Float64 reference and the frozen PyTorch model in all three cases.

| Prompt | Context rows | Plaintext / CKKS token | Float64 MAE | Float64 max error | Evaluation job | Total |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Empty | 1 | 19 / 19 | 0.00003905 | 0.00013185 | 6.50 s | 48.97 s |
| `a` | 2 | 19 / 19 | 0.00003787 | 0.00022088 | 9.97 s | 55.93 s |
| `the` | 4 | 26 / 26 | 0.00004489 | 0.00028650 | 13.36 s | 50.91 s |

Token 26 represents a space. Requests carried approximately 1.82, 3.65 and 7.30 MB of framed ciphertexts. Each encrypted reply occupied 262,389 bytes. The maximum sampled combined API-process plus worker RSS was approximately 4.09 GiB. This is the supervisor's measurement scope and excludes the separately running trusted generation process. Per-step key setup, encryption, deserialization and decryption measurements, all 32 logits for each reference and CKKS result, ciphertext digests and limited previews are in the [backend comparison](../results/playground/backend_comparison.json). This small sample establishes matching predictions on these histories.

## Experimental TFHE-rs and privacy checks

Preparation stayed local and displayed no generated output. The explicitly selected live public-trivial diagnostic returned IDs 19 and 7, exact reference logits and sequence flags, one server-key restore and zero intermediate client calls or decryptions. The evaluator ran for 38.30 seconds with about 247 MiB peak process-tree RSS. The historical Stage 7.6 viewer preserves the genuine single-token private result and its 51 min 54 s end-to-end time. The trusted two-token reference and the public-trivial result remain separately labeled. No genuine private autonomous TFHE run or private full-context run was launched. The aggregate elapsed time of the newly run encrypted experiments, including setup and transport, was approximately 230 seconds.

The trusted HTTP client inspected actual outbound request metadata and binary bodies before transfer. Session uploads carried the public material schema, and CKKS job inputs decoded as the correct number of bounded encrypted packets under the declared session. CKKS public workers confirmed `has_secret=false`. The returned binary logits were decoded on the trusted side. Credential-free and invalid-credential capability requests both returned HTTP 401. Captured ordinary server logs contained neither the credential nor plaintext-output markers. The inspector derives previews from real serialized bytes and the default export omits plaintext, private IDs, credentials and full ciphertexts. These checks cover the observed local path under the documented trust assumptions. [Security boundary](SECURITY.md).

## Reliability and regression

Tests cover missing and mismatched checkpoints, tokenizer rejections, unsupported budgets, missing or unreachable servers, HTTP 401 handling, polling timeout and cancellation requests, failed backend status, expired sessions, held/duplicate submissions, mode changes, reset and export privacy. Actual browser checks covered the normal UI and the discovered reset issue. Controlled timeout, failed-backend and cancellation conditions are exercised by transport mocks or bounded worker tests. They did not interrupt the four successful native demo runs. The suite collected 206 tests, with 205 passed, zero failed and 1 skipped in 78.85 s. The skipped test was the existing opt-in two-step native CKKS regression. See the [recorded checks](../results/playground/application_tests.json) for the collected, passed and skipped counts and runtime.

## Suggested live demo

Start with the empty prompt at two or five tokens, then show `the cat` at 20 to explain the limits of the model. Use `humans need` to show EOS behavior, or the long bird prompt to illustrate truncation. Use the empty prompt at one token for the live private CKKS comparison. Use TFHE preparation or the recorded Stage 7.6 result when a fast explanation is needed. The public-trivial live diagnostic is suitable when a short native run is desirable. Future demo work could add a clearer key-setup progress indicator and measure more native fixtures within an explicitly chosen budget.
