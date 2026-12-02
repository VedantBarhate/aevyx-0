# Mixed-width Q16 arithmetic

The frozen interval table is recomputed from the verified Q16 model before execution. Products and sums use signed 64-bit radix ciphertexts. The final pre-round fixed-point value must fit the corresponding conservative signed width. No operand is narrowed before a potentially overflowing product. A safe sum with bounded final range preserves the same residue under 64-bit modular arithmetic.

The mixed rounder retains the signed 64-bit arithmetic floor quotient. The fractional remainder is recovered with an unsigned low-bit cast and public mask. Shifts of 16 use a 16-bit remainder and shifts of 19 and 20 use a 32-bit remainder. Quotient parity is a low-bit test. Encrypted comparison produces a Boolean increment, which is widened before adding it to the quotient. The mixed residual casts only when the proven ranges of the embedding, projected attention and result fit signed 32 bits.

The model keeps secret-dependent control in ciphertext operations. Weight-dependent shortcuts for zero, one and negative one depend only on public coefficients. Negative coefficients use the previous magnitude-and-negate optimization. Batched sums preserve the original accumulation result before the same rounding and bias placement.
