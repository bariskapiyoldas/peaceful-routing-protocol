"""Authenticated PRP local failure notifications over UDP.

Research-only wire experiment. HMAC-SHA256 authenticates a fixed-size
failure signal with monotonically increasing per-sender sequence numbers.
Receiver rejects replay, stale epochs, bad MACs and unknown links.
Not a standards-track packet format, key exchange or production security.
"""
import hashlib
import hmac
import json
import socket
import struct
from dataclasses import dataclass
from typing import Dict, FrozenSet, Tuple

Edge = Tuple[str, str]
MAX_DATAGRAM = 512
MAX_SEQ = (1 << 64) - 1


@dataclass(frozen=True)
class FailureSignal:
    sender: str
    epoch: int
    sequence: int
    edge: Edge


def _body(signal: FailureSignal) -> bytes:
    if (not signal.sender or len(signal.sender) > 64
            or signal.epoch < 0 or signal.epoch > MAX_SEQ
            or signal.sequence < 1 or signal.sequence > MAX_SEQ
            or len(signal.edge) != 2
            or any(not isinstance(x, str) or not x or len(x) > 64
                   for x in signal.edge)):

        raise ValueError("invalid signal")
    return json.dumps({"sender": signal.sender, "epoch": signal.epoch,
                       "seq": signal.sequence, "edge": list(signal.edge)},
                      sort_keys=True, separators=(",", ":")).encode("utf-8")


def encode(signal: FailureSignal, key: bytes) -> bytes:
    if len(key) < 16:
        raise ValueError("HMAC key too short")
    body = _body(signal)
    mac = hmac.digest(key, body, "sha256")
    datagram = struct.pack("!H", len(body)) + body + mac
    if len(datagram) > MAX_DATAGRAM:
        raise ValueError("signal exceeds MTU budget")
    return datagram


def decode(datagram: bytes, key: bytes) -> FailureSignal:
    if len(key) < 16 or len(datagram) < 35 or len(datagram) > MAX_DATAGRAM:
        raise ValueError("invalid signal length or key")
    body_size = struct.unpack("!H", datagram[:2])[0]
    if body_size != len(datagram) - 34:
        raise ValueError("malformed signal length")
    body, mac = datagram[2:-32], datagram[-32:]
    if not hmac.compare_digest(hmac.digest(key, body, "sha256"), mac):
        raise ValueError("signal authentication failed")
    try:
        obj = json.loads(body)
        if set(obj) != {"sender", "epoch", "seq", "edge"}:
            raise ValueError("unknown fields")
        if not isinstance(obj["epoch"], int) or isinstance(obj["epoch"], bool):
            raise ValueError("invalid epoch")
        if not isinstance(obj["seq"], int) or isinstance(obj["seq"], bool):
            raise ValueError("invalid sequence")
        if not isinstance(obj["edge"], list) or len(obj["edge"]) != 2:
            raise ValueError("invalid edge")
        if not isinstance(obj["sender"], str):
            raise ValueError("invalid sender")
        signal = FailureSignal(obj["sender"], obj["epoch"],
                               obj["seq"], tuple(obj["edge"]))
        if _body(signal) != body:
            raise ValueError("noncanonical payload")
        return signal
    except (KeyError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid signal payload") from exc


class FailureReceiver:
    """Fail-closed allowlist and replay fencing for authenticated signals."""

    def __init__(self, keys: Dict[str, bytes], edges: FrozenSet[Edge]):
        self.keys = dict(keys)
        self.edges = frozenset(edges)
        self.high_water: Dict[str, Tuple[int, int]] = {}

    def accept(self, datagram: bytes) -> FailureSignal:
        # Identify claimed sender only to select a key; never trust it until MAC.
        if len(datagram) < 35 or len(datagram) > MAX_DATAGRAM:
            raise ValueError("invalid datagram")
        size = struct.unpack("!H", datagram[:2])[0]
        if size != len(datagram) - 34:
            raise ValueError("malformed datagram")
        try:
            obj = json.loads(datagram[2:-32])
            sender = obj["sender"]
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError("unreadable sender") from exc
        if not isinstance(sender, str) or sender not in self.keys:
            raise ValueError("unknown sender")
        signal = decode(datagram, self.keys[sender])
        if signal.edge not in self.edges:
            raise ValueError("unapproved failed edge")
        previous = self.high_water.get(sender, (-1, -1))
        if (signal.epoch, signal.sequence) <= previous:
            raise ValueError("replayed or stale signal")
        self.high_water[sender] = (signal.epoch, signal.sequence)
        return signal


def send_signal(address: Tuple[str, int], signal: FailureSignal,
                key: bytes) -> None:
    """Send one authenticated datagram; caller handles retransmissions."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.sendto(encode(signal, key), address)
