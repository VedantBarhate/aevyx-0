"""Benchmark warm requests in one persistent CKKS evaluator session."""

import sys
from scripts.encrypted_predict import main

if __name__ == "__main__":
    sys.argv.append("--benchmark")
    main()
