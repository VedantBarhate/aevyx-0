# TFHE-rs radix transformer

The experimental backend is isolated at `native/tfhe_backend`. It uses a single signed radix encoding and preserves the existing OpenFHE and TenSEAL backends. TFHE-rs ciphertexts are used only inside their own session.

The intended native forward path follows the frozen Q16 schedule. The final query attends to every key and value in the context. A signed dot is rescaled, normalized, then multiplied by encrypted values. The attention output is projected before the residual. The feed-forward path uses the exact square and rescale prescribed by the frozen polynomial, followed by the residual and vocabulary head. Intermediate rescaling uses the same ties-to-even rule as the independent Python reference.

The independent radix tournament compares signed scores and advances the encrypted original token identity. It excludes BOS structurally and uses strict right-side comparison, preserving the lower token ID on equality. Encrypted equality against each vocabulary ID produces the one-hot vector and its EOS lane. The merged transformer-to-selector prediction requires native verification with the same evaluation key throughout. [Stage 7.5 report](stage_07_5_report.md).
