# Encrypted equivalence protocol

The trusted preparation command verifies the selected checkpoint hash, exports separate Float64 NumPy archives, and checks the independent NumPy graph against Float64 PyTorch. It then checks the derived NumPy graph against the original NumPy graph at absolute and relative tolerances of 1e-9. The synthetic inputs cover all 16 lengths. Public validation prefixes supplement the synthetic inputs.

The frozen screening manifest selects deduplicated prefixes with seed 42, stratified by context lengths 1, 4, 8, 12, and 16. It selects up to two natural inputs per length and an unused low-margin input where available. Context length one has only the BOS under this prefix policy. The larger resumable manifest draws more prefixes using the same rule. Both manifests and individual prediction records live under `runs/stage_05/`.

The trusted client compares each decrypted 32-logit vector with the original Float64 reference. Per-request JSON contains MAE, maximum error, RMSE, median and p95, non-finite count, token agreement, and the reference top-two margin. Greedy comparison excludes BOS. A sufficiently separated decision satisfies margin greater than twice the observed maximum error. Observed error applies to the measured request. With 32 logits, p99 is omitted under the Stage 4 error metric's sample policy.

The in-process experiments use a public-only evaluator context in the trusted harness. The separate-process demo and persistent benchmarks execute the same ciphertext graph in the public worker. Intermediate decryption was used only in a trusted diagnostic of the rejected layouts. The final graph and measured predictions decrypt only the returned output.

See the [Stage 5 report](stage_05_report.md) for measured errors, failures, and sample counts.
