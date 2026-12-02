# Research limitations

- The corpus is synthetic and template-sharing. Historical test results are reused development evidence. Model scores and sequence quality cannot be generalized to natural-language use.
- The strongest private TFHE circuit evidence is one BOS-only fixture with exact Q16 logits, encrypted selection, embedding and a next-query witness. It does not establish private context-16 or a second complete private step.
- Autonomous EOS, context growth and sliding behavior are verified with public-trivial inputs. The trusted two-token reference is `th`, IDs 19 and 7.
- Approximate CKKS logits agree with Float64 on the measured fixtures. CKKS still needs the trusted client between tokens, and near ties are sensitive to numerical error.
- Full-context radix and Boolean times are projections from component data. Peak memory metrics mix distinct measurement scopes, and backend workloads are unequal.
- The application is local research infrastructure. Host access, side channels, corrupted native payloads, malicious evaluation and multi-tenant operation remain outside the tested assurances.
- The repository contains compact records. Full checkpoint, toolchain and native archives must be supplied separately for historical reproduction.

[Deferred validation](DEFERRED_VALIDATION.md) and [security assumptions](SECURITY.md).
