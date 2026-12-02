# Model card — Aevyx-0R and Aevyx-0I

Aevyx-0R is the frozen Stage 3 range-regularized checkpoint, with a 1,240-parameter one-block, one-head decoder, 32-character-token vocabulary, context 16, width 8 and feed-forward width 16. Aevyx-0I is the frozen Q16 representation of that checkpoint. Both use learned token and position embeddings, residuals, unnormalized causal attention and a quadratic activation. [Version and hashes](REPRODUCIBILITY.md).

The model learned next-character prediction on Aevyx-Corpus-0 with a training-only range penalty. Historical validation measured perplexity 4.9802 and token accuracy 49.67%. The controlled corpus shares structural templates across splits and the test split had previously been examined. It covers a restricted character set and synthetic sentence patterns. Generation can repeat, stop abruptly, produce malformed fragments and miss EOS. [Evaluation](AEVYX_Research_Report.md).

Intended use is reproducing cryptographic model arithmetic, comparing error and resource costs, and testing local research protocols. General-purpose conversation, consequential decisions and production deployment are outside the intended use. Native latency and large evaluation keys can exceed ordinary interactive budgets. Public-trivial diagnostics expose their input values by design. Cryptographic feasibility does not establish natural-language utility or system security.

Private CKKS is client-assisted. Private native TFHE integration is verified for one short-context token plus a query reuse witness. Autonomous multi-token verification presently covers public-trivial ciphertexts. [Verification matrix](../results/stage_10/verification_coverage.csv).
