"""Offline calculator for the single-resource counter example in Section 6.4.

Inputs are externally justified bounds. This module neither acquires evidence
nor reserves capacity. All traffic quantities are integer bytes.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Scope:
    operation: str  # includes original generation, ingress and old path
    resource: str   # includes direction, class and counting point
    accounting: str
    window_ns: int


@dataclass(frozen=True)
class Evidence:
    scope: Scope
    injected_upper: int
    passed_lower: int
    elapsed_ns: int
    early_error_ns: int
    continuous: bool
    injection_closed: bool
    coverage_verified: bool


def evaluate(scope, evidence, *, budget, background, other_claims, requested):
    """Return a reason and the retained byte bound, or None if unestablished."""
    if not isinstance(scope, Scope) or not isinstance(evidence, Evidence):
        return 'invalid', None
    if not all(isinstance(s, str) and s.strip()
               for s in (scope.operation, scope.resource, scope.accounting)):
        return 'invalid', None
    if evidence.scope != scope:
        return 'scope', None
    fields = (scope.window_ns, evidence.injected_upper, evidence.passed_lower,
              evidence.elapsed_ns, evidence.early_error_ns, budget, background,
              other_claims, requested)
    if any(type(n) is not int or n < 0 for n in fields) or not scope.window_ns or not budget:
        return 'invalid', None
    if evidence.continuous is not True or evidence.coverage_verified is not True:
        return 'unverified', None
    if evidence.injection_closed is not True:
        return 'pending', None
    remaining = evidence.injected_upper - evidence.passed_lower
    if remaining < 0:
        return 'inconsistent', None
    if evidence.elapsed_ns - evidence.early_error_ns < scope.window_ns:
        return 'crossing', None
    if background + other_claims + remaining + requested > budget:
        return 'insufficient', remaining
    return 'fits', remaining
