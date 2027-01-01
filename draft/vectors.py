"""Test vectors shared by PRP drafts 07, 08 and 09."""
import ipaddress
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from prpd import metrics, trust, wire

LINK_KEY = bytes(range(32))
SEED = bytes([1]) * 32
ROUTER = int(ipaddress.IPv4Address("21.3.19.89"))  # example Router ID

def vectors():
    hello = wire.HELLO_BODY.pack(metrics.PROFILE_ID, 1_000_000, 0, 0, 0x1111111111111111, 0, 0, 1) + wire.U32.pack(2)
    hello = wire.seal(LINK_KEY, wire.HELLO, ROUTER, 65000, (1 << 32) + 1, hello)
    net = int(ipaddress.ip_address("10.0.1.0"))
    body = wire.pack_lsp(ROUTER, (1 << 32) + 1, 60, [(2, 1000, 0, 1000000, 0)], [(net, 24, 0, 0, ())])
    key = trust.private_key(SEED)
    lsp = trust.sign(key, 65000, body)
    from cryptography.hazmat.primitives import serialization as s
    public = key.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
    return hello.hex(), public.hex(), lsp.hex()
