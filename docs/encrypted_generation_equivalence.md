# Encrypted generation equivalence

The frozen public manifest records an empty prompt, a short prompt, a growth-to-sliding transition, a full window, a natural EOS, and a low-margin decision. The independent EOS search used validation examples in file order and accepted the first prefix whose Float64 eligible argmax was ID 31. The low-margin fixture came from the Stage 5 screening manifest. The CLI uses decrypted logits for every token decision, including when local reference verification is enabled.

## Local and independent comparisons

- **Local** compares each decrypted 32-logit vector against the original Float64 decoder evaluated on the exact context used by that request. BOS is excluded from both greedy selections. The numerical comparison includes all logits. Each record includes the reference top-two eligible margin and whether that margin exceeds twice the maximum absolute logit error. Under that inequality, bounded error cannot reverse the leading pair.
- **Independent trajectory** starts a second client state from the same prompt, runs the original Float64 decoder on its own history and stops under the same EOS and budget policies. Comparisons use the generated IDs including EOS. Token and visible-text edit distance, first divergence, common-prefix length, and EOS and stop agreement describe trajectory changes. Agreement of the first local prediction alone says little about later history after a divergence.

The archived NumPy Float64 greedy trajectories were cross-checked against the existing Stage 3 PyTorch Float64 generator. Stage 6 uses the original NumPy reference for CKKS logit comparison. Seeded sampling is available on the client. The public acceptance fixtures use greedy decisions.

## Measured public trajectories

| Fixture | Budget | Tokens | Float64 continuation | Encrypted continuation | Exact | Local | First difference | EOS agreement | Stop | Max error | Warm s |
| --- | ---: | ---: | --- | --- | --- | --- | --- | --- | --- | ---: | ---: |
| empty | 3 | 3 | `'the'` | `'the'` | Yes | 3/3 | None | Yes | max_tokens | 0.000401 | 34.95 |
| cat | 3 | 3 | `'e s'` | `'e s'` | Yes | 3/3 | None | Yes | max_tokens | 0.000361 | 109.84 |
| slide | 4 | 4 | `' an '` | `' an '` | Yes | 4/4 | None | Yes | max_tokens | 0.000187 | 246.96 |
| full | 5 | 5 | `'ts th'` | `'ts th'` | Yes | 5/5 | None | Yes | max_tokens | 0.000856 | 309.31 |
| eos | 3 | 1 | `''` | `''` | Yes | 1/1 | None | Yes | eos | 0.000975 | 58.93 |
| low-margin | 1 | 1 | `'o'` | `'o'` | Yes | 1/1 | None | Yes | max_tokens | 0.000236 | 45.86 |
| a-dog | 4 | 4 | `'e la'` | `'e la'` | Yes | 4/4 | None | Yes | max_tokens | 0.00036 | 126.69 |

The natural EOS prompt was `'the boy leaves the park and takes the long way home.'`. It selected ID 31 and printed no new character. The sliding case used contexts 15, 16, 16, 16. The full-window case began at 16.

Across 21 comparisons (672 logits), mean absolute error was 7.62e-05 and maximum absolute error was 0.000975. All local decisions and all 7 independent trajectories agreed. Each trajectory had zero token and text edit distance. No logits were non-finite. The low-margin decision had a reference margin of 0.00423639. These measurements describe a small set of public fixtures and two independent key sessions. They do not establish population-level reliability.
