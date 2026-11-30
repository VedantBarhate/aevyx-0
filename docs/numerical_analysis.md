# Plaintext numerical analysis

The original checkpoint was characterized before alternative training. The frozen protocol samples every 32nd validation batch in file order at context 16 and at a four-token suffix. Full-context diagnostics include all query positions in each batch. Short-context diagnostics use the final query. Percentiles and extrema are exact within each sample. Model weights are summarized over every parameter value. The sample represents the specified validation ordering and provides no theoretical magnitude bound.

Attention diagnostics record the final query's raw scores, masked scores, and aggregation. For each relative lag, contribution size is the Euclidean norm of its scaled value vector before summation. The means omit cancellation between signed vectors. Polynomial scores can be negative. Entropy is reported for normalized softmax weights. In the conventional score summaries, blocked positions use zero placeholders. The softmax calculation masks those positions with negative infinity.

Logit margin is the largest selectable logit minus the second largest after excluding BOS and retaining EOS. Margins use all validation window targets and report near ties as gaps below 0.001. If every logit error is bounded by epsilon, a gap strictly greater than twice epsilon is sufficient to preserve the top token. The perturbation experiment adds independent uniform noise on the interval from negative epsilon to positive epsilon at each predefined scale. Seed 42 makes the simulated agreement measurements reproducible. The experiment supplies no bound on encrypted arithmetic error.

The Float64 comparison converts the same weights to double precision and compares the first diagnostic batch at lengths 16 and 4. It provides a plaintext reference for numerical investigation.

Aevyx-0R penalizes the mean of squared relative threshold excess across four tensors during training. Targets were frozen before training at 6 for feed-forward pre-activation, 8 for polynomial output, 12 for the feed-forward residual, and 24 for logits. Validation uses cross-entropy only. The principal activation gate is absolute-logit p99.9 across the fixed validation sample. The protocol explicitly checks validation loss, margin p5, finite activations, and greedy generation. See the [Stage 3 report](stage_03_report.md) for measured outcomes.

## Original checkpoint

On 19 validation batches, the original fixed-context absolute-logit p95, p99, and p99.9 were 27.6975, 56.9554, and 98.5756. The observed absolute maximum was 195.7068. There were no non-finite sampled logits. The first-batch maximum absolute Float32 difference from Float64 was 1.478e-5 with full context and 6.546e-6 with a four-token suffix.

Across all 297,728 validation targets, the median selectable margin was 0.7893 and p5 was 0.0462. A gap below 0.001 occurred on 0.117% of targets. Simulated greedy agreement was 99.961% at epsilon 0.001 and 96.410% at epsilon 0.1.

Among the six context settings, 12 tokens gave the best final-target loss at 1.5502, narrowly ahead of eight tokens at 1.5510. Context lengths 1 and 16 gave 1.9446 and 1.6398. Shortening the context reassigns learned positions, so the evaluation changes both the available history and where those tokens appear. It does not establish that training with a shorter or longer context would produce the same result.

## Comparative ranges and simulated sensitivity

| Tensor | Original p99.9 | Original max | 0R p99.9 | 0R max |
| --- | --- | --- | --- | --- |
| token_embeddings | 2.8334 | 2.8334 | 2.7992 | 2.7992 |
| positional_embeddings | 0.5013 | 0.5013 | 0.5012 | 0.5012 |
| combined_embeddings | 2.7996 | 2.8540 | 2.7655 | 2.8210 |
| query | 3.2774 | 3.6016 | 3.1913 | 3.5869 |
| key | 3.9490 | 3.9490 | 3.9489 | 3.9489 |
| value | 4.4033 | 4.8674 | 4.3840 | 4.8471 |
| attention_scores | 9.2408 | 10.8041 | 9.2319 | 10.7969 |
| masked_attention_scores | 7.0936 | 8.3345 | 7.0811 | 8.3716 |
| attention_aggregation | 0.8625 | 1.2656 | 0.8602 | 1.2373 |
| attention_projection | 1.8416 | 2.7110 | 1.8403 | 2.6698 |
| attention_weights | 0.4434 | 0.5209 | 0.4426 | 0.5232 |
| attention_residual | 2.5634 | 3.3338 | 2.5434 | 3.1446 |
| feed_forward_pre_activation | 9.1591 | 11.6515 | 8.6559 | 11.4341 |
| polynomial_activation | 19.4782 | 23.6988 | 17.7279 | 21.1028 |
| feed_forward_residual | 29.1661 | 35.1876 | 27.2895 | 34.4475 |
| logits | 98.5756 | 195.7068 | 68.8195 | 108.8662 |

The maxima are observations over the fixed sample. Short-context distributions, threshold exceedance, per-weight statistics, and exact score vectors are included in the respective numerical JSON files.

| Model | Minimum | p1 | p5 | p10 | p25 | p50 | p75 | p95 | p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Aevyx-0 | 1.049e-5 | 0.0108 | 0.0462 | 0.0997 | 0.2832 | 0.7893 | 1.9816 | 6.4491 | 13.9908 |
| Aevyx-Ref | 5.722e-6 | 0.0094 | 0.0643 | 0.1367 | 0.3610 | 0.9594 | 2.4768 | 6.6198 | 11.1323 |
| Aevyx-0R | 1.431e-6 | 0.0095 | 0.0455 | 0.0995 | 0.2831 | 0.7877 | 1.9593 | 5.7607 | 10.9531 |
| N-gram | 0.000e+0 | 0.0000 | 0.0685 | 0.1046 | 0.6135 | 7.6967 | 9.4336 | 12.7827 | 12.8914 |

| Model | <0.0001 | <0.001 | <0.01 | <0.1 | <1.0 |
| --- | --- | --- | --- | --- | --- |
| Aevyx-0 | 0.01% | 0.12% | 0.93% | 10.02% | 58.24% |
| Aevyx-Ref | 0.01% | 0.07% | 1.26% | 7.30% | 51.31% |
| Aevyx-0R | 0.01% | 0.10% | 1.03% | 10.20% | 58.34% |
| N-gram | 3.05% | 3.05% | 3.07% | 6.34% | 31.08% |

| Model | ε=0.0001 | ε=0.001 | ε=0.01 | ε=0.1 | ε=1.0 |
| --- | --- | --- | --- | --- | --- |
| Aevyx-0 | 100.00% | 99.96% | 99.68% | 96.41% | 72.75% |
| Aevyx-Ref | 99.99% | 99.98% | 99.66% | 97.34% | 76.55% |
| Aevyx-0R | 100.00% | 99.97% | 99.61% | 96.41% | 72.72% |
| N-gram | 97.22% | 97.22% | 97.21% | 95.68% | 83.96% |

The perturbation table reports empirical greedy agreement under independently sampled bounded uniform noise. The JSON files additionally record the fraction covered by the sufficient gap condition at each scale.

| Model | Positive scores | Negative scores | Lag 0 contribution | Lag 4 contribution | Lag 15 contribution | Softmax entropy (nats) |
| --- | --- | --- | --- | --- | --- | --- |
| Aevyx-0 | 44.73% | 55.27% | 0.1851 | 0.1478 | 0.0931 | N/A |
| Aevyx-Ref | 65.74% | 34.26% | 1.9705 | 0.0903 | 0.0003 | 0.9434 |
| Aevyx-0R | 44.58% | 55.42% | 0.1861 | 0.1472 | 0.0928 | N/A |

Contribution values are mean L2 norms before value summation. Both signed polynomial variants and the conventional baseline report raw score sign fractions. Entropy applies only to the conventional normalized weights.
