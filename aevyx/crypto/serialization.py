"""Public session metadata and length-framed ciphertext envelopes."""
import json
from dataclasses import dataclass
from struct import Struct

_LENGTH = Struct("!I")


@dataclass(frozen=True)
class Packet:
    """Track a ciphertext's application-level session and logical shape."""

    session: str
    profile: str
    length: int
    data: bytes

    def encode(self) -> bytes:
        """Prefix native ciphertext bytes with a framed JSON header."""
        header = json.dumps(dict(session=self.session, profile=self.profile, length=self.length)).encode()
        return _LENGTH.pack(len(header)) + header + self.data

    @classmethod
    def decode(cls, payload: bytes) -> "Packet":
        """Parse and validate header fields and the presence of native data."""
        if len(payload) < _LENGTH.size:
            raise ValueError("Missing ciphertext header")
        size = _LENGTH.unpack_from(payload)[0]
        end = _LENGTH.size + size
        if not 1 <= size <= 4096 or end >= len(payload):
            raise ValueError("Invalid ciphertext envelope size")
        header = json.loads(payload[_LENGTH.size:end])
        if (not isinstance(header, dict) or set(header) != {"session", "profile", "length"}
                or type(header["session"]) is not str or type(header["profile"]) is not str
                or type(header["length"]) is not int or header["length"] < 1):
            raise ValueError("Invalid ciphertext metadata")
        return cls(**header, data=payload[end:])

    def check(self, session: str, profile: str, capacity: int) -> None:
        """Reject accidental cross-session, cross-profile or invalid-length use."""
        if self.session != session or self.profile != profile:
            raise ValueError("Ciphertext session or profile mismatch")
        if not 1 <= self.length <= capacity:
            raise ValueError("Ciphertext logical size exceeds session capacity")
