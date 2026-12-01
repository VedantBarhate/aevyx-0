"""Run the keys section of the CKKS laboratory."""
import sys

from experiments.crypto.compare_profiles import main


if __name__ == "__main__":
    main(["--section", "keys", *sys.argv[1:]])
