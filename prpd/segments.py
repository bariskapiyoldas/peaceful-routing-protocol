"""PRP-07 experimental packet version 3. Authenticate each packet before assembly."""
import hashlib
import struct

from prpd import wire

SEGMENT = 6
CHUNK = 1100
MAX_MESSAGE = 512 * 1024
HEADER = struct.Struct("!BIH32s")  # original type, total bytes, zero-based index, digest
MAX_PENDING = 8
TIMEOUT = 2.0


def split(kind, body):
    if len(body) <= CHUNK:
        yield kind, body
        return
    if kind not in (wire.LSP, wire.ROUTES) or len(body) > MAX_MESSAGE:
        raise ValueError("unsupported segmented message")
    digest = hashlib.sha256(body).digest()
    for offset in range(0, len(body), CHUNK):
        header = HEADER.pack(kind, len(body), offset // CHUNK, digest)
        yield SEGMENT, header + body[offset:offset + CHUNK]


class Receiver:
    """One instance per interface. Never allocate using an unchecked length."""

    def __init__(self):
        self.pending = {}

    def expire(self, now):
        for key, (start, _) in list(self.pending.items()):
            if now - start >= TIMEOUT:
                del self.pending[key]

    def accept(self, expected, data, now):
        kind, size, index, digest = HEADER.unpack_from(data)
        piece = data[HEADER.size:]
        remaining = size - index * CHUNK
        if (kind != expected or not CHUNK < size <= MAX_MESSAGE or remaining <= 0
                or len(piece) != min(remaining, CHUNK)):
            raise ValueError("invalid segment")
        self.expire(now)
        key = kind, size, digest
        if key not in self.pending and len(self.pending) >= MAX_PENDING:
            raise ValueError("assembly limit")
        start, parts = self.pending.setdefault(key, (now, {}))
        if parts.setdefault(index, piece) != piece:
            del self.pending[key]
            raise ValueError("inconsistent duplicate")
        count = (size + CHUNK - 1) // CHUNK
        if len(parts) != count:
            return None
        del self.pending[key]
        body = b"".join(parts[i] for i in range(count))
        if hashlib.sha256(body).digest() != digest:
            raise ValueError("assembly digest mismatch")
        if kind == wire.LSP:
            if len(body) < wire.LSP_HEAD.size:
                raise ValueError("short LSP")
            life = int.from_bytes(body[12:14], "big")
            life = max(0, life - int(now - start))
            body = body[:12] + life.to_bytes(2, "big") + body[14:]
        return body
