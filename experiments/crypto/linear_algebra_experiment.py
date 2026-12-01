"""Run the linear_algebra section of the CKKS laboratory."""
import sys

from experiments.crypto.compare_profiles import main


if __name__ == "__main__":
    main(["--section", "linear_algebra", *sys.argv[1:]])
