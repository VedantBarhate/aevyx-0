# Aevyx-0 architecture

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

## Implemented computation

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

Model inspection verifies this count and reports 4,960 bytes of raw Float32 parameters. The lower-triangular mask is a non-trainable buffer.

## Tensor interfaces and scaling

For batch size B and sequence length T from 1 through 16, token IDs have shape `[B, T]`. The learned token and positional embeddings are added to form `[B, T, 8]`. Q, K and V share that shape. Scores have shape `[B, T, T]`, and the binary lower-triangular mask gives future positions zero contribution. Both public divisors are fixed from the configuration. The score divisor is sqrt(8), and the aggregation divisor is the maximum context length of 16, including for short inputs.

The attention output projection and first residual yield H with shape `[B, T, 8]`. The biased expansion yields `[B, T, 16]`, followed by the experimental quadratic `x + 0.125 * x * x` and a biased contraction. The second residual yields `[B, T, 8]`, and the untied output head yields raw logits of shape `[B, T, 32]`. The quadratic coefficients were specified independently of GELU.

```text
H = X + (AWo + bo)
Z = HW1 + b1
Y = H + f(Z)W2 + b2
logits = YWhead + bhead
```

`forward_embeddings` accepts combined embeddings without token IDs and defines the boundary for future encrypted inference experiments. `forward_last_embeddings` computes one final query against all keys and values, then applies the residuals, feed-forward layers, and output head at that position. It returns `[B, 32]`. The one-block design makes this possible because the keys and values come directly from embeddings. A deeper model would require revisiting the shortcut. Tests compare both paths at every sequence length with absolute and relative tolerances of 1e-5 for Float32.

Token and positional weights are initialized from a zero-mean normal distribution with standard deviation 0.1. The linear layers use Xavier uniform initialization with gain 1 and zero biases. The default seed is 42. Measured Float32 ranges inform future precision experiments, while FHE feasibility still requires an encrypted implementation and evaluation.

## Plaintext research variants

Aevyx-Ref replaces the aggregation with row-wise softmax over causal scores followed by multiplication by V. It applies LayerNorm before attention and before the feed-forward sublayer, which uses GELU. The two normalization layers add 32 parameters for a total of 1,272. The single-factor ablations independently enable softmax attention, GELU, or the normalization layers. The Aevyx-0R training penalty observes intermediate tensors and adds a threshold penalty during optimization. Its checkpoint uses the original 1,240-parameter inference architecture.
