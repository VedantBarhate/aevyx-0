"""Run the arithmetic section of the CKKS laboratory."""
import sys

from experiments.crypto.compare_profiles import main


if __name__ == "__main__":
    main(["--section", "arithmetic", *sys.argv[1:]])
