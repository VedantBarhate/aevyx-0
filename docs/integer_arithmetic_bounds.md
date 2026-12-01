# Integer arithmetic bounds

Each context position is bounded across all 32 token embeddings after adding its public positional embedding. Each affine and bilinear term uses endpoint multiplication, integer interval addition and monotonic ties-to-even rounding. Squaring uses zero as its lower bound when the operand interval crosses zero. Quantities are represented at their scheduled scales throughout. The method allows all token sequences of each length, including ones absent from the frozen fixtures.

Context length 16 at 16 fractional bits yields the following conservative signed widths.

| Quantity | Raw signed bits | Rounded/result signed bits |
| --- | ---: | ---: |
| Input embedding | 19 | 19 |
| Query, key, value | 36, 36, 37 | 20, 20, 21 |
| Query/key dot | 41 | 25 |
| Normalized score | 40 | 24 |
| Weighted value aggregation | 47 | 27 |
| Attention output | 45 | 29 |
| Attention residual | 29 | 29 |
| Feed-forward expansion | 47 | 31 |
| Activation square and sum | 61 | 42 |
| Feed-forward contraction | 60 | 44 |
| Feed-forward residual | 44 | 44 |
| Output logits | 63 | 47 |

The raw dot width covers the final accumulated value before rounding. Shift-and-add intermediates are evaluated modulo the selected power of two. Exact integer products and sums commute with that reduction, so this is safe whenever the final pre-round value fits the interval and is decoded as signed before rounding. No final score is clipped or narrowed to 32 bits. Dependency loss widens these conservative bounds. Observed test maxima alone cannot justify reducing them.

The full interval table for lengths 1 through 16 is in `runs/stage_07_4/bounds.json`.
