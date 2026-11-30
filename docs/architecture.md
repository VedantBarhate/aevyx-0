# Planned Aevyx-0 architecture

The decoder-only model is designed to predict one character at a time from a causal context. A 32-symbol character vocabulary keeps both embedding and output matrices small while covering the synthetic corpus. A single block limits the number of operations, simplifies debugging, and keeps CPU experiments accessible on the development laptop.

| Setting | Value |
| --- | --- |
| Vocabulary and context | 32 tokens and 16 positions |
| Embedding, heads, blocks | Width 8, one attention head, one block |
| Feed-forward hidden width | 16 |
| Position encoding | Learned embeddings |
| Block settings | Residual connections and linear biases enabled |
| Weight tying | Disabled |
| Planned training | AdamW, cross-entropy, learning rate 0.001, batch size 32 |
| Runtime defaults | CPU, four threads, seed 42 |

## Planned computation

```text
Q = XWq + bq
K = XWk + bk
V = XWv + bv

S = QKᵀ / sqrt(d)
A = ((S ⊙ M)V) / L

f(x) = x + 0.125x²
```

Here (M) is the public causal mask, (d) is the embedding dimension, and (L) is the context length. The mask zeros scores for future positions. Softmax and LayerNorm are omitted initially because exponentiation, data-dependent division, and inverse square roots would require additional treatment under homomorphic evaluation. The quadratic activation introduces nonlinearity using additions and multiplications at low multiplicative depth.

CKKS is the initial candidate because it supports approximate arithmetic on encoded real-valued vectors. The effect of approximation, noise, rescaling, and ciphertext packing on this model remains a research question.

## Expected trainable parameters

| Component | Count |
| --- | ---: |
| Token embeddings, 32 × 8 | 256 |
| Position embeddings, 16 × 8 | 128 |
| Query, key, value, and attention output projections, 4 × (8 × 8 + 8) | 288 |
| Feed-forward projections, (8 × 16 + 16) + (16 × 8 + 8) | 280 |
| Untied vocabulary head, 8 × 32 + 32 | 288 |
| **Total** | **1,240** |

This is an architectural estimate. Stage 1 only captures the configuration and prepares the data.
