"""In-process capacity reservation ledger for deterministic research experiments.

A process-local lock makes check-and-reserve atomic for competing threads.
This does NOT implement distributed consensus, durable storage or telemetry.
"""
from dataclasses import dataclass
from math import isfinite
from threading import RLock


@dataclass(frozen=True)
class Reservation:
    operation_id: str
    amount: float


class ReservationLedger:
    def __init__(self, capacity, background=0):
        if not self._valid(capacity) or capacity <= 0:
            raise ValueError("invalid capacity")
        if not self._valid(background) or background > capacity:
            raise ValueError("invalid background")
        self.capacity = capacity
        self.background = background
        self._lock = RLock()
        self._reservations = {}

    @staticmethod
    def _valid(value):
        return type(value) in (int, float) and isfinite(value) and value >= 0

    def reserve(self, operation_id, amount, *, residual_bound,
                evidence_complete=False):
        """Atomically reserve new load against an externally justified bound.

        All active reservations count; residual_bound is not derived here.
        A caller must supply a conservative bound valid for this resource and
        interval, including all old contributions not represented in background.
        """
        if (not isinstance(operation_id, str) or not operation_id or
                not self._valid(amount) or amount <= 0 or
                not self._valid(residual_bound) or
                evidence_complete is not True):
            return False
        with self._lock:
            if operation_id in self._reservations:
                return False
            if (self.background + residual_bound +
                    sum(self._reservations.values()) + amount > self.capacity):
                return False
            self._reservations[operation_id] = amount
            return True

    def release(self, operation_id, *, completion_confirmed=False):
        """Never release capacity based only on a timeout or retry."""
        if completion_confirmed is not True:
            return False
        with self._lock:
            if operation_id not in self._reservations:
                return False
            del self._reservations[operation_id]
            return True

    def snapshot(self):
        with self._lock:
            return tuple(Reservation(k, v) for k, v in
                         sorted(self._reservations.items()))
