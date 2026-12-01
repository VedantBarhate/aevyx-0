# Encrypted comparison and selection

The Stage 7 lab exercises signed encrypted comparisons and the native maximum/argmax entry points. Each synthetic argmax case encrypts one packed vector. The evaluator computes maximum and indicator ciphertexts without branching on the input scores. The trusted laboratory decrypts the two outputs to measure maximum error, indicator error, and its sum. The probe has a known unique winner in the last slot.

The Aevyx reference independently sorts token IDs 0 through 29 and 31 by decreasing Float64 logit, then by increasing ID. The fixture export includes 31 distinct frozen-model contexts, 10 synthetic vectors, and six stress vectors. It includes natural EOS, Stage 5 low-margin contexts, and Stage 6 growth and sliding contexts. Synthetic cases cover BOS-highest inputs, exact ties, near ties, negative logits, and large magnitude.

A vocabulary selector needs a verified ciphertext-domain BOS mask. A fixed sentinel only works under an explicit input bound and must preserve signed switching range. An index bias for ties would change the result for legitimate margins below the bias and needs its own tolerance policy. The encrypted one-hot slot at ID 31 could represent EOS and a public linear embedding projection could map the indicator to width eight. Both need verification using the actual output level and scale. The generated fixture manifest is a trusted plaintext research artifact.

See the [Stage 7.1 selector analysis](selection_recovery.md) for the follow-up experiments.
