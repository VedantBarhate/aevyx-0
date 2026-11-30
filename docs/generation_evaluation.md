# Plaintext generation evaluation

The suite uses predefined familiar prompts, eight deterministic prefixes from validation sentences, and prompts outside the corpus templates. Each model receives the same prompts. Every sampled setting uses seeds 42, 43, and 44 with a budget of 64 new tokens. Greedy runs once per prompt. The grid uses temperatures 0.5, 0.8, and 1.0, top-k values 3 and 5 at 0.8, and top-p values 0.8 and 0.95 at 0.8. When combining filters, top-k runs first and top-p uses the resulting renormalized distribution. Temperature must be positive.

Generation starts with BOS and stops at EOS or the token budget. BOS cannot be emitted. Each prediction uses the most recent context, with learned positional indices reset from zero. The returned continuation excludes EOS. Sampling is implemented in the plaintext decoding layer.

| Metric | Definition |
| --- | --- |
| EOS rate | Fraction of runs that selected EOS within the budget |
| Punctuation rate | Fraction of generated suffixes ending in period or question mark after removing trailing whitespace |
| Length | Mean number of generated visible characters |
| Known-word ratio | Fraction of lowercase letter runs in suffixes found in the training lexicon, pooled across outputs |
| Repeated characters | Identical adjacent characters divided by all adjacent character pairs, pooled |
| Repeated words | Identical adjacent words divided by all adjacent word pairs, pooled |
| Distinct character n-grams | Unique within-suffix n-grams divided by total occurrences, pooled for n from 1 to 3 |
| Exact continuation | Fraction of validation-prefix cases matching the stored suffix exactly |
| Edit distance | Mean unit-cost character Levenshtein distance for validation-prefix cases |
| Training duplication | Fraction of complete normalized outputs exactly matching a training sentence |

Suffix word fragments count as words under the letter-run rule. Known-word coverage therefore depends on the prefix boundary as well as spelling. A word can be valid while a sentence is incoherent. Validation completions are single references for possibly ambiguous prefixes. Generation metrics and teacher-forced metrics describe different behaviors.

Sampling aggregates pool three completions per prompt. Greedy aggregates use one. Distinct character n-gram ratios depend on the number and lengths of completions.

On the fixed `the sky is` prompt, the order-five count model produced `the sky is dull.`. Aevyx-0 produced `the sky isead the trend the tre tron the the pate sead an a anean the fa f`. Aevyx-Ref produced `the sky is the the shade tand the the shade tand the the shade tand the th`. The conventional model's lower teacher-forced loss accompanied more adjacent-word repetition in greedy generation on this prompt set.

For the original decoder, temperature 0.8 raised EOS termination from 8.33% to 75.00% and reduced known-word coverage from 46.85% to 18.42%. For Aevyx-Ref, the same change reduced adjacent-word repetition from 20.86% to 1.93%, while known-word coverage fell from 68.40% to 45.32%. These measurements describe the decoding trade-off on the fixed grid.

Machine-readable outputs are saved under `runs/stage_03/generation/`. Each file contains every output, seed, prompt group, reference where present, EOS indicator, and aggregate metrics. See the [Stage 3 report](stage_03_report.md) for measured comparisons.

## Measured strategy grid

| Model | Strategy | Known words | Adjacent repeat | EOS | Punctuation | Characters | Exact match | Mean edit distance |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Aevyx-0 | greedy | 46.85% | 7.12% | 8.33% | 0.00% | 61.92 | 0.00% | 46.75 |
| Aevyx-0 | temperature-0.5 | 32.71% | 3.41% | 41.67% | 41.67% | 47.79 | 0.00% | 37.50 |
| Aevyx-0 | temperature-0.8 | 18.42% | 1.01% | 75.00% | 75.00% | 31.82 | 0.00% | 35.08 |
| Aevyx-0 | temperature-1.0 | 15.61% | 0.41% | 88.89% | 88.89% | 22.31 | 0.00% | 21.46 |
| Aevyx-0 | top-k-3 | 35.56% | 3.02% | 45.83% | 47.22% | 47.08 | 0.00% | 34.63 |
| Aevyx-0 | top-k-5 | 31.19% | 2.00% | 58.33% | 58.33% | 40.44 | 0.00% | 36.46 |
| Aevyx-0 | top-p-0.8 | 30.93% | 2.36% | 55.56% | 55.56% | 42.69 | 0.00% | 40.13 |
| Aevyx-0 | top-p-0.95 | 22.40% | 1.83% | 73.61% | 73.61% | 33.78 | 0.00% | 34.42 |
| Aevyx-Ref | greedy | 68.40% | 20.86% | 4.17% | 4.17% | 61.42 | 0.00% | 52.25 |
| Aevyx-Ref | temperature-0.5 | 54.12% | 6.32% | 51.39% | 51.39% | 43.83 | 0.00% | 36.29 |
| Aevyx-Ref | temperature-0.8 | 45.32% | 1.93% | 73.61% | 73.61% | 38.63 | 0.00% | 30.75 |
| Aevyx-Ref | temperature-1.0 | 30.91% | 0.24% | 83.33% | 83.33% | 33.64 | 0.00% | 23.00 |
| Aevyx-Ref | top-k-3 | 52.49% | 5.56% | 55.56% | 55.56% | 40.93 | 0.00% | 33.42 |
| Aevyx-Ref | top-k-5 | 47.74% | 1.57% | 65.28% | 65.28% | 42.81 | 0.00% | 36.63 |
| Aevyx-Ref | top-p-0.8 | 54.81% | 1.71% | 54.17% | 54.17% | 41.21 | 0.00% | 26.46 |
| Aevyx-Ref | top-p-0.95 | 49.58% | 2.28% | 69.44% | 69.44% | 38.17 | 0.00% | 25.92 |
| Aevyx-0R | greedy | 47.31% | 8.71% | 8.33% | 0.00% | 61.92 | 0.00% | 46.75 |
| Aevyx-0R | temperature-0.5 | 33.75% | 2.80% | 44.44% | 44.44% | 45.81 | 0.00% | 39.25 |
| Aevyx-0R | temperature-0.8 | 21.29% | 1.05% | 75.00% | 75.00% | 30.17 | 0.00% | 32.46 |
| Aevyx-0R | temperature-1.0 | 14.47% | 0.83% | 90.28% | 90.28% | 21.96 | 0.00% | 19.08 |
| Aevyx-0R | top-k-3 | 34.99% | 2.92% | 41.67% | 41.67% | 46.29 | 0.00% | 37.92 |
| Aevyx-0R | top-k-5 | 29.86% | 1.01% | 65.28% | 65.28% | 36.94 | 0.00% | 29.71 |
| Aevyx-0R | top-p-0.8 | 30.01% | 2.16% | 55.56% | 58.33% | 43.08 | 0.00% | 38.25 |
| Aevyx-0R | top-p-0.95 | 24.90% | 2.25% | 70.83% | 69.44% | 33.81 | 0.00% | 33.79 |
| N-gram | greedy | 94.55% | 0.00% | 50.00% | 50.00% | 36.63 | 0.00% | 33.00 |
| N-gram | temperature-0.5 | 94.33% | 0.00% | 81.94% | 81.94% | 28.03 | 0.00% | 24.71 |
| N-gram | temperature-0.8 | 93.82% | 0.00% | 87.50% | 87.50% | 25.36 | 0.00% | 23.63 |
| N-gram | temperature-1.0 | 91.07% | 0.00% | 98.61% | 98.61% | 22.72 | 0.00% | 16.83 |
| N-gram | top-k-3 | 95.70% | 0.00% | 70.83% | 75.00% | 32.31 | 0.00% | 30.46 |
| N-gram | top-k-5 | 95.64% | 0.00% | 81.94% | 83.33% | 30.49 | 0.00% | 27.21 |
| N-gram | top-p-0.8 | 96.72% | 0.00% | 75.00% | 75.00% | 31.79 | 0.00% | 29.42 |
| N-gram | top-p-0.95 | 93.73% | 0.00% | 88.89% | 88.89% | 24.97 | 0.00% | 23.79 |

Generation outcomes vary with the decoding policy and seed. Compare these completions with the teacher-forced table in the Stage 3 report. The count model has a strong local-frequency advantage on the synthetic corpus. The neural decoders can still repeat adjacent words or fail to reach EOS.

| Model | Prompt | Actual greedy output |
| --- | --- | --- |
| Aevyx-0 | `the sky is` | `the sky isead the trend the tre tron the the pate sead an a anean the fa f` |
| Aevyx-0 | `the cat` | `the cate seads the the fa fa the farerer the sead the tread the tre tro` |
| Aevyx-0 | `once upon` | `once upon the brorets the tis the trom an an thead the pat torer an an th` |
| Aevyx-Ref | `the sky is` | `the sky is the the shade tand the the shade tand the the shade tand the th` |
| Aevyx-Ref | `the cat` | `the cate.` |
| Aevyx-Ref | `once upon` | `once upon the she the shade tand the the shade tand the the shade tand th` |
| Aevyx-0R | `the sky is` | `the sky isead the trend the tre tron the the pate sead an a anean the fa f` |
| Aevyx-0R | `the cat` | `the cate seads the the fa fa the farerer the sead the tread the tre tro` |
| Aevyx-0R | `once upon` | `once upon the brorets the tis the trom an an thead the pat torer an an th` |
| N-gram | `the sky is` | `the sky is dull.` |
| N-gram | `the cat` | `the cat walks home.` |
| N-gram | `once upon` | `once upony reads a story in the brother sets the brother sets the brother` |

The table reproduces the saved greedy text verbatim. All other outputs and the complete metrics, including distinct n-grams and training-sentence duplication, are in the JSON artifacts.
