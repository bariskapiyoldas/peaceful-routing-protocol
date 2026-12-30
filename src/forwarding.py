"""Finite, non-replicating UDP streams on loopback. No kernel route changes."""
import heapq
import secrets
import selectors
import socket
import struct
import threading
import time
from sim import F, I, M, D
from protocol import key

HEADER = struct.Struct('!8sBBBI')
CLOCK = time.monotonic_ns


class MissingEvidence(TimeoutError):
    pass


class Forwarding:
    """One event loop handles four senders, three relays and three sinks."""
    def __init__(self, initial, delay_ms=35, inject=False):
        self.route = dict(initial)
        self.delay = delay_ms * 1_000_000
        self.inject = inject
        self.token = secrets.token_bytes(8)
        self.selector = selectors.DefaultSelector()
        self.cv = threading.Condition()
        self.sockets = {}
        for i in (*I, *M, *D):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            # Use one portable loopback address; ephemeral UDP ports identify nodes.\n            # macOS does not necessarily assign every 127.0.0.x alias to lo0.\n            s.bind(('127.0.0.1', 0))
            s.setblocking(False)
            self.selector.register(s, selectors.EVENT_READ, i)
            self.sockets[i] = s
        self.addr = {i:s.getsockname() for i,s in self.sockets.items()}
        self.sent = {f:[] for f in F}
        self.rx = {f:{} for f in F}
        self.queue = []
        self.down = None
        self.drop = None
        self.closed = False
        self.paused = False
        self.failed = None
        self.duplicates = 0
        self.steps = []
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _send(self, f):
        i,j = f
        m = self.route[f]
        seq = len(self.sent[f])
        data = HEADER.pack(self.token,i,j,m,seq) + bytes(96)
        self.sockets[i].sendto(data,self.addr[m])
        self.sent[f].append((m,CLOCK()))
        return seq

    def _receive(self, node):
        sock = self.sockets[node]
        for _ in range(128):
            try:
                packet,src = sock.recvfrom(2048)
            except BlockingIOError:
                break
            if len(packet) != HEADER.size+96:
                continue
            token,i,j,m,seq = HEADER.unpack_from(packet)
            f = i,j
            if (token != self.token or f not in self.sent or
                    seq >= len(self.sent[f]) or self.sent[f][seq][0]!=m):
                continue
            if node == m and src == self.addr[i]:
                if m!=self.down and self.drop!=(f,seq):
                    heapq.heappush(self.queue,(CLOCK()+self.delay,m,j,packet))
            elif node == j and src == self.addr[m]:
                if seq in self.rx[f]:
                    self.duplicates += 1
                else:
                    self.rx[f][seq] = CLOCK()

    def _loop(self):
        next_send = 0
        try:
            while True:
                events = self.selector.select(.001)
                with self.cv:
                    if self.closed:
                        return
                    for k,_ in events:
                        self._receive(k.data)
                    now = CLOCK()
                    while self.queue and self.queue[0][0] <= now:
                        _,m,j,packet = heapq.heappop(self.queue)
                        if m!=self.down:
                            self.sockets[m].sendto(packet,self.addr[j])
                    if not self.paused and now >= next_send:
                        for f in F:
                            self._send(f)
                        next_send = now + 5_000_000
                    self.cv.notify_all()
        except Exception as exc:
            with self.cv:
                self.failed = exc
                self.cv.notify_all()

    def _wait(self, condition, timeout):
        ok = self.cv.wait_for(lambda: self.failed or condition(),timeout)
        if self.failed:
            raise RuntimeError('UDP worker failed') from self.failed
        return ok

    def fail(self,m):
        with self.cv:
            if not self._wait(lambda: all(len(x)>=5 for x in self.rx.values()),2):
                raise TimeoutError('warm-up')
            self.down = m
            self.failure = CLOCK()

    def switch(self, f, old, new, timeout=.5):
        with self.cv:
            if self.route[f]!=old or new==self.down or old==new:
                raise ValueError('inconsistent route')
            # Emit a last old-path datagram before closing admission.
            last = self._send(f)
            if self.inject and old!=self.down and self.drop is None:
                self.drop = f,last
            self.route[f] = new
            cut = CLOCK()
            self._send(f)
            expected = set(range(last+1)) if old!=self.down else set()
            def complete():
                return (expected.issubset(self.rx[f]) and
                        any(n>last for n in self.rx[f]))
            ok = self._wait(complete,timeout)
            missing = expected.difference(self.rx[f])
            new_rx = [t for n,t in self.rx[f].items() if n>last]
            row = dict(flow=key(f),old=old,new=new,last_old=last,
                       required=len(expected),missing=len(missing),verified=bool(ok),
                       first_new_ms=round((min(new_rx)-cut)/1e6,3) if new_rx else None,
                       drain_ms=round((max(self.rx[f][n] for n in expected)-cut)/1e6,3)
                       if expected and not missing else None)
            self.steps.append(row)
            if not ok:
                raise MissingEvidence(key(f))

    def finish(self):
        with self.cv:
            self.paused=True
        time.sleep(self.delay/1e9+.1)
        with self.cv:
            if self.failed:
                raise self.failed
            rows=[]
            for f in F:
                arrivals=self.rx[f]
                times=sorted(arrivals.values())
                lost=[m for n,(m,_) in enumerate(self.sent[f]) if n not in arrivals]
                after=[t for n,t in arrivals.items() if self.sent[f][n][1]>=self.failure]
                rows.append(dict(flow=key(f),sent=len(self.sent[f]),received=len(times),
                    lost_failed=lost.count(self.down),lost_other=len(lost)-lost.count(self.down),
                    first_after_ms=round((min(after)-self.failure)/1e6,3) if after else None,
                    max_gap_ms=round(max(b-a for a,b in zip(times,times[1:]))/1e6,3)))
            return dict(failed=self.down,delay_ms=self.delay/1e6,inject=self.inject,
                        duplicates=self.duplicates,steps=self.steps,flows=rows)

    def close(self):
        with self.cv:
            self.closed=True
        self.thread.join()
        self.selector.close()
        for s in self.sockets.values():
            s.close()
