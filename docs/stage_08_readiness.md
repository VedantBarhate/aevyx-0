# Stage 8 readiness

The bridge depends on a verified encrypted 32-lane token indicator in a compatible OpenFHE context. Given that indicator, a public linear projection could map it to the frozen width-eight embedding table. The EOS bit would be extracted from slot 31. A scalar tournament ID would need an additional encrypted conversion. The small selection trials do not demonstrate those operations.

The earlier secure CKKS bootstrap recovered capacity on a separate numerical vector. No refresh or embedding projection has been verified on an actual full-vocabulary selector output. OpenFHE level and scaling-state measurements are specific to each experiment. Stage 8 readiness remains open. [Stage 7.2 verification](stage_07_2_report.md).

Stage 7.3 produced an encrypted 32-lane one-hot output and encrypted EOS in an independent public-only run over directly encrypted scores. Embedding projection, a compatible CKKS refresh of that output, and ciphertext-only integration with the transformer still lack verification. [Stage 7.3 report](stage_07_3_report.md).

Stage 7.4 has no native integrated word output available for an embedding or renewal test. Stage 8 readiness remains open. [Stage 7.4 report](stage_07_4_report.md).

Stage 7.5 has no integrated native TFHE-rs output available for an embedding or ciphertext-reuse trial. Stage 8 readiness remains open. [Stage 7.5 report](stage_07_5_report.md).

Stage 7.6 passed the complete schedule with public-trivial ciphertexts and retained encrypted query and key checkpoints from its capped private short-context attempt. It has no verified private integrated selected token or private embedding reuse witness. Stage 8 readiness remains open. [Stage 7.6 report](stage_07_6_report.md).

## Interfaces for experimental Stage 8 development

- The TFHE-rs tournament returns an encrypted original token ID and encrypted winning Q16 score. Its one-hot output includes lane 31 as the encrypted EOS indicator. BOS is excluded by the public candidate schedule.
- The encrypted ID feeds an eight-coordinate embedding lookup. The bridge adds the public positional row in Q16 and widens the positioned result to the transformer input representation for the existing query reuse witness.
- A generation session needs to retain one compatible evaluation key across steps. The research runner exports the server key for its evaluator and deletes the temporary client-key directory on exit. Ciphertexts from independently generated sessions cannot be combined in this workflow.
- The context manager must keep up to 16 encrypted embedding rows under that same key. For a sliding window it must retain unpositioned embeddings or replace the old public positions before the next forward pass.
- A fixed public generation budget and encrypted EOS-aware masking are part of the future control flow. The evaluator can use EOS in encrypted operations while following the same public schedule for every prompt.
- The public-trivial context-16 test checks the full circuit schedule. Genuinely private context-16 inference, broader native validation and multi-step ciphertext reuse remain deferred.

## One-hour Stage 7.6 outcome

Level 5 is demonstrated for private short-context inference, including actual encrypted embedding and query reuse. Level 4 is also demonstrated on that scope. This result supports beginning experimental Stage 8 development.

The complete circuit passed the public-trivial context-16 schedule test. Genuinely private context-16 and broader native validation are deferred. No autonomous generation was run and Stage 8 was not started.
