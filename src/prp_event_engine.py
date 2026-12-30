"""Event-driven PRP fast-reroute research simulator.

A deterministic logical-time model of preinstalled forwarding, local failure
signals and delayed control-plane reconvergence. No physical packet I/O.
"""
from dataclasses import dataclass, field
import heapq
from typing import Dict, List, Optional, Tuple

from src.prp_fast_protection import FastProtection
from src.prp_transition import Flow
from src.prp_multimetric import Link

Edge = Tuple[str, str]
Path = Tuple[str, ...]


@dataclass(order=True)
class Event:
    at_us: int
    priority: int
    ordinal: int
    kind: str = field(compare=False)
    flow: str = field(compare=False)
    failed_edge: Edge = field(compare=False)


@dataclass(frozen=True)
class Recovery:
    flow: str
    failure_at_us: int
    local_switch_at_us: Optional[int]
    control_reconverged_at_us: Optional[int]
    active: Path
    status: str


class EventDrivenPRP:
    """Fast path runs before a deliberately delayed control-plane event.

    Preinstallation is simulated by a boolean acknowledgement from a
    separate caller. It is NOT proof of hardware FIB programming.
    """

    def __init__(self, links: Dict[Edge, Link], *,
                 local_detection_us: int = 1000,
                 switch_us: int = 100,
                 control_reconvergence_us: int = 10000):
        if min(local_detection_us, switch_us, control_reconvergence_us) < 0:
            raise ValueError("event delays must be nonnegative")
        self.protection = FastProtection(links)
        self.local_detection_us = local_detection_us
        self.switch_us = switch_us
        self.control_reconvergence_us = control_reconvergence_us
        self.now_us = 0
        self.ordinal = 0
        self.queue: List[Event] = []
        self.preinstalled: Dict[str, bool] = {}
        self.recovery: Dict[str, Recovery] = {}

    def register_and_arm(self, flow: Flow, *, forwarding_preinstalled: bool) -> None:
        self.protection.register(flow)
        self.protection.arm(flow.name)
        self.preinstalled[flow.name] = bool(forwarding_preinstalled)

    def _schedule(self, at_us: int, priority: int, kind: str,
                  flow: str, edge: Edge) -> None:
        self.ordinal += 1
        heapq.heappush(self.queue, Event(at_us, priority, self.ordinal,
                                         kind, flow, edge))

    def fail(self, flow: str, edge: Edge) -> None:
        if flow in self.recovery:
            raise ValueError("flow already has a recovery event")
        protection = self.protection.armed.get(flow)
        if protection is None or edge not in set(zip(protection.primary,
                                                      protection.primary[1:])):
            raise ValueError("failure not protected")
        self.recovery[flow] = Recovery(
            flow, self.now_us, None, None, protection.primary, "detecting")
        self._schedule(self.now_us + self.local_detection_us, 0,
                       "detect", flow, edge)
        self._schedule(self.now_us + self.control_reconvergence_us, 2,
                       "control", flow, edge)

    def run_until(self, until_us: Optional[int] = None) -> Dict[str, Recovery]:
        """Advance logical time without processing future events."""
        if until_us is not None and until_us < self.now_us:
            raise ValueError("logical time cannot move backwards")
        while self.queue and (until_us is None or self.queue[0].at_us <= until_us):
            event = heapq.heappop(self.queue)
            self.now_us = event.at_us
            old = self.recovery[event.flow]
            if event.kind == "detect":
                if not self.preinstalled[event.flow]:
                    self.recovery[event.flow] = Recovery(
                        old.flow, old.failure_at_us, None,
                        old.control_reconverged_at_us, old.active,
                        "no_preinstalled_backup")
                    continue
                try:
                    self.protection.trigger(event.flow, event.failed_edge)
                except ValueError:
                    self.recovery[event.flow] = Recovery(
                        old.flow, old.failure_at_us, None,
                        old.control_reconverged_at_us, old.active,
                        "protection_invalid")
                    continue
                self._schedule(self.now_us + self.switch_us, 1,
                               "switch", event.flow, event.failed_edge)
            elif event.kind == "switch":
                backup = self.protection.armed[event.flow].backup
                # Logical dataplane selection only. Reservations remain held
                # until external verification and release evidence arrives.
                self.recovery[event.flow] = Recovery(
                    old.flow, old.failure_at_us, self.now_us,
                    old.control_reconverged_at_us, backup, "protected")
            elif event.kind == "control":
                self.recovery[event.flow] = Recovery(
                    old.flow, old.failure_at_us, old.local_switch_at_us,
                    self.now_us, old.active,
                    old.status if old.status != "detecting" else "unprotected")
        if until_us is not None:
            self.now_us = until_us
        return dict(self.recovery)

    def run(self) -> Dict[str, Recovery]:
        return self.run_until()
