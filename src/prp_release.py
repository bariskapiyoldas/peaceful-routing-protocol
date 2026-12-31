"""Strict release profile over the journal model. All trust inputs are external."""
from dataclasses import dataclass
from src.prp_authority import Retired, Tip
from src.prp_safe_transition import Evidence


@dataclass(frozen=True)
class Observation:
    scope: Tip
    flow: str
    generation: int
    old_path: tuple
    target: tuple
    kind: str
    barrier: int


@dataclass(frozen=True)
class Policy:
    ingress: str
    forwarding: str
    quiescence: str

    def __post_init__(self):
        sources = (self.ingress, self.forwarding, self.quiescence)
        if len(set(sources)) != 3 or not all(type(x) is str and x.strip() for x in sources):
            raise ValueError("separate authenticated roles required")


def _validate(session, policy, grant, receipt, observations, barrier, kinds):
    """Check a closed batch inside a serialized, externally stable observation cut.

    Sender names are supplied by the trusted channel, never by untrusted payloads.
    The cut must start after retirement and remain valid through publication.
    """
    if not isinstance(policy, Policy) or type(barrier) is not int or barrier < 1:
        raise ValueError("invalid release context")
    scope = session._check()
    if grant.flow not in session._state.transitions:
        raise ValueError("no pending transition")
    t = session.pending(grant.flow)
    if t.grant != grant or t.phase != "activated" or t.epoch != scope.epoch:
        raise ValueError("wrong transition or phase")
    sender, retired = receipt
    expected = Retired(scope.domain, scope.epoch, grant.flow, grant.generation)
    if (sender != policy.ingress or not isinstance(retired, Retired)
            or type(retired.epoch) is not int or type(retired.generation) is not int
            or retired != expected):
        raise ValueError("wrong retirement authority or scope")
    required = {policy.forwarding: kinds[0], policy.quiescence: kinds[1]}
    for sender, observation in observations:
        kind = required.pop(sender, None)
        if (not isinstance(observation, Observation) or
                type(observation.barrier) is not int or
                type(observation.generation) is not int or
                not isinstance(observation.scope, Tip) or
                type(observation.scope.pairs) is not int or
                type(observation.scope.epoch) is not int):
            raise ValueError("invalid observation fields")
        if not kind or observation != Observation(
                scope, grant.flow, grant.generation, t.old_path, t.target, kind, barrier):
            raise ValueError("untrusted, duplicate or stale observation")
    if required or scope != session._check():
        raise ValueError("incomplete or superseded observation cut")
    return scope, retired


def keep_primary(session, policy, grant, receipt, observations, *, barrier):
    """Close an unneeded reservation after excluding all further target use."""
    _, retired = _validate(session, policy, grant, receipt, observations, barrier,
                           ("primary_forwarding", "target_quiescent"))
    session._apply("_keep_primary", grant, retirement=retired)


def release(session, policy, grant, receipt, observations, *, barrier):
    """Commit a move to the target after excluding all further primary use."""
    scope, retired = _validate(session, policy, grant, receipt, observations, barrier,
                               ("new_forwarding", "old_quiescent"))
    # From here a crash can leave only a verified prefix. Replay resets evidence.
    for kind in ("new_forwarding", "old_quiescent"):
        session._apply("attest", Evidence(grant.flow, grant.generation, scope.epoch, kind))
    session._apply("finish", grant, retirement=retired)
