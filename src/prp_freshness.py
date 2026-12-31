"""Bounded topology freshness profile. No transport or clock implementation.

Authenticated source identities and synchronized-clock error bounds are external
inputs. Expiring a route or measurement never releases an admission reservation.
"""
from dataclasses import dataclass

from src.prp_linkstate import LSA
from src.prp_multimetric import Link, Profile
from src.prp_exact_selection import SearchLimits, select_exact

MAX_UINT = (1 << 64) - 1


def require(ok, message="invalid freshness context"):
    if not ok:
        raise ValueError(message)


def uint(value):
    require(type(value) is int and 0 <= value <= MAX_UINT)
    return value


@dataclass(frozen=True)
class Probe:
    domain: str
    requester: str
    peer: str
    incarnation: int
    serial: int

    def __post_init__(self):
        require(all(type(value) is str and value for value in
                    (self.domain, self.requester, self.peer)))
        require(self.requester != self.peer and uint(self.incarnation) > 0 and
                uint(self.serial) > 0)


class Adjacencies:
    """One authenticated challenge outstanding per configured neighbor.

    A reply proves a round trip within the original local hold window, not
    current physical connectivity. Local clock units are monotonic ticks.
    """
    def __init__(self, domain, router, peers, incarnation, hold):
        self.peers = frozenset(peers)
        require(type(domain) is str and bool(domain) and type(router) is str and
                bool(router) and router not in self.peers and
                all(type(p) is str and p for p in self.peers))
        require(uint(incarnation) > 0 and uint(hold) > 0)
        self.domain, self.router, self.incarnation, self.hold = domain, router, incarnation, hold
        self.now = 0
        self.serial = 0
        self.pending = {}
        self.deadlines = {}

    def advance(self, now):
        require(uint(now) >= self.now, "monotonic time rollback")
        self.now = now

    def issue(self, peer):
        require(peer in self.peers)
        item = self.pending.get(peer)
        if item is not None and self.now < item[1]:
            return item[0]  # same challenge and original expiry
        require(self.serial < MAX_UINT and self.now <= MAX_UINT - self.hold)
        self.serial += 1
        probe = Probe(self.domain, self.router, peer, self.incarnation, self.serial)
        self.pending[peer] = (probe, self.now + self.hold)
        return probe

    def receive_echo(self, authenticated_peer, probe):
        item = self.pending.get(authenticated_peer)
        if (not isinstance(probe, Probe) or item is None or
                self.now >= item[1] or item[0] != probe):
            return False
        del self.pending[authenticated_peer]
        self.deadlines[authenticated_peer] = item[1]
        return True

    def down(self, peer):
        require(peer in self.peers)
        self.pending.pop(peer, None)
        self.deadlines.pop(peer, None)

    def live(self):
        return frozenset(peer for peer, until in self.deadlines.items() if self.now < until)


def echo(probe, authenticated_requester, *, domain, receiver):
    """Only the configured peer returns the unchanged challenge.

    Authentication and authorization of the direct channel are external.
    """
    require(isinstance(probe, Probe) and probe.domain == domain and
            probe.requester == authenticated_requester and probe.peer == receiver and
            probe.requester != probe.peer and uint(probe.incarnation) > 0 and
            uint(probe.serial) > 0)
    return probe


@dataclass(frozen=True)
class TimedLSA:
    domain: str
    lsa: LSA
    issued_at: int

    def __post_init__(self):
        require(type(self.domain) is str and bool(self.domain) and isinstance(self.lsa, LSA))
        uint(self.issued_at)
        uint(self.lsa.incarnation)
        require(self.lsa.incarnation > 0 and uint(self.lsa.sequence) > 0)
        require(type(self.lsa.origin) is str and bool(self.lsa.origin) and
                type(self.lsa.links) is tuple)
        require(tuple(sorted(self.lsa.links, key=lambda l: l.target)) == self.lsa.links,
                "noncanonical link order")
        for link in self.lsa.links:
            require(isinstance(link, Link) and type(link.target) is str and bool(link.target))
            for value in (link.capacity_kbps, link.load_kbps, link.delay_us,
                          link.loss_ppm, link.mtu, link.jitter_us, link.measured_round):
                uint(value)
            require(link.measured_round <= self.issued_at, "future measurement at origin")

    @property
    def version(self):
        return self.lsa.incarnation, self.lsa.sequence


class LeasedDatabase:
    """Full per-origin snapshots, bounded by provisioned origins and link count.

    For each origin retain its highest accepted record even after expiry.
    A conflicting equal version isolates that origin until a strictly newer
    incarnation. The version/consistency state must survive restart or the
    receiver must undergo an external trusted resynchronization.
    """
    def __init__(self, domain, router, members, *, error, lifetime, metric_age):
        self.members = frozenset(members)
        require(type(domain) is str and bool(domain) and router in self.members and all(
            type(m) is str and m for m in self.members))
        require(uint(lifetime) > 2 * uint(error) and uint(metric_age) > 2 * error)
        self.domain, self.router = domain, router
        self.error, self.lifetime, self.metric_age = error, lifetime, metric_age
        self.now = 0
        self.synchronized = False
        self.latest = {}
        self.usable = set()
        self.conflict = {}

    def advance(self, now, *, synchronized):
        require(type(synchronized) is bool)
        if uint(now) < self.now:
            # A clock rollback is itself loss of the assumed error bound.
            self.synchronized = False
            self.usable.clear()
            raise ValueError("synchronized clock rollback")
        self.now = now
        self.synchronized = synchronized
        if not synchronized:
            self.usable.clear()
        else:
            self.usable = {origin for origin in self.usable
                           if self._fresh(self.latest[origin].issued_at, self.lifetime)}

    def _fresh(self, issued_at, limit):
        delta = self.now - issued_at
        return self.synchronized and -2 * self.error <= delta and delta + 2 * self.error < limit

    def receive(self, authenticated_origin, record):
        require(self.synchronized, "clock bound unavailable")
        require(isinstance(record, TimedLSA) and record.domain == self.domain and
                authenticated_origin == record.lsa.origin and authenticated_origin in self.members)
        require(all(link.target in self.members for link in record.lsa.links))
        require(self.now - record.issued_at >= -2 * self.error, "impossible origin timestamp")
        origin = authenticated_origin
        previous = self.latest.get(origin)
        if previous is not None:
            if record.version < previous.version:
                return False
            if record.version == previous.version:
                if record != previous:
                    self.conflict[origin] = record.lsa.incarnation
                    self.usable.discard(origin)
                    raise ValueError("conflicting origin version")
                return False
        blocked_incarnation = self.conflict.get(origin, 0)
        if record.lsa.incarnation <= blocked_incarnation:
            return False
        self.conflict.pop(origin, None)
        self.latest[origin] = record
        self.usable.discard(origin)
        if self._fresh(record.issued_at, self.lifetime):
            self.usable.add(origin)
            return True
        # An authenticated higher version is still evidence that the old one
        # has been superseded, even if the new one cannot be used.
        return False

    def advertise(self, sequence, incarnation, links, adjacencies):
        """Construct a local full snapshot using only live local adjacencies.

        Require an actual metric measurement time; omit stale samples.
        A withdrawal is represented by an empty tuple of links.
        """
        require(self.synchronized and adjacencies.domain == self.domain and
                adjacencies.router == self.router and adjacencies.incarnation == incarnation)
        live = adjacencies.live()
        # Validate input before dropping unavailable measurements; omission of
        # a stale link must not prevent withdrawal of a different failed link.
        supplied = TimedLSA(self.domain, LSA(self.router, sequence, tuple(sorted(links, key=lambda l: l.target)),
                                            incarnation), self.now)
        require(all(link.target in self.members for link in supplied.lsa.links))
        record = TimedLSA(self.domain, LSA(self.router, sequence, tuple(
            sorted((link for link in supplied.lsa.links if link.target in live and
                    self._fresh(link.measured_round, self.metric_age)),
                   key=lambda l: l.target)), incarnation), self.now)
        require(self.receive(self.router, record), "local version must increase")
        return record

    def topology(self, adjacencies):
        require(adjacencies.domain == self.domain and adjacencies.router == self.router)
        if (not self.synchronized or self.router not in self.usable or
                self.latest[self.router].lsa.incarnation != adjacencies.incarnation):
            return {}
        links = {(link.source, link.target):link for origin in self.usable
                 for link in self.latest[origin].lsa.links
                 if self._fresh(link.measured_round, self.metric_age)}
        live = adjacencies.live()
        return {edge:link for edge,link in links.items()
                if (edge[1], edge[0]) in links and
                (edge[0] != self.router or edge[1] in live) and
                (edge[1] != self.router or edge[0] in live)}

    def select(self, target, demand_kbps, packet_octets, adjacencies, *, profile=Profile(),
               limits=SearchLimits()):
        # Metric freshness was evaluated with the error bound, not receipt age.
        require(profile.max_measurement_age_rounds is None,
                "use explicit bounded-clock metric age for this profile")
        return select_exact(self.topology(adjacencies), self.router, target,
                            demand_kbps, packet_octets, profile=profile,
                            limits=limits).evaluation
