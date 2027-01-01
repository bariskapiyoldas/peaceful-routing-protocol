"""Standalone two-path ingress rule. No router, PRP packet or simulator imports."""
from dataclasses import dataclass
from math import inf


@dataclass
class Level:
    value: int = 0
    hold: int = 30
    last_up: float = -inf
    last_down: float = -inf
    below: float | None = None

    def observe(self, utilization, now):
        up = sum(utilization >= t for t in (0.50, 0.70, 0.90))
        down = sum(utilization >= t for t in (0.40, 0.60, 0.80))
        if up > self.value:
            if now - self.last_down < 2 * self.hold:
                self.hold = min(1920, 2 * self.hold)
            elif now - self.last_up > 4 * self.hold:
                self.hold = 30
            self.value, self.last_up, self.below = up, now, None
        elif down >= self.value:
            self.below = None
        elif self.below is None:
            self.below = now
        elif now - self.below >= self.hold:
            self.value -= 1
            self.last_down, self.below = now, None
        return (1, 1, 3, 9)[self.value]


class Ingress:
    """Two identical hops per path. Fixed quantized delays in microseconds."""
    def __init__(self, capacity):
        self.base = [2 * (delay + 1_000_000 // rate)
                     for delay, rate in zip((1024, 1280), capacity)]
        self.levels = [Level(), Level()]

    def select(self, utilization, now):
        scores = [cost * state.observe(use, now)
                  for cost, state, use in zip(self.base, self.levels, utilization)]
        return int(scores[1] < scores[0])
