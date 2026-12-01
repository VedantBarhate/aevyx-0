# Public evaluator verification

Recovery uses OpenFHE Python 1.6.1.0.24.4. The trusted setup generates CKKS and FHEW secrets. The FHEW secret stays in setup and CKKS verification material travels over a pipe to the trusted driver. Evaluation is a fresh process after setup exits. The public archive accepts only known filenames and uses a guest-native temporary directory.

| Public object | Export and restore | Key dependency |
| --- | --- | --- |
| CKKS context and public key | Binary native context/public-key serialization | CKKS key generation for the public key |
| Ciphertexts and FHEW-to-CKKS switching ciphertext | Binary ciphertext serialization, then SetSwkFC for the reverse key | Both secrets for switching-key generation |
| BinFHE context | Native BinFHE context file, restored through SetBinCCForSchemeSwitch | Public parameters |
| FHEW bootstrapping key set | Native per-base key file, restored into the key map | FHEW secret during setup |
| Multiplication and automorphism evaluation keys | CryptoContext direct-to-file methods | CKKS secret and switching setup |

The evaluator receives neither private key nor the expected signs. These statements describe the implemented boundary, with the runtime outcome tracked in the verification report. Same-host process privileges and this lab's trusted serialization path are part of the threat model.

The installed 1.6.1 binding exposes native file methods for both CKKS key categories. The release code opens file streams for these calls. [OpenFHE Python 1.6.1 bindings](https://github.com/openfheorg/openfhe-python/blob/v1.6.1.0/src/lib/bindings.cpp).

## Verified two-value round trip

The direct-to-file run passed. Setup PID 478 exited before evaluator PID 486 loaded the public files. The trusted verifier decoded indicators [0.9950041645, 0.0001124482] for expected [1, 0]. FHEW and CKKS private keys and the plaintext reference were excluded from evaluator inputs.

The public material totaled 5,661,855,323 bytes. The bootstrapping file accounted for 4,994,329,993 bytes and rotation keys accounted for another 605,636,715 bytes. Multiplication keys occupied 26,745,383 bytes. The exported BinFHE context was 217 bytes and the CKKS context was 1,575,215 bytes. The reverse switching ciphertext and each input ciphertext were 8,391,961 bytes. The public key was 8,391,917 bytes. The separate phases peaked at 5.43 and 5.51 GiB RSS. Setup and export took 170.26 s, reconstruction and evaluation 195.18 s, and the complete run 370.61 s. This verifies public-only comparison at two values. Full-vocabulary public-only selection is a separate gate.
