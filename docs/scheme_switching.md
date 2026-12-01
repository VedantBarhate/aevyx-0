# Scheme switching in Stage 7

OpenFHE compares packed CKKS inputs by processing the difference in FHEW and returning encrypted CKKS sign indicators. The executed comparison expects an indicator near one for a negative difference and near zero for a positive difference. Equality and small margins depend on conversion error. For sign scale 512 and large plaintext modulus 131072, the nominal quantization spacing is 1/512 and the signed no-wrap range is approximately [-128, 128) before rounding. The Stage 6 observed logit interval implies differences up to 96.61, but a synthetic pair with a 240-point gap exceeds that nominal range. These bounds describe encoding and do not bound native approximation error.

The switching setup creates both secret keys on the trusted laboratory client. The evaluator algorithm calls OpenFHE's native operations with the CKKS context and evaluation material. Returning an encrypted CKKS indicator requires the FHEW bootstrapping material and the FHEW-to-CKKS switching ciphertext, in addition to the CKKS-to-FHEW switching and CKKS evaluation keys. The version-matched C++ serializer demonstrates exporting the additional structures explicitly. Generic Python context and ciphertext serialization alone do not establish that boundary. The exact installed symbols are recorded in `runs/stage_07/environment/linux.json`.

OpenFHE and TenSEAL ciphertexts belong to different native formats and key contexts. Integrated selection requires compatible encrypted forward evaluation and comparison. The Stage 6 final ciphertext has already consumed its eight rescaling levels. Re-encryption after trusted-client decryption would only establish a standalone selector input, with client access to the logits.

See the [pinned Python example](https://github.com/openfheorg/openfhe-python/blob/v1.5.1.0/examples/pke/scheme-switching.py) and [pinned C++ serialization example](https://github.com/openfheorg/openfhe-development/blob/v1.5.1/src/pke/examples/scheme-switching-serial.cpp).

The secure bootstrap feasibility test follows the release-matched CKKS API with native security selection and sparse packing. A refresh restores levels within its own compatible OpenFHE context. It cannot refresh a TenSEAL ciphertext. [OpenFHE CKKS bootstrap example](https://github.com/openfheorg/openfhe-python/blob/v1.5.1.0/examples/pke/simple-ckks-bootstrapping.py).

See the [Stage 7.1 public evaluator verification](public_evaluator_verification.md) for the follow-up experiments.
