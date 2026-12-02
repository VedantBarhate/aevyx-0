# AEVYX — An Experimental Encryption-Native Autoregressive Transformer Architecture

## Abstract

Aevyx-0 studies whether a small decoder can evaluate private embeddings, select a token, and reuse the selected token inside an encrypted model. Native approximate CKKS inference supports client-assisted generation. A separate native Q16 TFHE-rs experiment verified private end-to-end inference and selection on one BOS-only fixture, with all 32 integer logits exact and a subsequent encrypted query as a reuse witness. The implemented autonomous loop has public-trivial multi-step evidence. Genuine private multi-token execution and private context-16 TFHE-rs evaluation remain deferred.

## Introduction, problem and objectives

The goal is to keep prompts, token identities and intermediate model values private from an evaluation service throughout autoregressive generation. The computation must occur on ciphertexts. Encrypting transport or encrypting the result of a plaintext model would leave the evaluator with access to the input or computation. CKKS client-assisted decoding protects the evaluation boundary while retaining trusted-client participation at each token.

| Question | Outcome | Strongest evidence |
| --- | --- | --- |
| RQ1. Encryption-compatible design | Demonstrated | Polynomial decoder with both native CKKS and radix evaluation |
| RQ2. Accurate encrypted logits | Demonstrated within a limited scope | Stage 6 evaluation and 32 exact Stage 7.6 Q16 logits |
| RQ3. Full-vocabulary selection | Demonstrated within a limited scope | Exact 31-candidate native tournament and public-only reconstruction |
| RQ4. Encrypted embedding lookup | Demonstrated within a limited scope | One private selected-token embedding |
| RQ5. Subsequent encrypted arithmetic | Demonstrated within a limited scope | Genuine next-query reuse witness |
| RQ6. Autonomous circuit | Implemented but not privately verified | Public-trivial generation of one through three tokens with EOS and sliding checks |
| RQ7. Genuine private multi-token execution | Not demonstrated | The trusted reference is available and the run remains deferred |
| RQ8. Accuracy and cost trade-offs | Demonstrated within a limited scope | Archived workload-specific measurements and separate projections |
| RQ9. Reproducible application | Demonstrated within a limited scope | Authenticated local API and trusted CLI with native CKKS and public-trivial TFHE transport |

## Background and threat model

CKKS supports approximate packed arithmetic with rescaling. FHEW and TFHE support discrete operations and bootstrapping. OpenFHE exposes CKKS-to-FHEW switching, while TFHE-rs exposes signed radix arithmetic and programmable bootstrapping. Aevyx contributes the polynomial model, its evaluation schedules, encrypted selection and embedding integration, and the experimental application. The underlying schemes and implementations come from the cited libraries.

The model and its weights are public. The client owns private keys. The honest-but-curious evaluator sees public evaluation keys, ciphertexts, context length, public step budget, schedule, sizes and runtime. Protection against dishonest execution and comprehensive timing resistance remain outside the demonstrated scope. [Security source review](SECURITY.md).

## Frozen model and mathematical design

Aevyx-0R is a one-block decoder-only character transformer with vocabulary 32, context 16, model width 8, one head and feed-forward width 16. Aevyx-0I represents the frozen network in signed Q16. The parameter breakdown is 256 token embeddings, 128 learned positions, 288 attention projection parameters, 280 feed-forward parameters and 288 untied vocabulary-head parameters. This gives 1,240 parameters or 4,960 raw Float32 bytes.

Use row vectors and write X as the positioned embedding matrix of shape L × 8. Weight matrices are oriented input × output below. PyTorch stores linear weights transposed relative to this notation.

```text
q = X[-1] Wq + bq                   K = X Wk + bk, V = X Wv + bv
s = K qᵀ / sqrt(8)                  a = sᵀ V / 16
h = X[-1] + a Wo + bo
z = h W1 + b1                       f = z + z²/8
y = h + f W2 + b2                    logits = y Whead + bhead
```

The final query can attend to every available row because it is at the causal boundary. In a single block, those keys and values are derived directly from embeddings, so earlier query outputs are unnecessary for final-position evaluation. The fixed width score scaling and denominator 16 retain the trained operation at all prefix lengths. They require no private normalization or division by an encrypted value. Unnormalized attention permits signed weights and gives up the magnitude control of softmax. The quadratic activation avoids a general nonlinear approximation, but permits large activations and constrains expressiveness. Both residuals are retained. LayerNorm and inference softmax are absent. Argmax operates on score ordering.

With S = 65,536, Q16 codes use signed nearest-even rounding. Each affine stage accumulates products at full width, rounds the dot by S once, and adds the Q16 bias. Attention rounds each query-key dot by S, multiplies by the quantized inverse square-root constant and rounds by S again. Weighted value sums round by 16S. The activation rounds the square by 8S and then adds the signed input. Residual and positional additions are same-scale additions. The output projection follows the affine rule. Conservative interval propagation selects signed widths before narrowing. Sampled maxima describe a workload, while interval bounds enclose the analyzed domain. [Architecture](architecture.md) and [Q16 schedule](integer_transformer.md).

## Dataset, training and plaintext evidence

Aevyx-Corpus-0 was generated with seed 42 using controlled templates. It contains 5,000 unique sentences, 176,052 text characters and eight categories. Train, validation and test contain 4,000, 500 and 500 sentences and 148,820, 18,608 and 18,576 full windows. Exact split overlap was zero. The character inventory uses lowercase letters, space and punctuation with BOS 30 and EOS 31. The tokenizer normalizes supported text, and training uses shifted 16-token windows. Seeded regeneration was byte-for-byte reproducible. Shared templates and a previously examined test split limit generalization claims. [Dataset](dataset.md) and [Stage 1 evidence](stage_01_report.md).

Aevyx-0 was trained with next-character cross-entropy. Stage 3 evaluated all principal comparisons on the historical validation protocol. Aevyx-0R reached 1.6055 nats, perplexity 4.9802 and 49.67% token accuracy, effectively matching Aevyx-0. Aevyx-Ref reached 1.4184 nats and 55.70%. The order-5 count model reached 0.5769 nats and 78.25%. Short, recurring character patterns reward the n-gram's memorization. Aevyx-0R had only 47.31% known words and 8.33% EOS incidence in the historical generation evaluation. Sampled outputs included repetition, fragments and abrupt stops. [Comparable measured data](../results/stage_10/model_evaluation.csv) and [generation evaluation](generation_evaluation.md).

The original Aevyx-0 test score from Stage 2 was 1.598950 nats, perplexity 4.9478, 49.87% accuracy and 2.3068 bits per token over 297,216 targets. This previously examined test result is separate from the Stage 3 comparison over validation. [Stage 2 test record](stage_02_report.md).

Training-only range regularization selected strength 0.01. The matched full-budget comparison reduced sampled activation maximum from 35.1876 to 34.4475, absolute logit maximum from 195.7068 to 108.8662 and absolute-logit p99.9 from 98.5756 to 68.8195. Accuracy changed from 49.66% to 49.67%. The penalty is absent from inference. Conservative overflow analysis remains necessary despite the reduced empirical extremes. [Stage 3](stage_03_report.md) and [integer bounds](integer_arithmetic_bounds.md).

## CKKS encrypted inference

The deployed extended-precision TenSEAL profile uses degree 16,384, two 60-bit outer primes, eight 39-bit inner primes and scale 2³⁹. The evaluator restores asymmetric public, rotation and relinearization material, never the client secret. Positions and embedding rows are prepared on the client. The graph packs repeated lanes, reuses the single last-position query and folds public normalizations and the final affine projections while preserving the Float64 reference. A typical input starts at chain index 8 and the final ciphertext reaches index 0. [CKKS graph](encrypted_architecture.md) and [Stage 6 trace](stage_06_report.md).

Stage 6 returned 21/21 reference winners over seven prompts with MAE 0.0000762 and maximum error 0.000975. The client decrypts final logits, chooses the next eligible token and encrypts the re-positioned window under the persistent public session. Context-1 native evaluation averaged 7.92 s for one request. Context-16 averaged 60.08 s over nine requests. Stage 5 serialized about 510 MB of public material and sampled 5.52 GiB combined peak working set. These numerical errors measure agreement with the model, independently of the model's predictive quality. [Stage 5](stage_05_report.md) and [Stage 6 benchmarks](encrypted_generation_benchmarks.md).

Stage 4 measured primitive depth and packing before the full decoder. Its degree-16,384 higher-precision profile supported seven target-compliant square steps, with a 396.4 MiB public archive. Stage 5 extended the chain for the full graph and achieved 16/16 matching predictions on 12 unique validation prefixes, including three low-margin inputs. The aggregate MAE was 0.00005551 and maximum error 0.0004572. [Stage 4 primitives](stage_04_report.md) and [Stage 5 fixture coverage](stage_05_report.md).

## Encrypted comparison and negative findings

Stages 7.0–7.2 explored signed scheme switching, packed pairwise dominance, tournament composition, a rank-count approach and max/one-hot reconstruction. Small margins and ties were sensitive to approximate sign and output reconstruction. Large switching archives and memory guards limited wider native trials. Conversion at scale 1024 matched the trusted diagnostic winner on 31 natural score vectors, but scale 65,536 wrapped some probed values. Encrypted decomposition encountered carry discrepancies and a digit-to-bit lookup modulus constraint. The end-to-end CKKS-to-integer integration remains unverified. [Stage 7.1](stage_07_1_report.md), [Stage 7.2](stage_07_2_report.md) and [Stage 7.3](stage_07_3_report.md).

The Stage 7.0 32-slot argmax attempt consumed 288.05 s and peaked at 6.42 GiB, then failed verified decryption. A later public CKKS comparison archive occupied about 5.66 GB. Both outcomes explain the move toward exact discrete selection. [Stage 7 negative result](stage_07_report.md) and [public archive comparison](integer_selection_benchmarks.md).

## Integer selection and fixed-point representation

The OpenFHE Boolean selector uses two's-complement words and stable lower-ID tie breaking, excludes BOS structurally and admits EOS. The public-only evaluator processed 31 directly encrypted scores. It returned the encrypted ID, score and exact one-hot output, with EOS sharing lane 31. The native circuit took 263.44 s and peaked near 0.94 GiB. Its 915,010,125-byte bootstrap key dominated the upload. The full-width native sample covered two fixtures. All 47 archived selection cases had plaintext analysis. [Selection benchmarks](integer_selection_benchmarks.md).

The Boolean Q16 transformer established an independent reference, public weight archive, width proof, native arithmetic components and a complete simulated forward-plus-selector schedule. On 31 natural fixtures, Q8, Q12, Q16 and Q20 matched 29, 31, 31 and 31 winners. Their worst absolute errors were 0.491161, 0.0380091, 0.00247603 and 0.000117523. Q16 was the lowest tested precision meeting the 0.01 maximum error target on this corpus. The conservative 42.01-hour full-context Boolean forward estimate made the complete native path impractical here. [Stage 7.4](stage_07_4_report.md).

## TFHE-rs radix execution and private integration

The CPU implementation uses Rust 1.90.0 and TFHE-rs 1.4.3 with pinned secure parameters, signed radix integers, public scalar products, private ciphertext multiplication, batched accumulation and mixed-width nearest-even rescaling. Stage 7.5 restored a 30,146,955-byte compressed server key and verified all eight projected query coordinates in 328.03 s. An eight-thread arithmetic probe measured private multiplication at 15.17 s, versus 61.51 s at one thread. Stage 7.6 used the mixed eight-thread profile and verified a private BOS-only input in 3,113.89 s end to end, with 240.24 MiB peak sampled RSS and no intermediate decryption. It returned ID 19, the exact one-hot and EOS flag, selected-token embedding with position and a compatible encrypted next query. All 32 logits matched Q16. Float64 MAE was 0.00005317, maximum error 0.00017976. [Stage 7.5](stage_07_5_report.md), [Stage 7.6](stage_07_6_report.md) and [integrated evidence](final_integrated_inference.md).

## Autonomous generation architecture

One trusted setup encrypts token-only rows and keeps one client key. The public evaluator uses one server-key session, adds positions, evaluates, selects, gathers the next token embedding and updates the window without reading the selected token. A sliding window drops the oldest row and reassigns positions. The encrypted finished state masks post-EOS slots while the public budget remains fixed. The trusted client decodes the final token sequence and validity flags.

| Evidence category | Result |
| --- | --- |
| A. Plaintext reference | Trusted BOS-only trajectory IDs 19 and 7, “th” |
| B. Public-trivial circuit | One, two and three steps, with separate tie, EOS and slide checks |
| C. Independent public-only archive | Exact two-step public-trivial round trip |
| D. Genuine private integrated inference | One Stage 7.6 token and subsequent query witness |
| E. Genuine private autonomous multi-token generation | Deferred |

[Stage 8](stage_08_report.md) and [encrypted context management](encrypted_context_management.md).

## Client/server deployment

FastAPI uses authenticated loopback HTTP, owner-bound sessions, bounded binary payloads, one native job at a time, result polling, cancellation, TTL and scratch cleanup. The trusted CLI retains the key and plaintext. Stage 9 CKKS recovered IDs 19 and 7, maximum Float64 error 0.000339. Its two jobs took 8.81 and 11.50 s with 21–28 ms HTTP submission or retrieval. TFHE's public-trivial diagnostic took 36.26 s natively and 42.44 s as a server job, with one key restore and no intermediate client calls or decryptions. Its exact encrypted output covers both positions. The official interface is the CLI. [Deployment](local_deployment.md) and [measured loopback record](stage_09_loopback_evidence.json).

## Methodology, numerical accuracy and performance

Each result retains its reference, sample and workload scope. The historical empirical thresholds are MAE ≤ 0.001, maximum absolute error ≤ 0.01 and observed greedy agreement ≥ 99%. The Stage 6 aggregate and Stage 7.6 private fixture met all three. Stage 9 CKKS supplied a maximum and winners, without an aggregate MAE. A one-case success establishes a witness and cannot estimate a broad success rate. Native, simulated, public-trivial and projected rows remain distinct. [Accuracy table](../results/stage_10/numerical_accuracy.csv).

| Classification | Workload | Result |
| --- | --- | --- |
| Measured | Stage 7.6 private integrated, context 1 | 51 min 54 s end to end |
| Projected | Stage 7.4 Boolean forward, context 16 | 42.01 h |
| Projected | Stage 7.5 radix forward, context 16 | 5.66 h |
| Projected | Stage 7.6 mixed radix forward, context 16 | 3.61 h |

The projections compare modeled schedules. They cannot establish a measured full-context speedup. The radix integrated native measurement contains selection and a reuse witness. Backend latency and memory use different workloads and sampling scopes. [Backend comparison](../results/stage_10/backend_comparison.csv) and [performance history](../results/stage_10/performance_history.csv).

## Security assessment, limitations and future work

Source inspection traced plaintext from prompt preparation through local decoding, and public data from the HTTP boundary to isolated evaluator roles. Local auth and generated directory names support the loopback protocol. Native deserialization, metadata leakage, trusted host access, crash remnants and correctness against a dishonest evaluator require further study. The small synthetic corpus and expensive native radix execution also limit extrapolation. [Security](SECURITY.md), [limitations](LIMITATIONS.md) and [deferred validation](DEFERRED_VALIDATION.md).

## Conclusion

Aevyx establishes encryption-compatible transformer inference, exact discrete token selection and one private native embedding-to-query reuse witness. It leaves genuine private autonomous multi-token generation as the principal outstanding validation. The [verification matrix](../results/stage_10/verification_coverage.csv) records the strongest evidence for each capability.

## References

- Vaswani et al., 2017, [Attention Is All You Need](https://arxiv.org/abs/1706.03762).
- Cheon, Kim, Kim and Song, 2016 preprint, [Homomorphic Encryption for Arithmetic of Approximate Numbers](https://eprint.iacr.org/2016/421).
- Ducas and Micciancio, 2014 preprint, [FHEW](https://eprint.iacr.org/2014/816).
- Chillotti, Gama, Georgieva and Izabachène, 2018 preprint, [TFHE](https://eprint.iacr.org/2018/421).
- Benaissa et al., 2021, [TenSEAL](https://arxiv.org/abs/2104.03152).
- Library references [Microsoft SEAL](https://github.com/microsoft/SEAL), [OpenFHE scheme switching](https://github.com/openfheorg/openfhe-development/blob/main/src/pke/examples/scheme-switching.cpp), and [TFHE-rs 1.4.3](https://github.com/zama-ai/tfhe-rs/blob/tfhe-rs-1.4.3/tfhe/Cargo.toml).

## Reproducibility appendix

Start with the [reproducibility guide](REPRODUCIBILITY.md), [protocol diagrams](AEVYX_Architecture_Diagrams.md) and [Stage 10 verification report](stage_10_report.md). Historical results keep their original workloads, negative findings and limitations.
