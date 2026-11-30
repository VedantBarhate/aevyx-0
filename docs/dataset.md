# Aevyx-Corpus-0

Version 1 contains 5,000 unique synthetic English sentences. The generator expands curated template groups for animals, nature, people, household objects, colors, locations, food, and short story sequences. Each group restricts nouns, actions, objects, or modifiers to compatible roles. Subjects are singular and verbs are inflected for agreement. Additional exclusions prevent self-referential object placement and restrict weather combinations. A small set of hand-authored examples also enters the candidate pool. Sorted unique candidates are sampled without replacement using seed 42. Generation fails when the request exceeds the candidate pool.

Preparation normalizes each line, drops empty and repeated normalized sentences, and rejects unsupported characters with file and line information. It validates the cleaned sentence count before writing. Categories are shuffled independently and assigned proportionally subject to exact split quotas. The final split order is shuffled. The split files are UTF-8 with LF line endings.

The metadata records corpus name and version, seed, per-file SHA-256 checksums, configured split ratios, duplicate and blank-line counts, character distributions, vocabulary usage, and category and template counts. Character counts exclude line breaks and sequence markers.

## Tokenization and windows

IDs 0–25 represent lowercase ASCII letters. IDs 26–29 are space, period, comma, and question mark. IDs 30 and 31 represent BOS and EOS. The tokenizer lowercases ASCII letters, collapses runs of ASCII whitespace to a single space, and trims spaces at each end. Unsupported characters, including punctuation outside the vocabulary and non-ASCII whitespace, cause an explicit error. Optional visible boundary labels in decoded output are for display.

Each split has its own stream of BOS-marked and EOS-marked sentences. At stride 1, each full 17-token window yields a 16-token input and the corresponding target shifted by one token. A window may span an EOS/BOS boundary within its split. Windows stay within a single split and use no padding. Returned tensors are CPU `torch.long` and can be batched with PyTorch DataLoader.

## Limitations

The generator uses a small vocabulary, recurring grammatical forms, and familiar settings. Category balancing preserves representation across splits. Evaluating on these splits measures held-out sentence combinations drawn from familiar templates. Evaluating unseen grammar requires a different split or corpus. Adjacent windows within a split can share most of their tokens.
