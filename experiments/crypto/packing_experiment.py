"""Compare three layouts without assembling encrypted attention."""
import sys

import numpy as np


def layouts(matrix: np.ndarray) -> dict[str, np.ndarray]:
    """Return row, flat and feature ciphertext input groups."""
    if matrix.shape != (16, 8):
        raise ValueError("Packing fixtures must have shape 16 by 8")
    return {"row": matrix, "flat": matrix.reshape(1, -1), "feature": matrix.T}


if __name__ == "__main__":
    from experiments.crypto.compare_profiles import main

    main(["--section", "packing", *sys.argv[1:]])
