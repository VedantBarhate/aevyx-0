# Final integrated inference protocol

The evaluator role in `native/tfhe_backend/src/bin/evaluator.rs` loads public TFHE-rs server material, public model data, the context length and encrypted embedding rows. It writes only public progress records and encrypted results. Trusted setup and verification are separate invocations with the short-lived private key archive. The evaluator is supervised by `experiments/crypto/stage76.py`.

For a bounded status check, run `python -m scripts.encrypted_radix_predict --prompt "the cat" --verify-reference`. Actual computation requires `--run` under WSL and an approved timeout. In an integrated run the transformer produces the logits consumed by the tournament, and the selected ciphertext drives the embedding lookup. The return format carries the exact 32-lane one-hot representation. Lane 31 is encrypted EOS. It can support fixed-budget EOS-aware masking in a later stage.

The embedding bridge applies position `min(context, 15)`. Position 15 is the final slot for the rolling 16-token window. The resulting signed Q16 coordinates feed one real query projection as a reuse witness. This is an arithmetic reuse test. No second complete generation step is included. TFHE-rs carries and programmable bootstrapping apply throughout the radix evaluation. No independent aggregate bootstrap count or unlimited reuse guarantee is inferred.

## One-hour private result

**Short context (1 tokens).** Verified. Selected ID 19 (t), Q16 reference ID 19, Float64 reference ID 19. Native evaluation took 3107.48 seconds and the end-to-end run took 3113.89 seconds. Peak sampled process-tree RSS was 240.24 MiB. Intermediate decryptions were 0. The 32-logit exact check passed. Float64 mean absolute error was 5.31705897e-05, with maximum error 0.000179755131. The encrypted one-hot check passed. Encrypted EOS decoded to 0. The embedding, positional addition and query reuse checks passed. Retained 32 encrypted logits.

Level 5 is demonstrated for private short-context inference, including actual encrypted embedding and query reuse. Level 4 is also demonstrated on that scope. This result supports beginning experimental Stage 8 development.

The complete circuit passed the public-trivial context-16 schedule test. Genuinely private context-16 and broader native validation are deferred. No autonomous generation was run and Stage 8 was not started.
