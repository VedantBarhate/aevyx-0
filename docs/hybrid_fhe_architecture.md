# Hybrid FHE architecture

The intended path is encrypted CKKS logits, homomorphic conversion to a discrete representation, an encrypted Boolean selection circuit, then an encrypted token identity. The selector no longer reconstructs approximate CKKS candidate scores between tournament rounds. Trusted direct-integer input is a separate experiment.

A direct CKKS-to-LWE switch produces a native modular residue. The bitwise selector consumes a vector of Boolean ciphertexts under its BinFHE key. Decomposing a large residue into smaller encrypted digits can help only if the conversion preserved the information, the digits can be homomorphically mapped to compatible bits, and sign and carry semantics are verified. Ciphertext types alone do not establish those properties. No plaintext conversion is used as an integration path.

The 32-bit, 16-fractional-bit fixed-point format is mathematically appropriate for the earlier score enclosure. A supported residue modulus must accommodate the encoded domain with a precision reserve. Quantized scores preserve a winner when the original margin exceeds twice a valid per-score error bound, provided signed representation is correct and overflow is ruled out. No such global error guarantee follows from a small set of native probes.

The independent, public-only integer evaluator is a distinct gate from a public-only hybrid evaluator. Integration requires encrypted outputs from the frozen transformer in a compatible CKKS context. Embedding projection and any conversion back to CKKS remain separate gates. [Release-matched scheme-switching example](https://github.com/openfheorg/openfhe-python/blob/v1.5.1.0/examples/pke/scheme-switching.py).

The measured standard-security configurations exposed different limits. The arbitrary-function setting emits a ciphertext at the base modulus and cannot use large-precision decomposition. Large-precision switching produced encrypted radix-16 digits, with one reconstruction discrepancy in four probes. Its lower digits exceeded the ring dimension for the Boolean lookup used here. The encrypted transformer-to-selector bridge remains unverified. [Stage 7.3 measurements](stage_07_3_report.md).
