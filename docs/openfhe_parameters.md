# OpenFHE parameters

The isolated research environment uses WSL2 Ubuntu 24.04.3, Python 3.12.3, and the official Ubuntu 24.04 wheel `openfhe==1.5.1.0.24.4`. The Python example revision is `4f13e2c` (tag `v1.5.1.0`). The bundled native OpenFHE release family is 1.5.1. The installed package provides Linux shared libraries. The existing Windows TenSEAL environment remains separate.

| Backend | Host and release | Verified role | Integration limit |
| --- | --- | --- | --- |
| TenSEAL | Windows, 0.3.16 | Frozen Aevyx-0R inference and client-assisted generation | Final native chain index 0 |
| OpenFHE | Ubuntu 24.04 in WSL2, 1.5.1.0.24.4 | Secure signed switching, comparison, small packed argmax and CKKS refresh | 32-slot verification and guest memory gates |
| OpenFHE serialization candidate | Ubuntu 24.04 in WSL2, 1.6.1.0.24.4 | Additional switching-state and FHEW serialization APIs | See the public comparison experiment in the verification report |

Every native experiment requests `HEStd_128_classic` and lets OpenFHE choose the CKKS ring dimension. Switching uses `STD128`, uniform ternary CKKS secrets, HYBRID key switching with three digits, FIXEDAUTO scaling, and sparse packing. The standard profile sets the first/scaling moduli to 60/50 bits. The compact candidate uses 50/35 bits and keeps the same security settings. Exact auxiliary and total modulus bit counts were not exported by the laboratory.

The secure standard comparison selected ring dimension 65536. The FHEW context reported dimension 1305, native small ciphertext modulus 4096, large switching modulus 2^25, and large plaintext modulus 131072. The native CKKS arithmetic smoke test used depth 2 and ring dimension 16384. See the [measured gate outcomes](encrypted_selection_benchmarks.md).

Sources: [Pinned wheel](https://pypi.org/project/openfhe/1.5.1.0.24.4/) and [release-matched Python example](https://github.com/openfheorg/openfhe-python/blob/v1.5.1.0/examples/pke/scheme-switching.py).

The alternate Ubuntu 24.04 wheel 1.6.1.0.24.4 was inspected in a second isolated environment. The measured 1.5.1 profile remains pinned. The newer wheel exposed CKKS switching-state setters, BinFHE context and bootstrapping-key deserializers, and a bootstrapping key-map getter. This API inventory is evidence of a possible public transport path. It alone does not verify reconstruction or inference. [OpenFHE Python 1.6.1 bindings](https://github.com/openfheorg/openfhe-python/tree/v1.6.1.0/src/lib).

See the [Stage 7.1 numerical analysis](selection_precision.md) for the follow-up experiments.
