"""Bounded single-writer model with a separately retained journal tip.

The witness is an ideal linearizable register, not a disk, quorum or lease.
The caller supplies an already fenced domain and a fixed topology per epoch.
"""
from dataclasses import dataclass
from hashlib import sha256
import json

from src.prp_wal import Journal, recover


@dataclass(frozen=True)
class Tip:
    domain: str
    epoch: int
    pairs: int
    digest: str


def tip(domain, data):
    if not isinstance(domain, str) or not domain or type(data) is not bytes:
        raise ValueError("invalid domain or journal")
    try:
        doc = json.loads(data)
        epoch = doc["base"]["payload"]["epoch"]
        records = doc["records"]
        if type(epoch) is not int or epoch < 1 or type(records) is not list or len(records) % 2:
            raise ValueError("uncommitted journal or invalid epoch")
        return Tip(domain, epoch, len(records)//2, sha256(data).hexdigest())
    except (KeyError, TypeError, RecursionError) as exc:
        raise ValueError("invalid journal") from exc


class Witness:
    """Trusted per-domain state survives coordinator failure by assumption."""

    def __init__(self, domain, initial):
        self._current = tip(domain, initial)
        if self._current.pairs:
            raise ValueError("bootstrap requires an independently verified base")

    @property
    def current(self):
        return self._current

    def _advance(self, expected, replacement):
        # One atomic model event. No concurrency within the event.
        if expected != self._current or replacement.domain != expected.domain:
            raise ValueError("witness conflict")
        if replacement.epoch == expected.epoch:
            if replacement.pairs != expected.pairs + 1:
                raise ValueError("nonsequential commit")
        elif replacement.epoch < expected.epoch or replacement.pairs:
            raise ValueError("invalid epoch rollover")
        self._current = replacement


def recover_exact(witness, domain, data, links, next_epoch):
    """No fallback to shorter snapshots. Roll over before returning authority."""
    if not isinstance(witness, Witness) or type(next_epoch) is not int:
        raise ValueError("unavailable witness or invalid epoch")
    previous = tip(domain, data)
    if previous != witness.current or next_epoch <= previous.epoch:
        raise ValueError("untrusted journal tip or stale epoch")
    state = recover(data, links, next_epoch)
    fresh = Journal(state)
    # In this model the replacement base is stored before its tip is published.
    witness._advance(previous, tip(domain, fresh.export()))
    return Session(witness, domain, state, fresh, recovered=True)


class Session:
    """Return a transition result only after the witness advances.

    A failed update poisons this session. Use recover_exact with the separately
    retained authoritative image. No external actions run inside a mutation.
    """

    @classmethod
    def bootstrap(cls, domain, coordinator):
        journal = Journal(coordinator)
        return cls(Witness(domain, journal.export()), domain, coordinator, journal)

    def __init__(self, witness, domain, coordinator, journal, *, recovered=False):
        self._recovered = recovered
        self.witness = witness
        self.domain = domain
        self._state = coordinator
        self._journal = journal
        self.blocked = False
        self._check()

    def export(self):
        return self._journal.export()

    def _check(self):
        expected = tip(self.domain, self.export())
        if self.blocked or expected != self.witness.current:
            raise ValueError("fenced or blocked session")
        return expected

    def reservations(self):
        self._check()
        return self._state.reservations()

    def pending(self, name):
        self._check()
        return self._state.transitions[name]

    def apply(self, operation, *args):
        if operation not in ("register", "prepare", "activate"):
            raise ValueError("release requires a checked observation batch")
        return self._apply(operation, *args)

    def _apply(self, operation, *args, retirement=None):
        if operation not in ("register", "prepare", "activate", "attest", "finish", "_keep_primary"):
            raise ValueError("unsupported operation")
        previous = self._check()
        if operation in ("finish", "_keep_primary"):
            if len(args) != 1:
                raise ValueError("one grant required")
            g = args[0]
            if retirement != Retired(self.domain, previous.epoch, g.flow, g.generation):
                raise ValueError("missing local revocation barrier")
        self.blocked = True
        self._journal.intent(self._state, operation)
        result = getattr(self._state, operation)(*args)
        self._journal.commit(self._state)
        successor = tip(self.domain, self.export())
        self.witness._advance(previous, successor)
        self.blocked = False
        return result


@dataclass(frozen=True)
class Permit:
    domain: str
    epoch: int
    flow: str
    generation: int
    primary: tuple
    backup: tuple


def preauthorize(session, flow, target):
    """Publish both reservations and the possible-forwarding boundary before arming."""
    from src.prp_transition import edges
    session._check()
    if edges(session._state.flows[flow].active) & edges(target):
        raise ValueError("local protection requires disjoint directed links")
    t = session.apply("prepare", flow, target)
    session.apply("activate", t.grant)
    return Permit(session.domain, t.epoch, flow, t.grant.generation, t.old_path, t.target)


@dataclass(frozen=True)
class Retired:
    """Trusted ingress assertion, not a cryptographic proof of quiescence."""
    domain: str
    epoch: int
    flow: str
    generation: int


class LocalRepair:
    """One trusted, serialized ingress slot. External fencing must reach the slot."""

    def __init__(self, domain, epoch, flow):
        """Provision a new identity only. Reboots must use restart()."""
        if (type(epoch) is not int or epoch < 1 or not isinstance(domain, str)
                or not domain or not isinstance(flow, str) or not flow):
            raise ValueError("invalid ingress identity")
        self.domain, self.epoch, self.flow = domain, epoch, flow
        # The floor is the only protected state in this atomic-event model.
        # The armed tuple is volatile. Never restore a tuple from a snapshot.
        self._floor = (epoch, 0)
        self._armed = None

    @property
    def generation(self):
        self._live()
        return self._floor[1]

    def _live(self):
        if self._floor is None:
            raise ValueError("isolated ingress or obsolete incarnation")

    def restart(self, *, floor_available=True):
        """Invalidate this incarnation; a missing trusted floor requires isolation."""
        self._live()
        floor = self._floor
        self._floor = self._armed = None
        if floor_available is not True:
            raise ValueError("missing ingress floor, external reconciliation required")
        fresh = LocalRepair(self.domain, floor[0], self.flow)
        fresh._floor = floor
        return fresh

    def fence(self, epoch):
        self._live()
        if type(epoch) is not int or epoch <= self.epoch:
            raise ValueError("stale ingress fence")
        self._floor = (epoch, self.generation)
        self.epoch = epoch
        self._armed = None

    def install(self, permit):
        self._live()
        from src.prp_transition import edges
        if (not isinstance(permit, Permit) or type(permit.epoch) is not int
                or type(permit.generation) is not int
                or type(permit.primary) is not tuple or type(permit.backup) is not tuple
                or self._armed is not None or permit.domain != self.domain or
                permit.epoch != self.epoch or permit.flow != self.flow or
                permit.generation <= self.generation):
            raise ValueError("ineligible permit")
        primary = edges(permit.primary)
        if (primary & edges(permit.backup) or permit.primary[0] != permit.backup[0]
                or permit.primary[-1] != permit.backup[-1]):
            raise ValueError("unprotected failure or wrong endpoints")
        self._floor = (self.epoch, permit.generation)
        self._armed = (primary, permit.backup)

    def retire(self, epoch, generation):
        """Disable every trigger up to this generation, even on delayed delivery."""
        self._live()
        if (type(epoch) is not int or epoch != self.epoch or type(generation) is not int or
                generation < max(1, self.generation)):
            raise ValueError("stale retirement")
        self._floor = (self.epoch, generation)
        self._armed = None
        return Retired(self.domain, epoch, self.flow, generation)

    def trigger(self, failed_edge):
        self._live()
        if self._armed is None or failed_edge not in self._armed[0]:
            raise ValueError("unarmed, duplicate or uncovered event")
        backup = self._armed[1]
        self._armed = None
        return backup


@dataclass(frozen=True)
class PrimaryOnly:
    """External assertion under a stable ingress cut after a new fence."""
    scope: Tip
    flow: str
    generation: int
    primary: tuple
    backup: tuple


def reauthorize(session, slot, observation):
    """Rearm only in the fresh recovered base, never from a stale permit.

    The caller must independently establish that the ingress currently forwards
    only on the primary, that no old switch can complete, and that the reserved
    backup remains feasible. One serialized model event includes installation.
    """
    from src.prp_transition import edges
    scope = session._check()
    slot._live()
    if (not session._recovered or scope.pairs != 0
            or scope.domain != slot.domain or scope.epoch != slot.epoch
            or not isinstance(observation, PrimaryOnly)):
        raise ValueError("rearm requires the current recovery base and ingress fence")
    if slot.flow not in session._state.transitions:
        raise ValueError('no pending recovery for this slot')
    t = session.pending(slot.flow)
    if (t.phase != "activated" or t.epoch != scope.epoch or
            observation != PrimaryOnly(scope, slot.flow, t.grant.generation,
                                       t.old_path, t.target)
            or edges(t.old_path) & edges(t.target)):
        raise ValueError("unconfirmed primary or ineligible recovered target")
    slot.install(Permit(scope.domain, scope.epoch, slot.flow,
                        t.grant.generation, t.old_path, t.target))
