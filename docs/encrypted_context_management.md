# Encrypted context management

The state stores signed token-only Q16 coordinates. Before each model pass, the evaluator widens each coordinate to signed 64 bits and adds the public positional row for its current index. Below length 16 the next encrypted embedding extends the state. At length 16 the oldest token-only row is removed, then the new row is appended. The next model pass assigns positions 0 through 15 from scratch.

This keeps old positional offsets out of retained state and preserves the Stage 7.6 rounding schedule. The complete graph recomputes key and value projections at every step. An exact cache would need to account for position changes before the existing nearest-even rounding boundaries.
