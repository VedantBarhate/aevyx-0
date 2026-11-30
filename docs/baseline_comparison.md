# Baseline comparison protocol

Aevyx-Ref is a conventional one-block decoder with explicit causal softmax attention, GELU, and two pre-activation LayerNorm modules. Those norms add 32 trainable parameters, bringing the total to 1,272. Shared embedding and linear parameters use the same initialization as Aevyx-0 under the same seed. Both models use width 8, feed-forward width 16, context 16, the same tokenizer and splits, batch size 32, and the original AdamW settings. Aevyx-Ref provides a plaintext reference for model quality.

The architecture ablations compare the original, softmax alone, GELU alone, LayerNorm alone, and the combined conventional baseline at epoch three. The original and combined baselines supply the corresponding epoch-three measurements from their full runs. The intermediate ablations are trained over the same training split for three epochs.

The character n-gram search fits counts on the training stream, with explicit BOS and EOS boundaries between sentences. It uses additive smoothing at the longest observed context suffix and backs off to shorter suffixes for unseen contexts. Validation uses exactly the same window targets as transformer validation and only the context available at each position. Statistical storage is measured from the JSON count model.

The frozen settings are in `configs/stage_03.yaml`. The original held-out test results are already known from Stage 2, so Stage 3 comparisons and candidate selection use validation exclusively. See the [Stage 3 report](stage_03_report.md) for the measured tables.

## Selected count model

Order five with additive smoothing 0.01 gave validation cross-entropy 0.576908, perplexity 1.7805, accuracy 78.25%, and 0.8323 bits per token on all 297,728 targets. The exported JSON count table occupies 1,298,335 bytes. Repeated words and templates make local suffix frequencies especially informative on this corpus.

## Matched neural comparison

Aevyx-Ref completed 10 epochs with fixed-budget validation loss 1.4184 and best loss 1.4184 at epoch 10. The original completed ten epochs at 1.6054.
At epoch three, the isolated validation losses were softmax 1.5793, GELU 1.7134, LayerNorm 1.6663. The combined baseline reached 1.5165 at the same budget.
The selected range run used the original inference graph and reached validation loss 1.6055 at epoch 10.
The checkpoint selected for Stage 4 is **Aevyx-0R**. The research baseline comparison is evaluated on shared synthetic templates.
