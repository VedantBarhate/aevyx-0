"""Measure Stage 4 CKKS operations at all configured vector lengths."""
import sys

from experiments.crypto.compare_profiles import main


if __name__ == "__main__":
    main(["--section", "benchmarks", *sys.argv[1:]])
