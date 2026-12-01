# Aevyx-0I integer transformer

The frozen Aevyx-0R checkpoint remains the model identity. Aevyx-0I uses a versioned JSON archive of quantized public model tensors. The export records the original checkpoint and Float64 bundle fingerprints, tensor shapes, normalization constants and fixed-point format. The archive identity is checked before native evaluation. No retraining or weight changes were made.

The independent integer reference uses Python integers and rational nearest-even rounding. The Boolean implementation consumes signed two's-complement words, least significant bit first. The encryption-side model accepts precomputed encrypted prompt embeddings. The evaluator graph computes the final query, all keys and values, causal weighted attention, both residuals, the polynomial feed-forward activation and the entire output head. Reuse of the Stage 7.3 tournament happens at the proven output width, so selecting from actual circuit output requires no score conversion.

Public coefficients use non-adjacent signed digits. A digit is a shifted word or its negative, and public zero and one operations are folded. Encrypted multiplication gives the sign bit a negative weight. Squaring combines symmetric cross products and treats sign-bit cross products separately. Nearest-even rescaling handles negatives using the arithmetic floor quotient, the half bit and the sticky remainder. Bias is added after affine rounding.

The full graph has plaintext word-circuit verification and a symbolic native gate count. Native tests cover bounded components. [Stage 7.4 report](stage_07_4_report.md).
