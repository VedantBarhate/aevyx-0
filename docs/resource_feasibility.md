# Stage 7.1 resource feasibility

The existing Ubuntu WSL2 environment reported 7607 MiB guest RAM, 2048 MiB swap and 944 GiB free in the guest-native temporary filesystem. During active setup, Windows reported 428 MiB available. The guest reported 1527 MiB available and zero swap use at that snapshot. The measurement supports keeping the current allocation and 512 MiB guest reserve. No WSL memory settings or running distributions were restarted.

Public setup, evaluation and verification are sequential. The supervisor samples RSS and guest availability, records the current serialization category and preserves the successful partial file sizes in a stop record. The single-process cap remains 8 GiB with a 512 MiB guest reserve, an 8 GiB public scratch budget and a 600-second child timeout. The monitored OpenFHE lab children use native threads and do not spawn evaluator descendants.

The smaller secure OpenFHE 1.6.1 profile completed direct FHEW key serialization. Its buffered automorphism export hit the guest guard after 154.18 s at 6,978,514,944 bytes sampled RSS. The completed FHEW key was 4,994,329,993 bytes and the completed multiplication keys were 26,745,383 bytes. That phase evidence distinguishes the rotation serialization peak from an inability to generate switching keys.

## Direct-file result

With the same parameters and reserves, direct CKKS key-file export and restore passed. The rotation phase peaked at 5,821,747,200 bytes instead of the buffered candidate's 6,978,514,944-byte stop. Evaluator peak was 5,914,099,712 bytes. Minimum sampled guest availability during evaluation was 1,508,499,456 bytes. Evaluation peaked at 94,400,512 bytes of guest swap use. The 5.27 GiB public archive was temporary and removed after verification.

| Recovery | Secure context | Measured outcome |
| --- | --- | --- |
| Stage 7 buffered public export | Depth 13, scaling 35-bit scaling, 50-bit first modulus | Guest reserve stop at about 6.42 GiB |
| Stage 7.1 narrower buffered export | Depth 12, 32-bit scaling, 48-bit first modulus | Rotation export stopped at about 6.50 GiB |
| Stage 7.1 native file methods | Same depth-12 parameters | Export and independent comparison verified at 5.43 and 5.51 GiB peak |
| WSL allocation changes | Existing guest allocation retained | Host memory sample favored no increase |
