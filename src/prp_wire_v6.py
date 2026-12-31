"""Experimental PRP v6 lab wire envelope and adjacency FSM.

Not a registered transport or interoperable production routing protocol.
"""
import hashlib
import hmac
import json
import struct
from dataclasses import dataclass

MAGIC = b"PRP6"
VERSION = 1
HELLO, SUMMARY, REQUEST, UPDATE, ACK, WITHDRAW = range(1, 7)
KINDS = {HELLO, SUMMARY, REQUEST, UPDATE, ACK, WITHDRAW}
HEADER = struct.Struct("!4sBBHQQQQ")
TAG_LEN = 32
MAX_BODY = 4096
DOWN, INIT, SYNC, FULL = "DOWN", "INIT", "SYNC", "FULL"


def encode(key, area, sender, recipient, incarnation, sequence, kind, body):
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("invalid authentication key")
    if kind not in KINDS or any(not isinstance(n, int) or isinstance(n, bool) or not 0 <= n < 2**64
                                 for n in (area, sender, recipient, incarnation, sequence)):
        raise ValueError("invalid header")
    if not isinstance(body, dict):
        raise ValueError("body must be an object")
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                     allow_nan=False).encode("ascii")
    if len(raw) > MAX_BODY:
        raise ValueError("oversized body")
    header = HEADER.pack(MAGIC, VERSION, kind, len(raw), area, sender, recipient, incarnation)
    packet = header + struct.pack("!Q", sequence) + raw
    return packet + hmac.new(key, packet, hashlib.sha256).digest()


def decode(key, packet, area, sender, recipient):
    if not isinstance(key, bytes) or len(key) < 32 or not isinstance(packet, bytes):
        raise ValueError("invalid input")
    if len(packet) < HEADER.size + 8 + TAG_LEN:
        raise ValueError("truncated frame")
    header = packet[:HEADER.size]
    magic, version, kind, size, a, src, dst, incarnation = HEADER.unpack(header)
    expected = HEADER.size + 8 + size + TAG_LEN
    if (magic, version) != (MAGIC, VERSION) or kind not in KINDS or size > MAX_BODY or len(packet) != expected:
        raise ValueError("invalid frame")
    if (a, src, dst) != (area, sender, recipient):
        raise ValueError("wrong scope")
    if not hmac.compare_digest(hmac.new(key, packet[:-TAG_LEN], hashlib.sha256).digest(),
                               packet[-TAG_LEN:]):
        raise ValueError("authentication failed")
    sequence = struct.unpack("!Q", packet[HEADER.size:HEADER.size + 8])[0]
    raw = packet[HEADER.size + 8:-TAG_LEN]
    try:
        body = json.loads(raw)
        if not isinstance(body, dict) or json.dumps(body, sort_keys=True, separators=(",", ":"),
                                                      ensure_ascii=True, allow_nan=False).encode("ascii") != raw:
            raise ValueError("noncanonical body")
    except (UnicodeError, ValueError, TypeError) as exc:
        raise ValueError("invalid body") from exc
    return incarnation, sequence, kind, body


@dataclass
class NeighborSession:
    area: int
    local: int
    peer: int
    key: bytes
    state: str = DOWN
    incarnation: int = -1
    sequence: int = -1
    last_seen: int = -1
    summarized: bool = False

    def receive(self, packet, now):
        if not isinstance(now, int) or now < 0 or now < self.last_seen:
            raise ValueError("nonmonotonic logical time")
        incarnation, seq, kind, body = decode(self.key, packet, self.area, self.peer, self.local)
        if incarnation < self.incarnation or (incarnation == self.incarnation and seq <= self.sequence):
            raise ValueError("stale or replayed frame")
        # Work on copies: a rejected frame must not change the adjacency.
        restarted = incarnation > self.incarnation
        state = DOWN if restarted else self.state
        summarized = False if restarted else self.summarized
        if kind == HELLO:
            # A HELLO that does not list us is one-way (INIT). It is accepted,
            # otherwise two honest speakers could never start an adjacency.
            if body.get("sees") != self.local:
                state, summarized = INIT, False
            elif state in (DOWN, INIT):
                state = SYNC
        elif state == DOWN:
            raise ValueError("HELLO required")
        elif state == INIT:
            raise ValueError("bidirectional HELLO required")
        elif kind == SUMMARY:
            generation = body.get("generation")
            if type(generation) is not int or generation < 0:
                raise ValueError("invalid database generation")
            summarized = True
        elif state == SYNC and kind == ACK:
            if not summarized:
                raise ValueError("database summary required")
            if body.get("synchronized") is not True:
                raise ValueError("synchronization not confirmed")
            state = FULL
        elif state == SYNC and kind == WITHDRAW:
            raise ValueError("synchronization incomplete")
        self.state, self.summarized = state, summarized
        self.incarnation, self.sequence, self.last_seen = incarnation, seq, now
        return self.state

    def expire(self, now, dead_interval):
        if not isinstance(now, int) or not isinstance(dead_interval, int) or dead_interval <= 0:
            raise ValueError("invalid timer")
        if self.last_seen >= 0 and now - self.last_seen >= dead_interval:
            self.state, self.summarized = DOWN, False
            return True
        return False
