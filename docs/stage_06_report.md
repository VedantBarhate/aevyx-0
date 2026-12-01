# Stage 6 verification report

## Implementation and preservation

Stage 6 uses the frozen Aevyx-0R checkpoint `59e096606309870951b09e1c7ab76fdd8ae8da0c55da920863a14a77459c3ba7`. The existing client, original-reference and evaluator archives retain their Stage 5 hashes. The generation experiment records archive identities for each session. The previous corpus, training and selected weight files, Stage 5 result JSON, and deferred 108-context manifest remain available. Recorded SHA-256 fingerprints are in `runs/stage_06/preservation.json`.

`aevyx/crypto/generation_state.py` and `generation.py` implement client history, window-relative positions, fresh row encryption, decoding, stopping and verification. `protocol.py` and `worker.py` provide the persistent public process, reply validation, pipe and CPU accounting, and controlled native thread selection. The Stage 5 encrypted model graph and exported weights are reused unchanged. The default is greedy, `extended_precision`, two evaluator threads, a five-token budget, and a 16-token context.

`scripts/encrypted_generate.py` streams the result in the trusted terminal. `scripts/inspect_generation_session.py` inspects stored public sessions. `experiments/crypto/stage6.py`, `generation_equivalence.py` and `attention_associativity.py` run the public fixtures and Float64 investigations. `benchmarks/encrypted_generation.py` summarizes native traces and session measurements. `configs/stage_06.yaml`, `pyproject.toml`, and the two new test modules define the settings and verification policy. README and the threat model describe use and leakage. The experiment log records outcomes by study identifier.

## Boundaries and failure handling

The worker loads the public decoder archive and verifies a CKKS context that carries no secret key. The client sends bounded metadata and ciphertext frames. Prompt, IDs, local reference, final decrypted logits, token decisions and stop state stay in the trusted client. Per-window row count, serialized sizes, request timing, and session termination are observable. Repeated windows receive fresh randomized ciphertexts. No path substitutes plaintext results for a failed encrypted request.

Malformed, stale and duplicate replies are rejected. Timeout kills and reaps the public worker. CUDA and network transport are outside this CPU local-process experiment. The [generation architecture](encrypted_generation.md) describes history, the [threat model](threat_model.md) covers leakage, and the [benchmark report](encrypted_generation_benchmarks.md) records host versions, cold setup, first-character latency, memory, throughput, wire bytes, and the thread comparison.

## Stage 6A results

Across 7 independently evaluated public prompts and two key sessions, 21 genuine CKKS requests yielded 20 visible characters and one EOS. They matched the local eligible greedy choice 21/21 times and the independent Float64 trajectory 7/7 times. Aggregate logit MAE was 7.62e-05, observed maximum error was 0.000975, and 0 logits were non-finite. The suite met the declared finite-sample numerical targets.

The baseline reused one public worker for 17 requests, one public-context transfer, and clean shutdown. Context grew from 1 to 3 on the empty-prompt case and from 15 to 16 on the sliding case, followed by two slides with positions reassigned. All request IDs were distinct, the ciphertext payload hashes differed from the preceding request, and every input loaded at chain index 8. Final logits returned at index 0 on every step. Example native transitions are `q` 7, `score_products` 6, `packed_score_reduce` 5, `weighted_value` 4, `o` 3, `up` 2, `square` 1, `head` 2, `bias` 0.

A separate key session generated 4 more predictions from `a dog`. The public smoke run used separate keys again and reproduced `the` from the empty prompt. See the [per-fixture equivalence results](encrypted_generation_equivalence.md) and the [session and performance tables](encrypted_generation_benchmarks.md).

The terminal demonstration ran `python -m scripts.encrypted_generate --prompt "the cat" --max-new-tokens 2 --verify-reference --verbose`. It streamed `'e '` in 67.24 s warm, matched the Float64 continuation and both local decisions, and closed the worker. The public evaluator had no secret key.

## Stage 6B optimization investigation

The original attention computes each scaled query-key score, multiplies by its value, and sums across the window. The Float64 experiment also forms the 8 × 8 sum of `outer(k, v)` and multiplies it by the query. It uses the exported scaled query weights and the fixed training-time normalization. All 16 context lengths were checked at each of two input magnitudes. The maximum observed Float64 difference was `7.11e-15`.

During growth, retained embeddings keep their positions. When the window slides, each retained row moves one position left. The correction for a projected row is `(p_new − p_old) @ W` with its affine bias already present. Float64 reuse errors reached `0.138` without a correction and `4.44e-16` with one. On the current carrier a native candidate would need that correction encoded at the cached ciphertext's scale and chain index, repeated in every physical period with zeros in the other lanes. A plaintext addition could preserve depth if those invariants hold. Cache reuse would link rows across requests and require the evaluator to retain ciphertext state. The cache feasibility experiment used Float64 and the candidate stayed out of the generation baseline.

With one ciphertext per row, affine transforms, score reductions, and homogeneous biases operate within a repeating 32-lane period. Feature-wise carriers could reduce ciphertext count at full context, but would require cross-feature reductions and projecting only the final query from a batch of window positions. Multi-row ciphertexts would need row-isolated rotations and masks to keep lanes and bias anchors from crossing row boundaries. Packing `K.T @ V` needs 64 feature-pair lanes or several carriers, extraction and replication of projected features, plus reductions whose cost can offset the score work they remove. These proposed layouts have no verified encrypted schedule or native benchmark. Any additional rescale on the longest current path would exceed the measured budget.

Four native threads gave the shortest measured short-window sequence, 31.71 s versus 34.79 s at two threads. The selected two-thread graph completed length-16 steps at a 62.07 s median and 58.93 s minimum. The 30-second aspiration remains open. Further full-window thread trials would be needed to measure a speedup there.

## Stage 7 readiness

The output is one encrypted 32-logit vector. The selected graph consumes all eight ordinary rescaling levels. At index 0 there is no ordinary rescaling budget for additional comparison products. The client decrypts the vector, excludes BOS ID 30, selects the eligible maximum with lower ID winning a tie, and treats EOS ID 31 as an included but invisible terminal token. Encrypted token selection would need a new design and measured numerical margins. Future directions include approximate polynomial comparisons, scheme switching, ciphertext refreshing, alternate parameter schedules, and other supported cryptographic backends. Stage 6 implements client-side selection.

## Numerical bounds from the observed logits

Observed decrypted logits ranged from -54.3664 to 42.2442. Observed eligible encrypted top-two margins ranged from 0.00426313 to 14.5226. The smallest reference margin was 0.00423639. Any later comparison design will need tests concentrated around small margins as well as the observed logit extremes.

## Final verification

Rechecked all 22 recorded SHA-256 fingerprints after the experiments. Ruff and `git diff --check` passed. Verification used the optional native dependencies on the Python import path.

| Run | Passed | Failed | Skipped | Deselected |
| --- | ---: | ---: | ---: | ---: |
| Pre-change regression | 96 | 0 | 0 | 0 |
| Fast plaintext and state regression | 100 | 0 | 0 | 13 |
| Stage 6 state, failure and protocol checks | 16 | 0 | 0 | 1 |
| Final regression including existing crypto tests | 112 | 0 | 0 | 1 |
| Opt-in native two-step integration | 1 | 0 | 0 | 112 |

```powershell
python -m pytest -v -m 'not crypto'
python -m pytest -v -m 'not generation_native'
$env:AEVYX_NATIVE_GENERATION = '1'
python -m pytest -v -m generation_native
```

Failure tests preserve partial text on controlled timeout, evaluator exit, cancellation, resource-limit and protocol-error paths. Framing checks cover stale and duplicate replies, wrong session or profile, wrong width, and unexpected metadata types. A real subprocess was killed and reaped in the transport timeout test. The native two-step test checked one initialization, fresh ciphertexts with full start depth, request identity, final index 0, exact reference agreement, and normal cleanup.

The public suite remains a small greedy evaluation on one host. The associative and cache studies establish Float64 feasibility, and the packing study is a design assessment. Native throughput below 30 s at full context, a verified native optimization beyond the baseline graph, and autonomous encrypted token selection remain open. The larger Stage 5 manifest remains available for its original single-prediction study.
