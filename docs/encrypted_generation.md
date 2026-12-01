# Client-assisted encrypted generation

`scripts.encrypted_generate` runs the Stage 6 client against the frozen Stage 5 decoder. The model uses 32 logits, a width-8 embedding, and a trained window of 16 tokens. `configs/stage_06.yaml` selects the two-thread `extended_precision` profile.

## Session and token loop

1. Load the tokenizer and client embedding archive. Create the CKKS keys and start a public evaluator process. Send only the public context, evaluation keys, model identity, and protocol metadata. The worker verifies the decoder archive and public key context once.
2. Encode the prompt once with a BOS prefix. Preserve the full token history. Before each prediction, take the last 16 IDs and assign positions from zero within that window. Compute token-plus-position embeddings on the client.
3. Pack each row as eight features, a homogeneous `1`, and zero padding in a periodic 32-lane carrier. Encrypt fresh rows for every request. Requests start at native chain index 8 regardless of the previous output.
4. Evaluate the Stage 5 polynomial graph and return one encrypted vector of 32 logits at index 0. Verify the response identity and shape before consuming the result. The worker discards request ciphertexts after processing.
5. Decrypt on the client and reject invalid logits. Greedy selection chooses the lowest eligible ID on a tie and excludes BOS. Optional seeded sampling reuses the plaintext temperature, top-k and top-p policy. The client appends the chosen ID before preparing the next context. EOS counts as a prediction and adds no visible character. Generation otherwise ends at the requested token budget or on failure.

Once the window fills, every new token can shift a retained token's position. The client computes embeddings for the entire current window. The evaluator holds no reusable generation cache.

## Running and inspecting

Use `python -m scripts.encrypted_generate --help` for all flags. The terminal flushes visible characters as decisions occur. `--no-stream` prints the continuation at the end. `--progress` prints the current step, window length, completed predictions and elapsed time on standard error. `--verbose` adds per-step timings. `--verify-reference` adds a trusted-client Float64 comparison. You can inspect saved public experiment results using `python -m scripts.inspect_generation_session`.

Timeouts, invalid or out-of-order replies and cancellation stop generation at the last verified token. Observed errors produce a partial result and an unsuccessful CLI exit. A failed transport closes the worker and the client clears the session. See the [threat model](threat_model.md).
