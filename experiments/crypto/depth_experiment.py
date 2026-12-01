"""Run the depth section of the CKKS laboratory."""
import sys

from aevyx.crypto.client import Client
from aevyx.crypto.config import load_profiles
from aevyx.crypto.diagnostics import cipher_metadata
from aevyx.crypto.evaluator import Evaluator
from experiments.crypto.compare_profiles import main, save


def native_indices() -> None:
    """Read native SEAL chain indices without generating rotation keys."""
    result = {}
    for name, profile in load_profiles().items():
        client = Client(profile, galois=False)
        server = Evaluator(profile, client.session, client.export_public())
        vector = server.load(client.encrypt([.95, 1.]))
        steps = [cipher_metadata(vector, server.context)]
        while steps[-1]["chain_index"] > 0:
            vector = vector.square()
            steps.append(cipher_metadata(vector, server.context))
        result[name] = steps
        print(name, [step["chain_index"] for step in steps], flush=True)
        del vector, server, client
    save("depth/native_indices.json", {"profiles": result})


if __name__ == "__main__":
    if sys.argv[1:] == ["--native-index"]:
        native_indices()
    else:
        main(["--section", "depth", *sys.argv[1:]])
