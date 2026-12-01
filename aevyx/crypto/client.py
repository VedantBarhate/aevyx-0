"""Trusted client with an in-memory secret key."""
from time import perf_counter
from uuid import uuid4

import numpy as np

from aevyx.crypto.config import Profile
from aevyx.crypto.context import backend, private_context
from aevyx.crypto.serialization import Packet


class Client:
    """Own asymmetric CKKS keys and decrypt only on the trusted side."""

    def __init__(self, profile: Profile, *, galois: bool = True) -> None:
        self.profile, self.session = profile, uuid4().hex
        start = perf_counter()
        self.context = private_context(profile)
        self.setup_seconds = {"context": perf_counter() - start}
        # TenSEAL creates relinearization keys as part of initial asymmetric setup.
        if not self.context.has_relin_keys():
            start = perf_counter()
            self.context.generate_relin_keys()
            self.setup_seconds["relin"] = perf_counter() - start
        if galois:
            start = perf_counter()
            self.context.generate_galois_keys()
            self.setup_seconds["galois"] = perf_counter() - start

    def export_public(self, *, galois: bool = True, relin: bool = True) -> bytes:
        """Export a public context without modifying the private original."""
        return self.context.serialize(save_public_key=True, save_secret_key=False,
                                      save_galois_keys=galois and self.context.has_galois_keys(),
                                      save_relin_keys=relin and self.context.has_relin_keys())

    def encrypt(self, values: np.ndarray | list[float], *, timing: dict | None = None) -> Packet:
        """Validate a real vector and return a serialized native ciphertext."""
        values = np.asarray(values, dtype=np.float64)
        if values.ndim != 1 or not 1 <= values.size <= self.profile.capacity or not np.isfinite(values).all():
            raise ValueError("Expected a finite, nonempty single-ciphertext vector")
        start = perf_counter()
        cipher = backend().ckks_vector(self.context, values.tolist())
        encrypted = perf_counter()
        data = cipher.serialize()
        if timing is not None:
            timing.update(encrypt=encrypted-start, serialize=perf_counter()-encrypted)
        return Packet(self.session, self.profile.name, values.size, data)

    def decrypt(self, packet: Packet, *, timing: dict | None = None) -> np.ndarray:
        """Deserialize and decrypt a result from this session."""
        packet.check(self.session, self.profile.name, self.profile.capacity)
        start = perf_counter()
        cipher = backend().ckks_vector_from(self.context, packet.data)
        if cipher.size() != packet.length:
            raise ValueError("Ciphertext logical length mismatch")
        loaded = perf_counter()
        result = np.asarray(cipher.decrypt(), dtype=np.float64)
        if timing is not None:
            timing.update(deserialize=loaded-start, decrypt=perf_counter()-loaded)
        return result
