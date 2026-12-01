# Radix fixed-point arithmetic

Stage 7.5 uses the Stage 7.4 Q16 model schedule and bound analysis. The initial backend uses signed 64-bit radix ciphertexts. The frozen interval analysis gives a maximum signed width of 63 bits for a pre-round head accumulator and 47 bits for the resulting logits. Modular arithmetic inside an accumulation preserves the final integer residue. The final pre-round value must fit the signed width before nearest-even rescaling.

For a shift of k, the circuit forms the arithmetic floor quotient and masks off the low k bits to obtain a nonnegative remainder. It increments the quotient if the remainder is above half, or if it equals half and the quotient is odd. This works for negative inputs without taking an absolute value. The resulting quotient stays encrypted.

The first native benchmark evaluates all eight output lanes of a frozen query projection. The private query-key dot and weighted value component then use the actual encrypted query result. The key and value for this component are separately encrypted from the integer reference. A full encrypted forward pass would have to compute those from encrypted embeddings in the same context. [Stage 7.5 report](stage_07_5_report.md).

The native square measurements use the signed multiplication operator with the same ciphertext on both sides. A separate specialized square kernel was not measured. The four-thread rounder passed all nine signed cases, including negative ties, odd and even quotients, and a wide Q16 input. Its batch took 22.07 seconds. The experiments count logical model operations. No programmable-bootstrap count was collected, so there is no measured aggregate failure estimate.
