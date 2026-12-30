"""Bounded retransmission of *existing* PRP control messages.

This simulation never manufactures forwarding evidence. The caller
supplies the messages whose observations have actually been obtained.
Retries are generation/epoch fenced, and an unsafe FINISH stays rejected.
"""
from dataclasses import dataclass
from typing import Iterable, Tuple

from src.prp_control_channel import (
    ControlMessage, UnreliableControlChannel,
)


@dataclass(frozen=True)
class RetryResult:
    completed: bool
    attempts: int
    delivered: int
    rejected: int
    missing: Tuple[str, ...]


class BoundedControlRetry:
    """Single-transition retry driver for an abstract unreliable channel."""

    ORDER = ("ACTIVATE", "NEW_FORWARDING", "OLD_QUIESCENT", "FINISH")

    def __init__(self, channel: UnreliableControlChannel, max_attempts=3):
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        self.channel = channel
        self.max_attempts = max_attempts

    def run(self, messages: Iterable[ControlMessage],
            lost_first=()) -> RetryResult:
        provided = tuple(messages)
        if not provided:
            raise ValueError("no control messages supplied")
        key = (provided[0].flow, provided[0].generation,
               provided[0].epoch, provided[0].target)
        if any((m.flow, m.generation, m.epoch, m.target) != key
               for m in provided):
            raise ValueError("mixed transition identities")
        by_kind = {}
        for message in provided:
            if message.kind in by_kind:
                raise ValueError("duplicate supplied message kind")
            by_kind[message.kind] = message
        # Evidence is never inferred from the existence of an activation
        # or FINISH request. Missing observations remain missing.
        losses = set(lost_first)
        if not losses.issubset(by_kind):
            raise ValueError("cannot lose an unsupplied message")
        attempts = delivered = rejected = 0
        completed = False
        for attempt in range(self.max_attempts):
            attempts += 1
            for kind in self.ORDER:
                if kind not in by_kind:
                    continue
                message = by_kind[kind]
                self.channel.enqueue(message)
                if attempt == 0 and kind in losses:
                    self.channel.drop(len(self.channel.pending) - 1)
                    continue
                if self.channel.deliver(len(self.channel.pending) - 1):
                    delivered += 1
                else:
                    rejected += 1
                self.channel.coordinator.assert_capacity()
            flow = self.channel.coordinator.flows[key[0]]
            transition = self.channel.coordinator.transitions.get(key[0])
            if transition is None and flow.active == key[3]:
                completed = True
                break
            # Once an epoch has been fenced, retransmitting stale
            # messages cannot make progress and must not free capacity.
            if self.channel.coordinator.epoch != key[2]:
                break
        missing = tuple(kind for kind in self.ORDER if kind not in by_kind)
        return RetryResult(completed, attempts, delivered, rejected, missing)
