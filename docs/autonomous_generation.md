# Autonomous encrypted generation

The Stage 8 runner encrypts initial token-only embeddings in trusted setup and imports the server key once. The evaluator uses the existing mixed Q16 transformer and stable tournament for every public iteration. The selected token ciphertext drives the Stage 7.6 embedding mux, and that encrypted embedding enters the next model input. No client action is on the path between iterations.

The encrypted EOS latch starts false. Each returned slot carries an encrypted ID plus active, visible and EOS flags. The first active EOS slot is hidden from visible text and sets the latch. Later slots carry encrypted dummy ID 31 with inactive and invisible flags. The evaluator still performs the same number of iterations and appends the encrypted dummy embedding. Trusted decoding runs only after the worker exits.

The default demonstration prepares references without launching private inference.

```console
python -m scripts.encrypted_autonomous_generate --prompt "" --max-new-tokens 2 --verify-reference
```

The prepared benchmark uses the frozen Stage 7.6 one-token context. The private two-token experiment is deferred to Stage 10. The existing WSL runner and approval gate remain available for that experiment.
