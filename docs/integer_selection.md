# Boolean encrypted integer selection

Stage 7.3 uses OpenFHE BinFHE STD128 with encrypted Boolean digits. Scores are signed two's-complement words, least-significant bit first. Original IDs occupy five encrypted bits. The comparator gives the sign bit reversed ordering and lets the highest differing bit determine the winner. Equality keeps the left record. The public bracket starts in ID order, so exact equal integer scores retain the lower eligible ID through every round.

The full tournament starts with IDs 0 through 29 and 31. There is no BOS score lane or sentinel. The odd slot advances through a public bye. A Boolean multiplexer advances both the selected score and the original encrypted ID. A gate result is never decrypted to choose a tournament branch.

Directly encrypted fixed-point fixtures exercise the discrete circuit. The output digits are a BinFHE representation. They are incompatible with a CKKS embedding projection until a supported conversion and numerical agreement are verified.

The tested backend is OpenFHE Python 1.6.1.0.24.4. Standalone Boolean arithmetic uses a standard-security BinFHE context. The installed bindings expose comparison, decomposition and Boolean gates. Native parameter selection does not establish an independent security audit. [OpenFHE BinFHE implementation](https://github.com/openfheorg/openfhe-development/blob/v1.6.1/src/binfhe/lib/binfhecontext.cpp).
