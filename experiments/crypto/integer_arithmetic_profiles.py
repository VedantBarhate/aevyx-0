"""Compare native-gate counts for two public-coefficient schedules."""

import json
from collections import Counter

from aevyx.crypto.integer_backend.arithmetic import Arithmetic
from experiments.crypto.integer_width_analysis import ROOT, save
from experiments.crypto.stage74 import load


class BinaryConstants(Arithmetic):
    def constant(self, word, constant, width):
        if abs(constant).bit_length() > width:
            raise ValueError("Baseline coefficient exceeds word size")
        word = self.extend(word, width)
        result = [0] * width
        for index in range(abs(constant).bit_length()):
            if (abs(constant) >> index) & 1:
                shifted = [0] * index + word[: width - index]
                result = self.add(result, shifted)
        return self.subtract([0] * width, result) if constant < 0 else result


def compare():
    model = load()
    limits = json.loads((ROOT / "bounds.json").read_text())["16"]
    weights = model["tensors"]
    output = {}
    for name, cls in (
        ("signed_digits", Arithmetic),
        ("binary_baseline", BinaryConstants),
    ):
        counts = Counter()

        def gate(op, a, b=None):
            counts[op] += 1
            return object()

        circuit = cls(gate, lambda a: gate("NOT", a))
        inputs = [
            [object() for _ in range(limits["embedding"]["signed_width"])]
            for _ in range(8)
        ]
        circuit.affine_lane(
            inputs,
            [row[0] for row in weights["qw"]],
            weights["qb"][0],
            limits["q_raw"]["signed_width"],
            model["fractional"],
        )
        output[name] = dict(counts)
    save(ROOT / "constant_multiplication.json", output)


if __name__ == "__main__":
    compare()
