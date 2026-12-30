"""Deterministic lossy, duplicated and reordered PRP control delivery model.

Messages are abstract protocol events, NOT authenticated packets or
independent forwarding observations. A FINISH carries a generation-
and epoch-bound grant. Evidence is bound to the same transition.
"""
from dataclasses import dataclass
from typing import List, Optional, Tuple

from src.prp_safe_transition import Evidence, SafeCoordinator
from src.prp_transition import Grant

@dataclass(frozen=True)
class ControlMessage:
    kind: str  # ACTIVATE, NEW_FORWARDING, OLD_QUIESCENT, FINISH
    flow: str
    generation: int
    epoch: int
    target: Tuple[str, ...]

    def __post_init__(self):
        if self.kind not in {"ACTIVATE", "NEW_FORWARDING",
                             "OLD_QUIESCENT", "FINISH"}:
            raise ValueError("unsupported control message")
        if not self.flow or self.generation < 1 or self.epoch < 1:
            raise ValueError("invalid control message")


class UnreliableControlChannel:
    """Finite message queue with explicit loss, duplication and reordering."""

    def __init__(self, coordinator: SafeCoordinator):
        self.coordinator = coordinator
        self.pending: List[ControlMessage] = []
        self.accepted: List[ControlMessage] = []
        self.rejected: List[ControlMessage] = []
        self.dropped: List[ControlMessage] = []

    def enqueue(self, message: ControlMessage):
        self.pending.append(message)

    def duplicate(self, index: int):
        self.pending.append(self.pending[index])

    def drop(self, index: int):
        self.dropped.append(self.pending.pop(index))

    def deliver(self, index: int = 0) -> bool:
        message = self.pending.pop(index)
        grant = Grant(message.flow, message.target, message.generation)
        try:
            transition = self.coordinator.transitions.get(message.flow)
            if transition is None or transition.epoch != message.epoch:
                raise ValueError("unknown or fenced transition")
            if message.kind == "ACTIVATE":
                self.coordinator.activate(grant)
            elif message.kind == "FINISH":
                self.coordinator.finish(grant)
            else:
                kind = ("new_forwarding" if message.kind == "NEW_FORWARDING"
                        else "old_quiescent")
                self.coordinator.attest(Evidence(message.flow,
                                                 message.generation,
                                                 message.epoch, kind))
        except ValueError:
            self.rejected.append(message)
            self.coordinator.assert_capacity()
            return False
        self.accepted.append(message)
        self.coordinator.assert_capacity()
        return True


def message_for(kind: str, transition) -> ControlMessage:
    return ControlMessage(kind, transition.grant.flow,
                          transition.grant.generation, transition.epoch,
                          transition.target)
