"""PRP core packet format: fixed header, binary body, truncated HMAC-SHA256."""
import hmac
import struct

VERSION = 2
HELLO, LSP, ACK, ROUTES, ROUTES_ACK = range(1, 6)
HEADER = struct.Struct("!4sBBHIIQ")  # magic, version, type, length, router, domain, packet number
TAG = 16
MAX = 65000


def seal(key, kind, router, domain, seq, body, *, version=VERSION):
    if len(body) > MAX:
        raise ValueError("message too large")
    data = HEADER.pack(b"PRPc", version, kind, len(body), router, domain, seq) + body
    return data + hmac.digest(key, data, "sha256")[:TAG]


def open_(key, packet, *, expected_version=VERSION):
    """Authenticate first, then parse. Returns (kind, router, domain, seq, body)."""
    if len(packet) < HEADER.size + TAG:
        raise ValueError("truncated")
    data, tag = packet[:-TAG], packet[-TAG:]
    if not hmac.compare_digest(tag, hmac.digest(key, data, "sha256")[:TAG]):
        raise ValueError("authentication failed")
    magic, version, kind, length, router, domain, seq = HEADER.unpack_from(data)
    if magic != b"PRPc" or version != expected_version or length != len(data) - HEADER.size:
        raise ValueError("bad header")
    return kind, router, domain, seq, data[HEADER.size:]


# profile ID, send time, echoed time, echo hold us, session, echoed session, hello number, neighbor count
HELLO_BODY = struct.Struct("!IQQIQQIH")
LSP_HEAD = struct.Struct("!IQHHH")    # origin, sequence, lifetime s, links, prefixes
LINK = struct.Struct("!IIIIB")        # neighbor, delay us, loss ppm, bandwidth kbit/s, load level
PREFIX = struct.Struct("!IBIBB")      # network, length, metric, origin class, path length
U32 = struct.Struct("!I")
LSP_ID = struct.Struct("!IQ")


def pack_prefix(p):
    net, plen, metric, cls, path = p
    return PREFIX.pack(net, plen, metric, cls, len(path)) + b"".join(U32.pack(d) for d in path)


def unpack_prefixes(body, pos, count):
    out = []
    for _ in range(count):
        net, plen, metric, cls, n = PREFIX.unpack_from(body, pos)
        pos += PREFIX.size
        path = tuple(U32.unpack_from(body, pos + 4 * i)[0] for i in range(n))
        pos += 4 * n
        if plen > 32 or cls > 3:
            raise ValueError("bad prefix")
        out.append((net, plen, metric, cls, path))
    return out, pos


def pack_lsp(origin, seq, lifetime, links, prefixes):
    return (LSP_HEAD.pack(origin, seq, lifetime, len(links), len(prefixes))
            + b"".join(LINK.pack(*l) for l in links)
            + b"".join(pack_prefix(p) for p in prefixes))


def unpack_lsp(body):
    origin, seq, lifetime, nl, np_ = LSP_HEAD.unpack_from(body)
    pos = LSP_HEAD.size
    links = [LINK.unpack_from(body, pos + i * LINK.size) for i in range(nl)]
    prefixes, pos = unpack_prefixes(body, pos + nl * LINK.size, np_)
    if pos != len(body):
        raise ValueError("trailing bytes")
    return origin, seq, lifetime, links, prefixes
