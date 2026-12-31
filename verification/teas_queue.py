"""Observe UDP payloads pending in an old loopback socket after a path switch."""
import json
import socket
import struct
from contextlib import ExitStack

PAYLOAD = 1000


def packet(seq):
    return struct.pack("!I", seq).ljust(PAYLOAD, b"x")


def trial(count=16, missing=None, duplicate=None):
    if not 1 <= count <= 32:
        raise ValueError("trial size outside the lab envelope")
    with ExitStack() as stack:
        def endpoint():
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind(("127.0.0.1", 0))
            sock.settimeout(2)
            return sock

        old, new, source = endpoint(), endpoint(), endpoint()
        sent = [i for i in range(count) if i != missing]
        if duplicate is not None:
            if duplicate not in sent:
                raise ValueError("duplicate must identify a delivered packet")
            sent.insert(0, duplicate)
        for seq in sent:
            source.sendto(packet(seq), old.getsockname())
        # New path delivers before the old socket is serviced.
        source.sendto(packet(count), new.getsockname())
        if new.recv(PAYLOAD + 1) != packet(count):
            raise RuntimeError("unexpected new payload")
        if sent and old.recv(PAYLOAD + 1, socket.MSG_PEEK) != packet(sent[0]):
            raise RuntimeError("old data absent at the switch")
        seen = set()
        for _ in sent:
            payload = old.recv(PAYLOAD + 1)
            seq = struct.unpack("!I", payload[:4])[0]
            if seq >= count or payload != packet(seq):
                raise RuntimeError("invalid payload")
            seen.add(seq)
        return dict(selected="new", expected=count, old_reads_after_switch=len(sent),
                    unique=len(seen), unconfirmed_bytes=(count-len(seen))*PAYLOAD,
                    complete=len(seen) == count)


def campaign():
    return {name: trial(**options) for name, options in (
        ("normal", {}), ("withheld", {"missing": 3}),
        ("same_count", {"missing": 3, "duplicate": 4}))}


if __name__ == "__main__":
    print(json.dumps(campaign(), indent=2, sort_keys=True))
