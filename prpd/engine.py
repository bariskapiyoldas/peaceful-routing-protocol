"""PRP protocol engine. It performs no I/O: the caller supplies time and packets.

Intra-domain: authenticated neighbors, reliable link-state flooding, SPF per
traffic class, precomputed loop-free alternates.
Inter-domain: path-vector routes with customer/peer/provider policy.
"""
from collections import OrderedDict, deque
import ipaddress
import random as _random
import secrets
from dataclasses import dataclass, field

from prpd import metrics, segments, spf, trust, wire

# origin class: local, learned from customer, peer, provider. Lower is preferred.
LOCAL, CUSTOMER, PEER, PROVIDER = range(4)
MAX_PATH = 32               # domains in an accepted path
RETRY_MIN, RETRY_MAX = 0.1, 1.0     # LSP and ROUTES retransmission, doubling
ORIGINATE_BURST, ORIGINATE_RATE = 10, 1.0   # own LSPs at once, then per second
SEGMENT_RATE, SEGMENT_BURST = 2000, 64     # segments per second and at once, per interface
LOAD_HOLD, LOAD_HOLD_MAX = 30.0, 1920.0     # wait before a load level may fall
SEGMENT_WINDOW = 1024                  # how far behind the newest a segment may arrive
VERIFY_RATE, VERIFY_BURST = 500, 1000  # signature checks per second and at once, per interface
RELATIONS = {"customer": CUSTOMER, "peer": PEER, "provider": PROVIDER}


@dataclass
class Interface:
    name: str
    key: bytes
    bandwidth_kbps: int = 1_000_000
    external: str = ""          # "", "customer", "peer" or "provider"
    delay_us: int = 0           # nonzero overrides measurement
    accept_keys: tuple = ()     # further link keys accepted during a key change
    max_prefixes: int = 1000    # a border neighbor sending more has all its routes ignored
    sync_window: int = 8  # maximum distinct origins awaiting initial database ACKs
    sync_queue: OrderedDict = field(default_factory=OrderedDict, init=False)
    sync_active: set = field(default_factory=set, init=False)
    segment_rate: int = SEGMENT_RATE     # version 3 pacing; 0 sends without pacing
    segment_queue: deque = field(default_factory=deque, init=False)
    segment_tokens: float = SEGMENT_BURST
    segment_at: float = 0.0
    # receive window for SEGMENT packets, restarted each time the adjacency reaches FULL
    seg_floor: int | None = None
    seg_high: int = 0
    seg_seen: set = field(default_factory=set, init=False)
    # state
    up: bool = True
    neighbor: int = 0
    neighbor_domain: int = 0
    address: str = ""           # neighbor next-hop address
    state: str = "DOWN"         # DOWN, INIT, FULL
    last_heard: float = -1.0
    echo_time: int = 0
    echo_at: float = 0.0
    rtt_us: float = 0.0
    hellos: list = field(default_factory=list)  # packet loss samples
    hello_seq: int = -1          # neighbor's last hello number
    tx_seq: int = 0
    hello_tx: int = 0
    session: int = 0             # random; replaced whenever we drop the adjacency
    peer_session: int = -1
    load: int = 0
    load_hold: float = LOAD_HOLD
    load_raised_at: float = -1e9
    load_lowered_at: float = -1e9
    load_quiet_since: float = -1.0
    advertised: tuple = ()
    advertised_at: float = -1e9
    learned: dict = field(default_factory=dict)  # external routes from this neighbor
    routes_version: int = 0
    routes_acked: int = 0
    routes_seen: int = -1
    routes_sent_at: float = -1e9
    routes_retry: float = RETRY_MIN
    verify_tokens: float = VERIFY_BURST
    verify_at: float = 0.0
    sent_table: tuple = ()


@dataclass
class Lsp:
    seq: int
    expires: float
    links: list
    prefixes: list
    raw: bytes


class Router:
    def __init__(self, router_id, domain, interfaces, prefixes=(), *, boot, send, install,
                 signing_key, directory, random=lambda: secrets.randbits(64),
                 hello=0.05, dead=0.2, lifetime=60, min_metric_interval=5.0, packet_version=2,
                 load_metric=False, jitter=_random.random,
                 local_delay=0.0):
        if packet_version not in (2, 3):
            raise ValueError("unsupported packet version")
        self.packet_version = packet_version
        self.load_metric, self.jitter = load_metric, jitter
        if not 0 <= local_delay <= 10:
            raise ValueError("local_delay must be between 0 and 10 seconds")
        self.local_delay, self.delay_until, self.delay_edge = local_delay, None, set()
        self.originate_tokens, self.originate_at = ORIGINATE_BURST, 0.0
        self.originate_pending = False
        self.assembly = {}
        if not 0 < router_id < 2**32 or not 0 < domain < 2**32 or dead < 2 * hello:
            raise ValueError("bad configuration")
        self.id, self.domain = router_id, domain
        self.interfaces = {i.name: i for i in interfaces}
        for link in self.interfaces.values():
            if type(link.sync_window) is not int or link.sync_window < 1:
                raise ValueError("sync_window must be a positive integer")
        self.prefixes = [self._prefix(p) for p in prefixes]
        if packet_version == 3:
            self.assembly = {name: segments.Receiver() for name in self.interfaces}
        self.send_raw, self.install = send, install
        self.hello_interval, self.dead, self.lifetime = hello, dead, lifetime
        self.min_metric_interval = min_metric_interval
        # boot must increase across restarts; it fences old packets and LSPs.
        self.signing_key, self.directory, self.random = signing_key, directory, random
        for i in self.interfaces.values():
            i.tx_seq, i.session = boot << 32, random()
        self.highwater = {}   # (interface, neighbor) -> last packet number, never reset
        self.lsp_seq = boot << 32
        self.lsdb = {}
        self.unacked = {}     # (interface, origin) -> (time last sent, wait before next)
        self.fib = {}         # class -> {prefix: tuple of (next hop address, interface)}
        self.backup = {}      # class -> {prefix: (address, interface)}
        self.next_hello = 0.0
        self.refresh_at = 0.0
        self.spf_at = None
        self.spf_hold = 0.01
        self.last_spf = -1e9
        self.stats = {"rejected": 0, "spf": 0, "lfa_switch": 0,
                      "over_limit": 0, "bad_origin": 0, "truncated": 0, "rate_limited": 0, "deferred": 0}

    @staticmethod
    def _prefix(text):
        n = ipaddress.ip_network(text)
        return int(n.network_address), n.prefixlen

    def _jittered(self, interval):
        """Shorten by up to a quarter, so that routers do not send in step."""
        return interval * (1 - 0.25 * self.jitter())

    # ---- sending ---------------------------------------------------------
    def _send(self, itf, kind, body):
        if not itf.up:
            return
        packets = segments.split(kind, body) if self.packet_version == 3 else [(kind, body)]
        if self.packet_version == 3 and itf.segment_rate and len(body) > segments.CHUNK:
            packets = list(packets)
            digest = packets[0][1][:segments.HEADER.size]
            # A retransmission does not queue a second copy of what is still waiting.
            if not any(p[:segments.HEADER.size] == digest for _, p in itf.segment_queue):
                itf.segment_queue.extend(packets)
                self._drain(itf)
            return
        for code, payload in packets:
            self._transmit(itf, code, payload)

    def _transmit(self, itf, code, payload):
        # The packet number is assigned here, so queued segments stay in order with HELLOs.
        itf.tx_seq += 1
        self.send_raw(itf.name, wire.seal(itf.key, code, self.id, self.domain, itf.tx_seq,
                                          payload, version=self.packet_version))

    def _drain(self, itf):
        while itf.segment_queue and itf.segment_tokens >= 1:
            itf.segment_tokens -= 1
            self._transmit(itf, *itf.segment_queue.popleft())

    def _send_hello(self, itf, now):
        seen = [itf.neighbor] if itf.neighbor else []
        hold = int((now - itf.echo_at) * 1e6) if itf.echo_time else 0
        body = wire.HELLO_BODY.pack(metrics.PROFILE_ID, int(now * 1e6), itf.echo_time,
                                    min(hold, 2**32 - 1), itf.session, max(itf.peer_session, 0),
                                    itf.hello_tx % 2**32, len(seen))
        itf.hello_tx += 1
        self._send(itf, wire.HELLO, body + b"".join(wire.U32.pack(s) for s in seen))

    def _full(self, external=False):
        return [i for i in self.interfaces.values()
                if i.state == "FULL" and i.up and bool(i.external) == external]

    def _lsp_bytes(self, origin, now):
        """The stored LSP with its remaining lifetime, so old copies cannot be revived."""
        lsp = self.lsdb[origin]
        body = bytearray(lsp.raw)
        remaining = max(0, min(self.lifetime, int(lsp.expires - now + 0.999)))
        body[12:14] = remaining.to_bytes(2, "big")
        return bytes(body)

    def _flood(self, origin, now, exclude=None):
        for itf in self._full():
            if itf.name != exclude:
                self._send_lsp(itf, origin, now)

    def _fill_sync_window(self, itf, now):
        """Only initial copies wait for credit. Live floods bypass the queue."""
        while itf.sync_queue and len(itf.sync_active) < itf.sync_window:
            origin, _ = itf.sync_queue.popitem(last=False)
            current = self.lsdb.get(origin)
            if current is None or current.expires <= now:
                continue
            itf.sync_active.add(origin)
            self._send_lsp(itf, origin, now)

    def _finish_lsp(self, itf, origin, now):
        self.unacked.pop((itf.name, origin), None)
        itf.sync_queue.pop(origin, None)
        if origin in itf.sync_active:
            itf.sync_active.remove(origin)
            self._fill_sync_window(itf, now)

    def _send_lsp(self, itf, origin, now):
        itf.sync_queue.pop(origin, None)
        self.unacked[(itf.name, origin)] = (now, self._jittered(RETRY_MIN))
        self._send(itf, wire.LSP, self._lsp_bytes(origin, now))

    # ---- own link state --------------------------------------------------
    def _measure(self, itf):
        delay = itf.delay_us or int(itf.rtt_us / 2) or 100
        loss = 0
        if len(itf.hellos) >= 20:
            loss = int(1_000_000 * itf.hellos.count(0) / len(itf.hellos))
        return metrics.quantize(delay, loss, itf.bandwidth_kbps) + (itf.load,)

    def set_utilization(self, name, utilization, now):
        """Load moves traffic, and moved traffic changes load. Raise at once, lower slowly.

        A level falls one step only after utilization has stayed below it for load_hold.
        Each time it rises again soon after falling, load_hold doubles.
        """
        if not self.load_metric:
            return
        itf = self.interfaces[name]
        target = metrics.load_level(utilization, itf.load)
        if target > itf.load:
            if now - itf.load_lowered_at < 2 * itf.load_hold:
                itf.load_hold = min(itf.load_hold * 2, LOAD_HOLD_MAX)
            elif now - itf.load_raised_at > 4 * itf.load_hold:
                itf.load_hold = LOAD_HOLD
            itf.load, itf.load_raised_at, itf.load_quiet_since = target, now, -1.0
        elif target == itf.load:
            itf.load_quiet_since = -1.0
        elif itf.load_quiet_since < 0:
            itf.load_quiet_since = now
        elif now - itf.load_quiet_since >= itf.load_hold:
            itf.load, itf.load_lowered_at, itf.load_quiet_since = itf.load - 1, now, -1.0

    def _significant(self, itf, new, now):
        """Re-advertise a metric only for a real change, and not too often."""
        if not itf.advertised:
            return True
        old_cost = [metrics.cost(c, *itf.advertised) for c in metrics.CLASSES]
        new_cost = [metrics.cost(c, *new) for c in metrics.CLASSES]
        changed = any(abs(a - b) > max(100, a // 5) for a, b in zip(old_cost, new_cost))
        return changed and now - itf.advertised_at >= self.min_metric_interval

    def originate(self, now):
        """Send our LSP now, or as soon as the rate limit allows."""
        self.originate_tokens = min(ORIGINATE_BURST,
                                    self.originate_tokens + max(0.0, now - self.originate_at) * ORIGINATE_RATE)
        self.originate_at = now
        if self.originate_tokens < 1:
            if not self.originate_pending:
                self.stats["deferred"] += 1
            self.originate_pending = True
            return
        self.originate_tokens -= 1
        self.originate_pending = False
        links = []
        for itf in self._full():
            new = self._measure(itf)
            if self._significant(itf, new, now):
                itf.advertised, itf.advertised_at = new, now
            links.append((itf.neighbor,) + itf.advertised)
        entries = [(net, plen, 0, LOCAL, ()) for net, plen in self.prefixes]
        entries += [(net, plen, 0, cls, path) for (net, plen), (cls, path, _) in
                    sorted(self._best_external().items())]
        entries = self._fit(entries, wire.LSP_HEAD.size + wire.LINK.size * len(links) + trust.SIGNATURE)
        self.lsp_seq += 1
        body = wire.pack_lsp(self.id, self.lsp_seq, self.lifetime, links, entries)
        raw = trust.sign(self.signing_key, self.domain, body)
        self.lsdb[self.id] = Lsp(self.lsp_seq, now + self.lifetime, links, entries, raw)
        self.refresh_at = now + self._jittered(self.lifetime / 3)
        self._flood(self.id, now)
        self._schedule(now)

    def _fit(self, entries, used):
        """Keep what fits in one message. Local prefixes come first in entries."""
        limit = segments.MAX_MESSAGE if self.packet_version == 3 else wire.MAX
        for count, entry in enumerate(entries):
            used += wire.PREFIX.size + wire.U32.size * len(entry[4])
            if used > limit:
                self.stats["truncated"] += len(entries) - count
                return entries[:count]
        return entries

    def _best_external(self):
        best = {}
        for itf in self._full(external=True):
            cls = RELATIONS[itf.external]
            for prefix, path in itf.learned.items():
                if prefix not in best or (cls, len(path), path) < (best[prefix][0], len(best[prefix][1]), best[prefix][1]):
                    best[prefix] = (cls, path, itf.name)
        return best

    # ---- receiving -------------------------------------------------------
    def receive(self, name, packet, source, now):
        itf = self.interfaces[name]
        if not itf.up:
            return
        try:
            kind, router, domain, seq, body = self._open(itf, packet)
            if not router or not domain:
                raise ValueError("zero Router ID or domain")
            segment = self.packet_version == 3 and kind == segments.SEGMENT
            if router == self.id or not segment and seq <= self.highwater.get((name, router), -1):
                raise ValueError("own or replayed packet")
            if (domain != self.domain) != bool(itf.external):
                raise ValueError("domain does not match interface role")
            if self.packet_version == 3:
                if kind == segments.SEGMENT:
                    if router != itf.neighbor or itf.state != "FULL" or domain != itf.neighbor_domain:
                        raise ValueError("segment outside adjacency")
                    self._check_segment_number(itf, seq)
                    kind = wire.ROUTES if itf.external else wire.LSP
                    body = self.assembly[name].accept(kind, body, now)
                    self._note_segment_number(itf, seq)
                    if body is None:
                        return
                elif len(body) > segments.CHUNK:
                    raise ValueError("unsegmented oversized body")
            if kind == wire.HELLO:
                self._on_hello(itf, router, domain, body, source, now)
            elif router != itf.neighbor or itf.state != "FULL":
                raise ValueError("no adjacency")
            elif kind == wire.LSP and not itf.external:
                self._on_lsp(itf, body, now)
            elif kind == wire.ACK and not itf.external:
                origin, acked = wire.LSP_ID.unpack(body)
                if ((name, origin) in self.unacked and origin in self.lsdb
                        and self.lsdb[origin].seq <= acked):
                    self._finish_lsp(itf, origin, now)
            elif kind == wire.ROUTES and itf.external:
                self._on_routes(itf, body, now)
            elif kind == wire.ROUTES_ACK and itf.external:
                zero, acked = wire.LSP_ID.unpack(body)
                if zero:
                    raise ValueError("bad ROUTES_ACK")
                if acked <= itf.routes_version:  # never one we have not sent
                    itf.routes_acked = max(itf.routes_acked, acked)
            else:
                raise ValueError("unexpected message")
            if not segment:  # segments have their own window and do not hold others back
                self.highwater[(name, router)] = seq
            if kind == wire.HELLO and itf.state == "FULL" and itf.seg_floor is None:
                itf.seg_floor = itf.seg_high = seq
        except (ValueError, KeyError, IndexError, wire.struct.error):
            self.stats["rejected"] += 1

    @staticmethod
    def _check_segment_number(itf, seq):
        """Segments are sent in bursts, so a link that reorders would otherwise lose most of them.

        Accept each number once, above the HELLO that opened the adjacency and
        no further than the window behind the newest segment.
        """
        if (itf.seg_floor is None or seq <= max(itf.seg_floor, itf.seg_high - SEGMENT_WINDOW)
                or seq in itf.seg_seen):
            raise ValueError("replayed or too old segment")

    @staticmethod
    def _note_segment_number(itf, seq):
        itf.seg_seen.add(seq)
        itf.seg_high = max(itf.seg_high, seq)
        if len(itf.seg_seen) > 2 * SEGMENT_WINDOW:
            itf.seg_seen = {n for n in itf.seg_seen if n > itf.seg_high - SEGMENT_WINDOW}

    def _open(self, itf, packet):
        error = None
        for key in (itf.key,) + tuple(itf.accept_keys):
            try:
                return wire.open_(key, packet, expected_version=self.packet_version)
            except ValueError as e:
                error = e
        raise error

    def _on_hello(self, itf, router, domain, body, source, now):
        profile, sent, echo, hold, session, echoed, number, count = wire.HELLO_BODY.unpack_from(body)
        if len(body) != wire.HELLO_BODY.size + 4 * count:
            raise ValueError("bad HELLO length")
        seen = [wire.U32.unpack_from(body, wire.HELLO_BODY.size + 4 * i)[0] for i in range(count)]
        if profile != metrics.PROFILE_ID:
            raise ValueError("metric profile mismatch")
        if itf.neighbor and router != itf.neighbor and itf.state == "FULL":
            raise ValueError("second neighbor on point-to-point link")
        if router != itf.neighbor:
            itf.neighbor, itf.hellos, itf.hello_seq, itf.rtt_us, itf.routes_seen = router, [], -1, 0.0, -1
            itf.peer_session = -1
        itf.neighbor_domain, itf.address, itf.last_heard = domain, source, now
        if itf.hello_seq >= 0:  # only hello numbers count towards loss
            missed = min((number - itf.hello_seq - 1) % 2**32, 100)  # the number wraps
            itf.hellos = (itf.hellos + [0] * missed + [1])[-200:]
        itf.hello_seq = number
        if itf.peer_session not in (-1, session):
            itf.hellos = []
            if itf.state == "FULL":  # the neighbor dropped us: resynchronize
                self._adjacency_down(itf, now, keep_neighbor=True)
        itf.peer_session = session
        itf.echo_time, itf.echo_at = sent, now
        if echo:
            rtt = now * 1e6 - echo - hold
            if 0 <= rtt < 10e6:
                itf.rtt_us = rtt if not itf.rtt_us else 0.9 * itf.rtt_us + 0.1 * rtt
        # The echoed session proves this HELLO was built after our current session began,
        # so recorded packets cannot bring up an adjacency after we restart.
        new = "FULL" if self.id in seen and echoed == itf.session else "INIT"
        if new != itf.state:
            was, itf.state = itf.state, new
            if new == "FULL":
                self._send_hello(itf, now)
                self._adjacency_up(itf, now)
            else:
                if was == "FULL":
                    self._adjacency_down(itf, now, keep_neighbor=True)
                self._send_hello(itf, now)  # answer at once, do not wait an interval

    def _adjacency_up(self, itf, now):
        itf.advertised = ()
        itf.seg_floor, itf.seg_seen = None, set()  # set from this HELLO in receive()
        if itf.external:
            itf.sent_table, itf.routes_acked = (), itf.routes_version
        self.originate(now)
        if not itf.external:
            # originate() normally sent the local LSP already. Count it once.
            for origin in self.lsdb:
                if (itf.name, origin) in self.unacked:
                    itf.sync_active.add(origin)
                else:
                    itf.sync_queue[origin] = None
            self._fill_sync_window(itf, now)
        self._export(now)

    def _adjacency_down(self, itf, now, keep_neighbor=False):
        if self.packet_version == 3:
            self.assembly[itf.name].pending.clear()
        itf.sync_queue.clear()
        itf.sync_active.clear()
        itf.segment_queue.clear()
        if self.local_delay and itf.state == "FULL" and not itf.external:
            if self.delay_until is None:
                self.delay_until, self.delay_edge = now + self.local_delay, {self.id, itf.neighbor}
            else:
                self._end_delay(now)  # a second failure: converge normally
        itf.state = "INIT" if keep_neighbor else "DOWN"
        itf.learned, itf.routes_seen = {}, -1
        if not keep_neighbor:  # our own decision; reactions must not bump, or both sides loop
            itf.session = self.random()
            itf.neighbor, itf.echo_time = 0, 0
        for k in [k for k in self.unacked if k[0] == itf.name]:
            del self.unacked[k]
        self._fast_reroute(itf.name)  # first restore forwarding
        self.originate(now)           # then tell the domain
        self._export(now)

    def link_down(self, name, now):
        itf = self.interfaces[name]
        if itf.up:
            itf.up = False
            self._adjacency_down(itf, now)

    def link_up(self, name, now):
        itf = self.interfaces[name]
        if not itf.up:
            itf.up = True
            self._send_hello(itf, now)

    def _on_lsp(self, itf, body, now):
        if len(body) < wire.LSP_HEAD.size + trust.SIGNATURE:
            raise ValueError("truncated LSP")
        signed, signature = body[:-trust.SIGNATURE], body[-trust.SIGNATURE:]
        origin, seq, lifetime, links, prefixes = wire.unpack_lsp(signed)
        have = self.lsdb.get(origin)
        # Verify before anything that would change state.
        if (seq > self.lsp_seq) if origin == self.id else (have is None or seq > have.seq):
            self._take_verify_token(itf, now)
            self.directory.check(self.domain, origin, signed, signature, prefixes)
        if origin == self.id:
            self._send(itf, wire.ACK, wire.LSP_ID.pack(origin, seq))
            if seq > self.lsp_seq:  # a copy from before a restart
                self.lsp_seq = seq
                self.originate(now)
            return
        if have is None and lifetime == 0:
            self._send(itf, wire.ACK, wire.LSP_ID.pack(origin, seq))
        elif have is None or seq > have.seq:
            self.lsdb[origin] = Lsp(seq, now + min(lifetime, self.lifetime), links, prefixes, body)
            self._send(itf, wire.ACK, wire.LSP_ID.pack(origin, seq))
            self._finish_lsp(itf, origin, now)
            self._flood(origin, now, exclude=itf.name)
            if self.delay_until is not None and not self._expected_change(origin, have, links, prefixes):
                self._end_delay(now)
            if have is None or have.links != links or have.prefixes != prefixes:
                self._schedule(now)
        elif seq == have.seq:
            self._send(itf, wire.ACK, wire.LSP_ID.pack(origin, seq))
            self._finish_lsp(itf, origin, now)
        else:
            self._send_lsp(itf, origin, now)

    def _take_verify_token(self, itf, now):
        """Bound the signature checks one neighbor can cause. A dropped LSP is sent again."""
        itf.verify_tokens = min(VERIFY_BURST, itf.verify_tokens + max(0.0, now - itf.verify_at) * VERIFY_RATE)
        itf.verify_at = now
        if itf.verify_tokens < 1:
            self.stats["rate_limited"] += 1
            raise ValueError("signature check rate exceeded")
        itf.verify_tokens -= 1

    # ---- inter-domain ----------------------------------------------------
    def _export_table(self, itf):
        """Gao-Rexford: customers get everything; peers and providers get only ours and customers'."""
        chosen = {}
        for (net, plen), (cls, _, path) in self._selected_prefixes().items():
            if itf.external != "customer" and cls not in (LOCAL, CUSTOMER):
                continue
            if itf.neighbor_domain in path or len(path) >= MAX_PATH:  # ours is added
                continue
            chosen[(net, plen)] = (self.domain,) + path
        return tuple(sorted(chosen.items()))

    @staticmethod
    def _usable(net, plen, path):
        """Entries no router may use or pass on: a path too long, or host bits set."""
        return len(path) <= MAX_PATH and not net & ((1 << (32 - plen)) - 1)

    def _selected_prefixes(self, cls_name="balanced"):
        """prefix -> (class, origin router, domain path), using reachable routers only."""
        dist = spf.dijkstra(self._graph(cls_name), self.id)[0]
        best = {}
        for origin, lsp in self.lsdb.items():
            if origin not in dist:
                continue
            for net, plen, metric, cls, path in lsp.prefixes:
                if self.domain in path or not self._usable(net, plen, path):
                    continue
                rank = (cls, len(path), dist[origin] + metric, origin)
                if (net, plen) not in best or rank < best[(net, plen)][0]:
                    best[(net, plen)] = (rank, (cls, origin, path))
        return {p: v[1] for p, v in best.items()}

    def _export(self, now):
        for itf in self._full(external=True):
            table = self._export_table(itf)
            if table != itf.sent_table:
                itf.sent_table = table
                itf.routes_version += 1
                itf.routes_retry = self._jittered(RETRY_MIN)
                self._send_routes(itf, now)

    def _send_routes(self, itf, now):
        entries = [(net, plen, 0, LOCAL, path) for (net, plen), path in itf.sent_table]
        entries = self._fit(entries, wire.LSP_ID.size)
        body = wire.LSP_ID.pack(len(entries), itf.routes_version) + b"".join(map(wire.pack_prefix, entries))
        itf.routes_sent_at = now
        self._send(itf, wire.ROUTES, body)

    def _on_routes(self, itf, body, now):
        count, version = wire.LSP_ID.unpack_from(body)
        entries, end = wire.unpack_prefixes(body, wire.LSP_ID.size, count)
        if end != len(body):
            raise ValueError("trailing bytes")
        self._send(itf, wire.ROUTES_ACK, wire.LSP_ID.pack(0, version))
        if version < itf.routes_seen:
            return
        itf.routes_seen = version
        learned = {}
        if len(entries) > itf.max_prefixes:
            self.stats["over_limit"] += 1
            entries = []
        for net, plen, _, _, path in entries:
            if (not path or path[0] != itf.neighbor_domain or self.domain in path
                    or not self._usable(net, plen, path)):
                continue
            if not self.directory.route_allowed(net, plen, path[-1]):
                self.stats["bad_origin"] += 1
                continue
            learned[(net, plen)] = path
        if learned != itf.learned:
            itf.learned = learned
            self.originate(now)
            self._export(now)

    # ---- route computation -----------------------------------------------
    def _graph(self, cls):
        return spf.graph(self.lsdb, lambda *a: metrics.cost(cls, *a))

    def _schedule(self, now):
        """Run SPF at once after quiet, back off while the network keeps changing."""
        if self.spf_at is not None:
            return
        if now - self.last_spf > 1.0:
            self.spf_hold = 0.01
            self.spf_at = now
        else:
            self.spf_at = max(now, self.last_spf + self.spf_hold)
            self.spf_hold = min(self.spf_hold * 2, 0.5)

    def _fast_reroute(self, dead_interface):
        """Switch affected prefixes to surviving next hops before recomputing."""
        changed = False
        for cls, table in self.fib.items():
            for prefix, hops in list(table.items()):
                if all(h[1] != dead_interface for h in hops):
                    continue
                left = tuple(h for h in hops if h[1] != dead_interface)
                alt = self.backup.get(cls, {}).get(prefix)
                if not left and alt and alt[1] != dead_interface and self.interfaces[alt[1]].state == "FULL":
                    left = (alt,)
                    self.stats["lfa_switch"] += 1
                if left:
                    table[prefix] = left
                else:
                    del table[prefix]
                changed = True
        if changed:
            self.install(self.fib)

    def _expected_change(self, origin, old, links, prefixes):
        """Whether a new LSP says nothing beyond the failure we are delaying for."""
        if old is None or old.prefixes != prefixes:
            return False
        if old.links == links:
            return True
        gone = self.delay_edge - {origin}
        return origin in self.delay_edge and links == [l for l in old.links if l[0] not in gone]

    def _end_delay(self, now):
        self.delay_until = None
        self._schedule(now)

    def compute(self, now):
        self.stats["spf"] += 1
        self.spf_at, self.last_spf = None, now
        adjacent = {}
        for itf in self._full():
            adjacent.setdefault(itf.neighbor, []).append((itf.address, itf.name))
        fib, backup = {}, {}
        local = set(self.prefixes)
        externals = self._best_external()
        for cls in metrics.CLASSES:
            tree = spf.routes(self._graph(cls), self.id)
            fib[cls], backup[cls] = {}, {}
            for prefix, (_, origin, _path) in self._selected_prefixes(cls).items():
                if prefix in local:
                    continue
                if origin == self.id:  # our own external neighbor is the best exit
                    if prefix in externals:
                        itf = self.interfaces[externals[prefix][2]]
                        fib[cls][prefix] = ((itf.address, itf.name),)
                    continue
                if origin not in tree:
                    continue
                _, first, alternate = tree[origin]
                hops = tuple(sorted(h for n in first for h in adjacent.get(n, ())))
                if hops:
                    fib[cls][prefix] = hops
                    if alternate in adjacent:
                        backup[cls][prefix] = sorted(adjacent[alternate])[0]
        self.backup = backup
        if self.delay_until is not None:  # RFC 8333: keep repaired and unaffected entries
            for cls, table in fib.items():
                table.update({p: hops for p, hops in self.fib.get(cls, {}).items() if hops})
        if fib != self.fib:
            self.fib = fib
            self.install(fib)
        self._export(now)

    # ---- timers ----------------------------------------------------------
    def tick(self, now):
        for receiver in self.assembly.values():
            receiver.expire(now)
        for itf in self.interfaces.values():
            if itf.segment_rate:
                itf.segment_tokens = min(SEGMENT_BURST, itf.segment_tokens
                                         + max(0.0, now - itf.segment_at) * itf.segment_rate)
                itf.segment_at = now
                self._drain(itf)
        if self.delay_until is not None and now >= self.delay_until:
            self._end_delay(now)
        for itf in self.interfaces.values():
            if itf.neighbor and now - itf.last_heard > self.dead:
                if itf.state == "FULL":
                    self._adjacency_down(itf, now)
                else:
                    itf.neighbor, itf.state, itf.echo_time = 0, "DOWN", 0
        if now >= self.next_hello:
            self.next_hello = now + self._jittered(self.hello_interval)
            for itf in self.interfaces.values():
                self._send_hello(itf, now)
        for (name, origin), (sent, wait) in list(self.unacked.items()):
            if origin not in self.lsdb or self.lsdb[origin].expires <= now:
                self._finish_lsp(self.interfaces[name], origin, now)
            elif now - sent >= wait:
                self.unacked[(name, origin)] = (now, min(wait * 2, RETRY_MAX))
                self._send(self.interfaces[name], wire.LSP, self._lsp_bytes(origin, now))
        for itf in self._full(external=True):
            if itf.routes_acked < itf.routes_version and now - itf.routes_sent_at >= itf.routes_retry:
                itf.routes_retry = min(itf.routes_retry * 2, RETRY_MAX)
                self._send_routes(itf, now)
        for origin, lsp in list(self.lsdb.items()):
            if origin != self.id and lsp.expires <= now:
                del self.lsdb[origin]
                for link in self._full():
                    link.sync_queue.pop(origin, None)
                self._schedule(now)
        if self.originate_pending or now >= self.refresh_at or self._metric_changed(now):
            self.originate(now)
        if self.spf_at is not None and now >= self.spf_at:
            self.compute(now)

    def _metric_changed(self, now):
        return any(self._significant(i, self._measure(i), now) for i in self._full() if i.advertised)
