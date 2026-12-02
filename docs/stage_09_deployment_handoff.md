# Stage 9 experimental client/server handoff

Stage 8 is implementation-complete at Level 3. The evidence covers the public-trivial generation loop and an independent two-step evaluator round trip. Use that round trip as the Stage 9 deployment smoke test. Private multi-token verification remains a Stage 10 experiment.

| Role | Existing interface | Ownership |
| --- | --- | --- |
| Trusted client setup | The `setup` role in `native/tfhe_backend/src/bin/autonomous.rs` | Tokenization, token-only input embeddings, the client key and trusted references |
| Server evaluator | The `evaluate` role in the same binary | The versioned request, public Q16 model, compressed server key and encrypted embedding rows |
| Trusted client verification | The `verify` role in the same binary | Final slot decoding, reference comparison and post-run logit diagnostics |
| Local supervisor and reference runner | `experiments/crypto/stage08.py` | Role invocation, resource and timeout guards, cancellation, and partial evidence |

Carry the existing v1 request and response across the deployment boundary. Preserve session identity, the bounded public step count, encrypted token and validity flags, encrypted EOS, and the final finished flag. Keep the client key and reference outputs in the trusted client. The evaluator retains one server-key session for all steps.

An experimental deployment should verify request rejection, output order and session binding, cancellation and partial-output handling, and clean separation of client and server material. The local archive test establishes these protocol boundaries for an honest-but-curious evaluator. Network transport and deployment controls require their own Stage 9 checks.

Use the existing status command to inspect the trusted reference with no native private launch.

```console
python -m scripts.encrypted_autonomous_generate --prompt "" --max-new-tokens 2 --verify-reference
```

[Stage 8 verification](stage_08_report.md) and [protocol security](autonomous_generation_security.md).
