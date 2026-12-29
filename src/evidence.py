"""Experimental operation-bound release ledger (not an interoperable protocol).

Fail-closed in-memory reference model for H08 and H10 precursors.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Claim:
    epoch: tuple
    operation_id: str
    flow: tuple
    old_path: str


@dataclass(frozen=True)
class Evidence:
    epoch: tuple
    operation_id: str
    flow: tuple
    old_path: str
    issuer: str


class Ledger:
    def __init__(self, trusted_issuers):
        self.trusted_issuers = frozenset(trusted_issuers)
        self.outstanding = set()
        self.completed = set()

    def reserve(self, claim):
        if not isinstance(claim, Claim) or not claim.operation_id:
            raise ValueError('invalid claim')
        if claim in self.completed:
            raise ValueError('completed operation cannot be reused')
        self.outstanding.add(claim)

    def release(self, evidence):
        if not isinstance(evidence, Evidence) or evidence.issuer not in self.trusted_issuers:
            return False
        claim = Claim(evidence.epoch, evidence.operation_id, evidence.flow, evidence.old_path)
        if claim not in self.outstanding:
            return False
        self.outstanding.remove(claim)
        self.completed.add(claim)
        return True


class AdmissionFence:
    """Only an externally authorized epoch may admit; no election is provided."""
    def __init__(self):
        self.promised = (0, 0)
        self.authorized = None

    def promise(self, epoch):
        if epoch < self.promised:
            return False
        self.promised = epoch
        self.authorized = None
        return True

    def authorize(self, epoch, externally_confirmed):
        if epoch != self.promised or not externally_confirmed:
            return False
        self.authorized = epoch
        return True

    def may_admit(self, epoch, unresolved):
        return epoch == self.promised == self.authorized and not unresolved
