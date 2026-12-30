"""Conservative interval-bound admission oracle for research cases E01–E09.

This validates supplied evidence metadata and arithmetic; it cannot establish
that a claimed traffic bound is physically true. No network I/O or elections.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class ResidualEvidence:
    resource: str
    direction: str
    interval: str
    epoch: tuple
    operation_id: str
    upper_bound: float
    complete_contributors: bool
    authorized: bool
    old_actions_fenced: bool
    residence_bounded: bool


def may_admit(*, resource, direction, interval, epoch, operation_id,
              background, new_demand, capacity, evidence=None,
              serialized=False, selected_path_reported=False,
              zero_counter_delta=False):
    """Fail closed unless a sound, operation-specific bound is supplied.

    selected_path_reported and zero_counter_delta are intentionally
    non-authoritative observations; neither proves old-path drain.
    """
    numbers = (background, new_demand, capacity)
    if (not all(type(x) in (int, float) and isfinite(x) and x >= 0
                for x in numbers) or capacity <= 0 or
            not serialized or not resource or not direction or
            not interval or not operation_id or
            not isinstance(epoch, tuple) or not epoch or
            not isinstance(evidence, ResidualEvidence)):
        return False
    if (evidence.resource != resource or
            evidence.direction != direction or
            evidence.interval != interval or
            evidence.epoch != epoch or
            evidence.operation_id != operation_id or
            not evidence.complete_contributors or
            not evidence.authorized or
            not evidence.old_actions_fenced or
            not evidence.residence_bounded):
        return False
    bound = evidence.upper_bound
    if type(bound) not in (int, float) or not isfinite(bound) or bound < 0:
        return False
    return background + bound + new_demand <= capacity
