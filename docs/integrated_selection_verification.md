# Integrated selection verification

The Boolean model and existing tournament share one word encoding. The plaintext word-circuit trial feeds the model's actual word outputs directly into the tournament without re-encoding. Original token IDs start in ascending order, BOS 30 is excluded structurally, and ties retain the lower eligible ID. EOS 31 remains eligible.

Stage 7.3 independently verified encrypted one-hot and EOS output from directly encrypted integer scores in a public-only evaluator. Stage 7.4 verified an isolated frozen query lane with a public-only evaluator. A complete encrypted model output has yet to reach the selector. There is no native integrated selected token, one-hot output, EOS output or complete inference resource measurement. A public-only transformer deployment, embedding projection and renewal between generated tokens require separate evidence. [Stage 7.4 report](stage_07_4_report.md).

Stage 7.5 verified an independent public-only frozen query projection in TFHE-rs. No end-to-end TFHE-rs transformer-to-selector prediction has been demonstrated. [Stage 7.5 report](stage_07_5_report.md).

Stage 7.6 connects the encrypted transformer logits, existing tournament and encrypted embedding lookup in one TFHE-rs evaluation context. Short and full shapes passed the public-trivial schedule tests. The capped private short-context run completed query and key projections and stopped during value projection, leaving the private integrated selector and embedding bridge unverified. [Stage 7.6 report](stage_07_6_report.md).
