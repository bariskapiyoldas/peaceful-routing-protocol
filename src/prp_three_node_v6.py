"""Deterministic three-node PRP v6 laboratory exchange.

Each node owns an independent neighbor session. No real transport, routing
table installation, or capacity release is performed.
"""
from dataclasses import dataclass, field
from src.prp_wire_v6 import NeighborSession, encode, HELLO, SUMMARY, ACK, UPDATE, FULL


@dataclass
class Node:
    identifier: int
    peers: dict = field(default_factory=dict)
    routes: dict = field(default_factory=dict)
    sequence: dict = field(default_factory=dict)

    def attach(self, other, key, area=1):
        self.peers[other] = NeighborSession(area, self.identifier, other, key)
        self.sequence[other] = 0

    def send(self, peer, kind, body, incarnation=1):
        session = self.peers[peer]
        self.sequence[peer] += 1
        return encode(session.key, session.area, self.identifier, peer,
                      incarnation, self.sequence[peer], kind, body)

    def receive(self, peer, packet, now):
        session = self.peers[peer]
        before = session.state
        after = session.receive(packet, now)
        if before == FULL and after == FULL:
            from src.prp_wire_v6 import decode
            _, _, kind, body = decode(session.key, packet, session.area, peer, self.identifier)
            if kind == UPDATE:
                destination = body.get("destination")
                cost = body.get("cost")
                if not isinstance(destination, int) or not isinstance(cost, int) or cost < 0:
                    raise ValueError("invalid route advertisement")
                self.routes[destination] = (peer, cost)
        return after


class ThreeNodeLab:
    def __init__(self):
        self.nodes = {i: Node(i) for i in (1, 2, 3)}
        for a, b in ((1, 2), (2, 3)):
            key = bytes([a, b]) * 16
            self.nodes[a].attach(b, key)
            self.nodes[b].attach(a, key)

    def deliver(self, a, b, kind, body, now):
        packet = self.nodes[a].send(b, kind, body)
        return self.nodes[b].receive(a, packet, now)

    def establish(self, a, b):
        for source, target in ((a, b), (b, a)):
            self.deliver(source, target, HELLO, {"sees": target}, 1)
            self.deliver(source, target, SUMMARY, {"generation": 1}, 2)
            self.deliver(source, target, ACK, {"synchronized": True}, 3)
        assert self.nodes[a].peers[b].state == FULL
        assert self.nodes[b].peers[a].state == FULL

    def converge(self):
        self.establish(1, 2)
        self.establish(2, 3)
        self.deliver(3, 2, UPDATE, {"destination": 3, "cost": 0}, 4)
        self.deliver(2, 1, UPDATE, {"destination": 3, "cost": 1}, 4)
        return self.nodes[1].routes[3]

    def fail_link(self, a, b, now=10, dead_interval=4):
        for source, target in ((a, b), (b, a)):
            self.nodes[source].peers[target].expire(now, dead_interval)
            self.nodes[source].routes = {
                destination: route for destination, route in self.nodes[source].routes.items()
                if route[0] != target
            }
