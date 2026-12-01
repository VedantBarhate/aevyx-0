# TFHE-rs public affine evaluator

The affine diagnostic separates trusted setup and verification from a fresh evaluation process. The trusted process retains the client key, known reference and fixture. The worker receives a versioned compressed server key, eight encrypted coordinates and the public query coefficients and biases. The archive allowlist rejects unexpected entries and symlinks. Deserialization uses TFHE-rs versioned serialization with a fixed size limit. The local laboratory assumes honest-but-curious evaluation and trusted artifact generation.

The worker restores the evaluation key and returns eight ciphertexts. Verification consumes those ciphertexts only after the worker exits. The temporary archive is separate from repository sources. [Versioned serialization API](https://docs.rs/tfhe/1.4.3/tfhe/safe_serialization/index.html).

The frozen eight-lane query agreed exactly with the integer reference. The worker took 328.03 seconds to evaluate and 7.79 seconds to restore the archive. The run took 352.25 seconds end to end. The guarded process tree peaked at 222,048,256 bytes. The compressed key was 30,146,955 bytes, the inbound archive 34,372,245 bytes, and the eight ciphertexts 4,224,800 bytes.
