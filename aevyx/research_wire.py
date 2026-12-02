"""Binary wire contract shared by the trusted client and local API."""

from hashlib import sha256

from aevyx.crypto.protocol import MAX_PACKET, read, write

CKKS = "private_ckks"
TFHE = "autonomous_tfhe"
CKKS_MODEL = "a7724d9063bdbc9abd5e1d13eb2cd7ed4eeae8df740f2f17a15e028bae218761"
MEDIA = "application/octet-stream"
META = "X-Aevyx-Metadata"


def fingerprint(path):
    with path.open("rb") as stream:
        from hashlib import file_digest

        return file_digest(stream, "sha256").hexdigest()


def frames(stream, count):
    values = [read(stream, MAX_PACKET) for _ in range(count)]
    if stream.read(1):
        raise ValueError("Unexpected trailing ciphertext data")
    return values


def pack(stream, values):
    for value in values:
        write(stream, value, MAX_PACKET)


def digest(value):
    return sha256(value).hexdigest()


def tfhe_inputs(context):
    return [f"input-{row}-{col}.bin" for row in range(context) for col in range(8)]


def tfhe_outputs(steps):
    return [
        name
        for step in range(steps)
        for name in (
            *(f"{field}-{step}.bin" for field in ("token", "active", "visible", "eos")),
            *(f"logit-{step}-{col}.bin" for col in range(32)),
        )
    ] + ["finished.bin", "response.json"]
