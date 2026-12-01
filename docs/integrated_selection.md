# Integrated encrypted selection

The frozen Windows TenSEAL transformer and client-assisted generation remain the reference. The Stage 7.2 selector experiments take a CKKS score vector encrypted in a trusted setup. Their internal rotation, extraction, comparison and reduction stay encrypted. An actual OpenFHE transformer has yet to produce a score ciphertext consumed by a verified full-vocabulary selector.

Integration is gated by a secure 32-slot selector on natural and policy fixtures and a separate public-only evaluator at that width. The earlier two-value public evaluator is usable evidence for serialization and key separation. Its key archive alone is about 5.27 GiB and includes a 4.99 GB FHEW bootstrapping file. The packed composition shares switching keys across its comparison batches. Its own public archive has not been measured. No key categories were dropped without native evidence.

A full migration would need a compatible CKKS context and packing plan for the frozen transformer, mask/extraction operations and final selector. Level measurements from the small circuits do not establish that integrated budget. TenSEAL ciphertexts remain in their own cryptographic format. [Stage 7.1 public evaluator](public_evaluator_verification.md).

Stage 7.3 verified full-vocabulary BinFHE selection and a fresh public-only evaluator with directly encrypted inputs. CKKS-to-LWE conversion measurements use prepared score vectors. Supplying compatible Boolean scores from actual encrypted model output remains the integration gate. [Stage 7.3 report](stage_07_3_report.md).

Stage 7.4 lowers the fixed-point transformer and connects its output words to the existing selector in plaintext circuit tests. Native full integration is gated by the measured cost of the Boolean implementation. [Stage 7.4 integration evidence](integrated_selection_verification.md).
