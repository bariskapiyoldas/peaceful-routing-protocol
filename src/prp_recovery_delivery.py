"""Bounded collection of authenticated retirement records in one serialized cut.

A caller supplies a unique barrier and a stable external assurance interval.
Retries never establish that interval or extend its validity.
"""
from src.prp_recovery_wire import (Kind, Message, check, complete,
                                   request_retirement)


class Collector:
    """One flow, one authoritative reference, one outcome, one barrier."""

    def __init__(self, session, channel, policy, flow, barrier, *, keep=False,
                 attempts=3):
        check(type(attempts) is int and attempts > 0 and type(keep) is bool)
        check(channel.name not in (policy.ingress, policy.forwarding, policy.quiescence))
        self.session, self.channel, self.policy = session, channel, policy
        self.flow, self.barrier, self.keep = flow, barrier, keep
        self.remaining = attempts
        self.scope = session._check()
        self.retire = request_retirement(session, channel, policy.ingress, flow, barrier)
        t = session.pending(flow)
        kinds = ((Kind.PRIMARY_FORWARDING, Kind.TARGET_QUIESCENT) if keep else
                 (Kind.NEW_FORWARDING, Kind.OLD_QUIESCENT))
        self.expected = {
            name: Message(kind, self.scope, t.grant.generation, barrier, name,
                          channel.name, flow, t.old_path, t.target)
            for name, kind in zip((policy.ingress, policy.forwarding, policy.quiescence),
                                  (Kind.RETIRED, *kinds))}
        self._packets = {}
        self.closed = False

    def _current(self):
        check(not self.closed and self.session._check() == self.scope)

    def request(self):
        """Return the exact cached RETIRE, or None after receipt/budget exhaustion."""
        self._current()
        if self.policy.ingress in self._packets or not self.remaining:
            return None
        self.remaining -= 1
        return self.retire

    def receive(self, sender, packet):
        """Accept one matching record; an exact duplicate has no effect."""
        self._current()
        check(sender in self.expected)
        check(self.channel.receive(sender, packet) == self.expected[sender])
        if sender in self._packets:
            check(self._packets[sender] == packet)
            return False
        self._packets[sender] = packet
        return True

    @property
    def ready(self):
        return len(self._packets) == len(self.expected)

    def abort(self):
        """Do not release anything or reuse this barrier for another cut."""
        self.closed = True
        self._packets.clear()

    def finish(self, *, stable):
        """Require the caller's independent cut through this serialized event."""
        self._current()
        if stable is not True:
            self.abort()
            raise ValueError("observation interval lost")
        check(self.ready)
        # Any uncertain result once publication starts requires reconciliation.
        self.closed = True
        complete(self.session, self.channel, self.policy, self.flow,
                 self._packets[self.policy.ingress],
                 [(name, self._packets[name]) for name in
                  (self.policy.forwarding, self.policy.quiescence)],
                 barrier=self.barrier, keep=self.keep)
