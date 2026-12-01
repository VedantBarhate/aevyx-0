"""Public-only evaluator for trusted local CKKS experiments."""
from typing import Any

from aevyx.crypto.config import Profile
from aevyx.crypto.context import backend, verify_parameters
from aevyx.crypto.serialization import Packet


class Evaluator:
    """Reconstruct a context from public bytes and evaluate ciphertexts."""

    def __init__(self, profile: Profile, session: str, public: bytes) -> None:
        self.profile, self.session = profile, session
        self.context = backend().context_from(public, n_threads=profile.threads)
        if self.context.has_secret_key() or not self.context.has_public_key():
            raise ValueError("Evaluator requires a public-only asymmetric context")
        verify_parameters(self.context, profile)

    def load(self, packet: Packet) -> Any:
        """Validate metadata and construct a vector under the public context."""
        packet.check(self.session, self.profile.name, self.profile.capacity)
        cipher = backend().ckks_vector_from(self.context, packet.data)
        if cipher.size() != packet.length:
            raise ValueError("Ciphertext logical length mismatch")
        return cipher

    def export(self, cipher: Any) -> Packet:
        """Serialize a result and verify its supported size."""
        packet = Packet(self.session, self.profile.name, cipher.size(), cipher.serialize())
        packet.check(self.session, self.profile.name, self.profile.capacity)
        return packet
