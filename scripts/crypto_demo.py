"""Run the basic-profile CKKS smoke check including the public worker."""
from experiments.crypto.compare_profiles import main


if __name__ == "__main__":
    main(["--smoke"])
