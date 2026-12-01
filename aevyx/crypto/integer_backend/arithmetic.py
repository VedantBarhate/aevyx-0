"""Signed Boolean arithmetic with public-constant folding."""

from aevyx.crypto.integer_selection import add_words, bits


class Arithmetic:
    def __init__(self, evaluate, negate):
        self.evaluate = evaluate
        self.negate = negate

    def invert(self, value):
        return 1 - value if type(value) is int else self.negate(value)

    def gate(self, name, a, b):
        if type(b) is int:
            a, b = b, a
        if name == "XOR":
            if a is b:
                return 0
            if type(a) is int:
                return self.invert(b) if a else b
        if name == "AND":
            if a is b:
                return a
            if type(a) is int:
                return b if a else 0
        if name == "OR":
            if a is b:
                return a
            if type(a) is int:
                return 1 if a else b
        return self.evaluate(name, a, b)

    def add(self, left, right, carry=0):
        return add_words(self.gate, left, right, 0, carry=carry)

    def subtract(self, left, right):
        return self.add(left, [self.invert(x) for x in right], 1)

    @staticmethod
    def extend(word, width):
        if not word or width < len(word):
            raise ValueError("Cannot sign-extend this word")
        return [*word, *([word[-1]] * (width - len(word)))]

    def constant(self, word, constant, width):
        """Add or subtract shifted words using non-adjacent signed digits."""
        word = self.extend(word, width)
        result = [0] * width
        index = 0
        while constant and index < width:
            if constant & 1:
                digit = 2 - constant % 4
                shift = [0] * index + word[: width - index]
                result = (
                    self.add(result, shift)
                    if digit == 1
                    else self.subtract(result, shift)
                )
                constant -= digit
            constant //= 2
            index += 1
        return result

    def multiply(self, left, right):
        """Use a negative weight for the multiplier's two's-complement sign bit."""
        width = len(left) + len(right)
        left = self.extend(left, width)
        result = [0] * width
        for index, bit in enumerate(right):
            row = [0] * index + [
                self.gate("AND", x, bit) for x in left[: width - index]
            ]
            result = (
                self.subtract(result, row)
                if index == len(right) - 1
                else self.add(result, row)
            )
        return result

    def square(self, word):
        """Fold symmetric cross terms and subtract the pairs involving the sign."""
        width = 2 * len(word)
        sign = len(word) - 1
        result = [0] * width
        sign_pairs = [0] * width
        for i, a in enumerate(word):
            partial = [0] * width
            partial[2 * i] = a
            for j in range(i + 1, sign):
                partial[i + j + 1] = self.gate("AND", a, word[j])
            result = self.add(result, partial)
            if i < sign:
                sign_pairs[i + sign + 1] = self.gate("AND", a, word[-1])
        return self.subtract(result, sign_pairs)

    def rescale(self, word, shift):
        """Round the floor quotient upward when the remainder calls for it."""
        if not 0 < shift < len(word):
            raise ValueError("Expected a positive shift smaller than the word")
        quotient = word[shift:]
        sticky = quotient[0]
        for bit in word[: shift - 1]:
            sticky = self.gate("OR", sticky, bit)
        increment = self.gate("AND", word[shift - 1], sticky)
        return self.add(
            self.extend(quotient, len(quotient) + 1),
            [0] * (len(quotient) + 1),
            increment,
        )

    def affine_lane(self, words, weights, bias, width, fractional):
        if len(words) != len(weights):
            raise ValueError("Mismatched affine input and weights")
        result = [0] * width
        for word, weight in zip(words, weights):
            result = self.add(result, self.constant(word, weight, width))
        scaled = self.rescale(result, fractional)
        return self.add(scaled, bits(bias, len(scaled)))
