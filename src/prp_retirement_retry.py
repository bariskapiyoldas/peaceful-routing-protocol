"""Bounded RETIRE exchange. The caller schedules attempts and owns timers."""

from src.prp_recovery_wire import Kind, Message, check, request_retirement


class RetirementRetry:
    """One serialized writer and a fixed witness reference. Never releases capacity."""

    def __init__(self, session, writer, ingress, flow, barrier, *, attempts):
        check(type(attempts) is int and attempts > 0)
        self._session = session
        self._writer = writer
        self._ingress = ingress
        self._scope = session._check()
        self._request = request_retirement(session, writer, ingress, flow, barrier)
        transition = session.pending(flow)
        self._expected = Message(Kind.RETIRED, self._scope, transition.grant.generation,
                                 barrier, ingress, writer.name, flow,
                                 transition.old_path, transition.target)
        self._remaining = attempts
        self._sent = False
        self._receipt = None

    def _current(self):
        check(self._session._check() == self._scope)

    def attempt(self):
        """None means stop sending. An outstanding response may still arrive."""
        self._current()
        if self._receipt is not None or not self._remaining:
            return None
        self._remaining -= 1
        self._sent = True
        return self._request

    def accept(self, packet):
        """Return True only for the first matching receipt after a send."""
        self._current()
        check(self._sent)
        check(self._writer.receive(self._ingress, packet) == self._expected)
        if self._receipt is not None:
            return False
        self._receipt = packet
        return True

    @property
    def receipt(self):
        self._current()
        return self._receipt
