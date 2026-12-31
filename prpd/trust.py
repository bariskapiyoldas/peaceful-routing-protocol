"""Origin authentication for link-state advertisements, and the boot counter."""
import ipaddress
import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

SIGNATURE = 64
LABEL = b"PRP-LSP-2\x00"


def router_id(value):
    """A Router ID given as a number or in dotted form, such as "21.3.19.89"."""
    if isinstance(value, str) and "." in value:
        return int(ipaddress.IPv4Address(value))
    return int(value)


def signed_input(domain, body):
    """The octets that are signed: the LSP body with its mutable lifetime set to zero."""
    return LABEL + domain.to_bytes(4, "big") + body[:12] + b"\x00\x00" + body[14:]


def sign(private, domain, body):
    return body + private.sign(signed_input(domain, body))


def private_key(seed):
    return Ed25519PrivateKey.from_private_bytes(seed)


class Directory:
    """Who may originate what. Provisioned by the operator, identical on all routers."""

    def __init__(self, routers, route_origins=()):
        self.entries = {}
        self.origins = []
        for o in route_origins:
            net = ipaddress.ip_network(o["prefix"])
            self.origins.append((net, int(o.get("max_length", net.prefixlen)), int(o["domain"])))
        for rid, e in routers.items():
            self.entries[router_id(rid)] = (
                tuple(Ed25519PublicKey.from_public_bytes(bytes.fromhex(k)) for k in e["keys"]),
                tuple(ipaddress.ip_network(p) for p in e.get("prefixes", ())),
                bool(e.get("border", False)))

    def route_allowed(self, net, plen, origin_domain):
        """Origin validation as in RFC 6811: a covered route needs a matching entry."""
        covered = False
        for allowed, max_length, domain in self.origins:
            if plen >= allowed.prefixlen and ipaddress.ip_network((net, plen)).subnet_of(allowed):
                covered = True
                if domain == origin_domain and plen <= max_length:
                    return True
        return not covered

    def check(self, domain, origin, body, signature, prefixes):
        """Raise ValueError unless origin signed body and may claim these prefixes."""
        if origin not in self.entries:
            raise ValueError("unknown origin")
        keys, allowed, border = self.entries[origin]
        data = signed_input(domain, body)
        for key in keys:  # more than one during a key change
            try:
                key.verify(signature, data)
                break
            except InvalidSignature:
                pass
        else:
            raise ValueError("bad origin signature")
        for net, plen, _metric, cls, path in prefixes:
            if cls == 0 and not path:
                claimed = ipaddress.ip_network((net, plen))
                if not any(claimed.subnet_of(a) for a in allowed):
                    raise ValueError("prefix not authorized for origin")
            elif not border:
                raise ValueError("origin may not announce external routes")


def next_boot(path, now):
    """Return a boot number larger than any used before, durable before it is returned."""
    try:
        with open(path) as f:
            previous = int(f.read().strip())
    except FileNotFoundError:
        previous = 0
    boot = max(previous + 1, int(now))
    if boot >= 2**32:
        raise ValueError("boot counter exhausted")
    temporary = path + ".new"
    with open(temporary, "w") as f:
        f.write(f"{boot}\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, path)
    directory = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return boot
