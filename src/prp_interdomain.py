"""Small, deterministic inter-domain PRP path-vector research model.

No sockets, authentication, BGP compatibility, timers, or kernel route changes.
AS paths are represented origin-first; the local AS is appended on export.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from ipaddress import ip_network
from typing import Dict, Optional, Set, Tuple


@dataclass(frozen=True)
class Route:
    prefix: str
    origin_as: int
    as_path: Tuple[int, ...]
    next_hop: str
    local_pref: int = 100

    def __post_init__(self):
        object.__setattr__(self, "prefix", str(ip_network(self.prefix, strict=True)))
        if not self.as_path or self.as_path[0] != self.origin_as:
            raise ValueError("AS path must start with origin AS")
        if any(asn <= 0 for asn in self.as_path):
            raise ValueError("AS numbers must be positive")
        if self.local_pref < 0:
            raise ValueError("local preference must be nonnegative")


@dataclass
class Router:
    name: str
    asn: int
    peers: Set[str] = field(default_factory=set)
    origins: Set[str] = field(default_factory=set)
    import_deny: Set[str] = field(default_factory=set)
    # Candidate routes indexed by (prefix, neighbor); locally originated
    # routes use the special neighbor key "@local".
    candidates: Dict[Tuple[str, str], Route] = field(default_factory=dict)
    best: Dict[str, Route] = field(default_factory=dict)

    def originate(self, prefix: str) -> None:
        prefix = str(ip_network(prefix, strict=True))
        self.origins.add(prefix)
        self.candidates[(prefix, "@local")] = Route(
            prefix, self.asn, (self.asn,), self.name, 200
        )
        self.recompute()

    def recompute(self) -> bool:
        new: Dict[str, Route] = {}
        for (prefix, _), route in self.candidates.items():
            if prefix in self.import_deny and prefix not in self.origins:
                continue
            # Highest local preference, shortest path, then deterministic
            # next-hop and AS-path tie breaks. This is lab-only policy.
            old = new.get(prefix)
            rank = lambda r: (-r.local_pref, len(r.as_path), r.as_path, r.next_hop)
            if old is None or rank(route) < rank(old):
                new[prefix] = route
        changed = new != self.best
        self.best = new
        return changed


class Network:
    """Synchronous fixed-point test harness, not a distributed protocol."""

    def __init__(self):
        self.routers: Dict[str, Router] = {}

    def add(self, name: str, asn: int) -> Router:
        if name in self.routers or asn <= 0:
            raise ValueError("invalid or duplicate router")
        router = Router(name, asn)
        self.routers[name] = router
        return router

    def connect(self, a: str, b: str) -> None:
        if a == b:
            raise ValueError("self adjacency")
        self.routers[a].peers.add(b)
        self.routers[b].peers.add(a)

    def disconnect(self, a: str, b: str) -> None:
        self.routers[a].peers.discard(b)
        self.routers[b].peers.discard(a)
        for router, peer in ((self.routers[a], b), (self.routers[b], a)):
            for key in list(router.candidates):
                if key[1] == peer:
                    del router.candidates[key]
            router.recompute()

    def converge(self, max_rounds: int = 100) -> int:
        """Exchange selected paths until fixed point or reject nonconvergence.

        Each receiver replaces *all* candidates from each current peer per
        round. Split horizon is by neighbor; a route is not reflected to the
        neighbor it was learned from. AS-loop checks reject own-AS paths.
        """
        if max_rounds <= 0:
            raise ValueError("max_rounds must be positive")
        for round_no in range(1, max_rounds + 1):
            updates: Dict[str, Dict[Tuple[str, str], Route]] = {
                name: {} for name in self.routers
            }
            for sender_name, sender in sorted(self.routers.items()):
                for peer_name in sorted(sender.peers):
                    receiver = self.routers[peer_name]
                    for prefix, route in sender.best.items():
                        if route.next_hop == peer_name:
                            continue
                        # One ASN per traversed AS; same-AS routers may
                        # propagate without appending the ASN again.
                        path = route.as_path
                        if sender.asn != receiver.asn:
                            if path[-1] != sender.asn:
                                path = path + (sender.asn,)
                            if receiver.asn in path:
                                continue
                        # Keep the receiver's policy local; never transfer
                        # a sender's local preference across an AS boundary.
                        preference = route.local_pref if sender.asn == receiver.asn else 100
                        updates[peer_name][(prefix, sender_name)] = Route(
                            prefix, route.origin_as, path, sender_name, preference
                        )
            changed = False
            for name, router in self.routers.items():
                for key in list(router.candidates):
                    if key[1] != "@local":
                        del router.candidates[key]
                router.candidates.update(updates[name])
                changed |= router.recompute()
            if not changed:
                return round_no
        raise RuntimeError("model did not converge")
