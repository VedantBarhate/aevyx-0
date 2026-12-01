"""Record the installed OpenFHE API and the host used for experiments."""

import argparse
import json
import platform
import sys
from pathlib import Path

from aevyx.crypto.openfhe_backend.context import PIN, backend


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--candidate", action="store_true", help="inspect OpenFHE 1.6.1"
    )
    args = parser.parse_args()
    pin = "1.6.1.0.24.4" if args.candidate else PIN
    report = {
        "platform": platform.platform(),
        "python": sys.version,
        "package_pin": pin,
    }
    try:
        fhe = backend(pin)
        owner = fhe.CryptoContext
        names = dir(owner) + dir(fhe) + dir(fhe.BinFHEContext)
        report["apis"] = sorted(
            {
                name
                for name in names
                if any(
                    part in name.lower()
                    for part in (
                        "switch",
                        "serial",
                        "boot",
                        "version",
                        "fhewt",
                        "ckkst",
                        "swk",
                        "refreshkey",
                    )
                )
            }
        )
        report["binding"] = fhe.__file__
        report["public_switching_hooks"] = {
            "set_reverse_switch": hasattr(owner, "SetSwkFC"),
            "set_binfhe_context": hasattr(owner, "SetBinCCForSchemeSwitch"),
            "load_binfhe_context": hasattr(fhe, "DeserializeBinFHECryptoContext"),
            "load_binfhe_bootstrap_key": hasattr(fhe, "DeserializeBinFHEBTKey"),
            "load_bootstrap_key_map_entry": hasattr(
                fhe.BinFHEContext, "BTKeyMapLoadSingleElement"
            ),
        }
    except (ImportError, RuntimeError, AttributeError) as exc:
        report["error"] = str(exc)
    path = Path("runs/stage_07/environment")
    path.mkdir(parents=True, exist_ok=True)
    data = json.dumps(report, indent=2) + "\n"
    stem = platform.system().lower()
    (path / f"{stem}{'-candidate' if args.candidate else ''}.json").write_text(
        data, encoding="utf-8"
    )
    print(data, end="")
    if "error" in report:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
