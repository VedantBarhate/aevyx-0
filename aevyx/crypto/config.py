"""Application-level validation of CKKS profiles."""
from dataclasses import dataclass
from pathlib import Path

import yaml

from aevyx.config import ROOT

LIMITS = {4096: 109, 8192: 218, 16384: 438, 32768: 881}


@dataclass(frozen=True)
class Profile:
    """A bounded, uniform-rescaling CKKS profile."""

    name: str
    degree: int
    modulus: tuple[int, ...]
    scale_bits: int
    threads: int = 2
    max_values: int = 4096

    def __post_init__(self) -> None:
        if type(self.degree) is not int or self.degree not in LIMITS:
            raise ValueError("Unsupported polynomial modulus degree")
        if len(self.modulus) < 3 or any(type(x) is not int or not 2 <= x <= 60 for x in self.modulus):
            raise ValueError("Coefficient modulus requires at least three prime sizes between 2 and 60")
        if sum(self.modulus) > LIMITS[self.degree]:
            raise ValueError("Coefficient modulus exceeds the SEAL 128-bit budget")
        if (type(self.scale_bits) is not int or not 1 <= self.scale_bits < min(
                self.modulus[0], self.modulus[-1]) or
                any(x != self.scale_bits for x in self.modulus[1:-1])):
            raise ValueError("Scale bits must match intermediate primes and fit endpoint primes")
        if type(self.threads) is not int or not 1 <= self.threads <= 4:
            raise ValueError("Native thread count must be between one and four")
        if type(self.max_values) is not int or not 1 <= self.max_values <= 4096:
            raise ValueError("Logical vector limit must be between one and 4096")

    @property
    def capacity(self) -> int:
        """Return the permitted length in a single ciphertext."""
        return min(self.max_values, self.degree // 2)


def load_profiles(path: Path = ROOT / "configs/crypto.yaml") -> dict[str, Profile]:
    """Load configured profiles and apply validation before key generation."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {name: Profile(name, value["degree"], tuple(value["modulus"]), value["scale_bits"],
                          config["threads"], config["max_values"])
            for name, value in config["profiles"].items()}
