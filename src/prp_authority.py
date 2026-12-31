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
    return Session(witness, domain, state, fresh)


class Session:
    """Return a transition result only after the witness advances.

    A failed update poisons this session. Use recover_exact with the separately
    retained authoritative image. No external actions run inside a mutation.
    """

    @classmethod
    def bootstrap(cls, domain, coordinator):
        journal = Journal(coordinator)
        return cls(Witness(domain, journal.export()), domain, coordinator, journal)

    def __init__(self, witness, domain, coordinator, journal):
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
        if operation not in ("register", "prepare", "activate", "attest", "finish"):
            raise ValueError("unsupported operation")
        previous = self._check()
        if operation == "finish":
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
        self.domain, self.epoch, self.flow = domain, epoch, flow
        self.generation = 0
        self._armed = None

    def fence(self, epoch):
        if type(epoch) is not int or epoch <= self.epoch:
            raise ValueError("stale ingress fence")
        self.epoch = epoch
        self._armed = None

    def install(self, permit):
        from src.prp_transition import edges
        if (self._armed is not None or permit.domain != self.domain or
                permit.epoch != self.epoch or permit.flow != self.flow or
                permit.generation <= self.generation):
            raise ValueError("ineligible permit")
        primary = edges(permit.primary)
        if primary & edges(permit.backup):
            raise ValueError("unprotected failure")
        self.generation = permit.generation
        self._armed = (primary, permit.backup)

    def retire(self, epoch, generation):
        """Disable every trigger up to this generation, even on delayed delivery."""
        if (epoch != self.epoch or type(generation) is not int or
                generation < max(1, self.generation)):
            raise ValueError("stale retirement")
        self.generation = generation
        self._armed = None
        return Retired(self.domain, epoch, self.flow, generation)

    def trigger(self, failed_edge):
        if self._armed is None or failed_edge not in self._armed[0]:
            raise ValueError("unarmed, duplicate or uncovered event")
        backup = self._armed[1]
        self._armed = None
        return backup
