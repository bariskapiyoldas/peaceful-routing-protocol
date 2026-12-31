"""Experimental authenticated binary recovery messages for bounded PRP domains.

The format carries permits and evidence. It does not establish leader authority,
observer independence, reliable delivery, key agreement, or forwarding truth.
"""
import hmac
import re
import struct
from dataclasses import dataclass
from enum import IntEnum

from src.prp_authority import Permit, Retired, Tip
from src.prp_release import Observation, Policy, keep_primary, release
from src.prp_transition import edges


class Kind(IntEnum):
    ARM = 1
    RETIRE = 2
    RETIRED = 3
    NEW_FORWARDING = 4
    OLD_QUIESCENT = 5
    PRIMARY_FORWARDING = 6
    TARGET_QUIESCENT = 7


MAX_FRAME = 4096
MAX_UINT = (1 << 64) - 1
LABEL = b"PRP-RECOVERY-1\x00"
HEADER = struct.Struct("!4sBBHQQQQ32s")
IDENTITY = re.compile(r"[A-Za-z0-9_.-]{1,64}", re.ASCII)

OBSERVATIONS = {kind: kind.name.lower() for kind in Kind if kind.value >= 4}


@dataclass(frozen=True)
class Message:
    kind: Kind
    scope: Tip
    generation: int
    barrier: int
    sender: str
    receiver: str
    flow: str
    primary: tuple
    target: tuple


def check(condition):
    if not condition:
        raise ValueError("invalid PRP recovery message")


def integer(value, minimum=0):
    check(type(value) is int and minimum <= value <= MAX_UINT)
    return value


def identity(value):
    check(type(value) is str and IDENTITY.fullmatch(value) is not None)
    raw = value.encode("ascii")
    return bytes([len(raw)]) + raw


def path(value):
    check(type(value) is tuple and 2 <= len(value) <= 16)
    return bytes([len(value)]) + b"".join(identity(n) for n in value)


def body(message):
    m = message
    check(isinstance(m, Message) and isinstance(m.kind, Kind) and isinstance(m.scope, Tip))
    integer(m.scope.epoch, 1)
    integer(m.scope.pairs)
    integer(m.generation, 1)
    integer(m.barrier, 0 if m.kind == Kind.ARM else 1)
    check(m.kind != Kind.ARM or m.barrier == 0)
    check(type(m.scope.digest) is str and re.fullmatch("[0-9a-f]{64}", m.scope.digest) is not None)
    values = b"".join(identity(v) for v in (m.scope.domain, m.sender, m.receiver, m.flow))
    values += path(m.primary) + path(m.target)
    check(m.sender != m.receiver and m.primary != m.target)
    check(m.primary[0] == m.target[0] and m.primary[-1] == m.target[-1])
    check(not edges(m.primary) & edges(m.target))
    return HEADER.pack(b"PRPR", 1, m.kind, len(values), m.scope.epoch,
                       m.scope.pairs, m.generation, m.barrier,
                       bytes.fromhex(m.scope.digest)) + values


def encode(message, key):
    check(type(key) is bytes and len(key) == 32)
    data = body(message)
    check(len(data) + 32 <= MAX_FRAME)
    return data + hmac.digest(key, LABEL + data, "sha256")


def decode(frame, key):
    check(type(key) is bytes and len(key) == 32 and type(frame) is bytes
          and HEADER.size + 32 <= len(frame) <= MAX_FRAME)
    data, tag = frame[:-32], frame[-32:]
    check(hmac.compare_digest(tag, hmac.digest(key, LABEL + data, "sha256")))
    magic, version, kind, length, epoch, pairs, gen, barrier, digest = HEADER.unpack_from(data)
    check(magic == b"PRPR" and version == 1 and length == len(data) - HEADER.size)
    position = HEADER.size

    def take():
        nonlocal position
        check(position < len(data))
        count = data[position]
        position += 1
        return count

    def read_identity():
        nonlocal position
        count = take()
        check(1 <= count <= 64 and position + count <= len(data))
        raw = data[position:position + count]
        position += count
        return raw.decode("ascii")

    def read_path():
        count = take()
        check(2 <= count <= 16)
        return tuple(read_identity() for _ in range(count))

    domain, sender, receiver, flow = (read_identity() for _ in range(4))
    message = Message(Kind(kind), Tip(domain, epoch, pairs, digest.hex()), gen,
                      barrier, sender, receiver, flow, read_path(), read_path())
    check(position == len(data) and body(message) == data)
    return message


class Channel:
    """Pass explicit expected peer identities from trusted configuration.

    Each directed pair uses its own 32-byte key. This models preprovisioned
    secrets within one administrative domain, not third-party signatures.
    """
    def __init__(self, identity_name, keys):
        identity(identity_name)
        self.name = identity_name
        self.keys = dict(keys)
        check(all(type(pair) is tuple and len(pair) == 2 and pair[0] != pair[1]
                  and identity_name in pair and type(key) is bytes and len(key) == 32
                  for pair, key in keys.items()))
        check(len(set(self.keys.values())) == len(self.keys))

    def send(self, message):
        check(message.sender == self.name)
        key = self.keys.get((self.name, message.receiver))
        check(key is not None)
        return encode(message, key)

    def receive(self, expected_sender, packet):
        key = self.keys.get((expected_sender, self.name))
        check(key is not None)
        message = decode(packet, key)
        check(message.sender == expected_sender and message.receiver == self.name)
        return message


def issue_arm(session, channel, ingress, permit):
    """Only issue after both reservation and activation are authoritative."""
    scope = session._check()
    t = session.pending(permit.flow)
    check(permit == Permit(scope.domain, scope.epoch, t.grant.flow, t.grant.generation,
                           t.old_path, t.target) and t.phase == "activated" and t.epoch == scope.epoch)
    return channel.send(Message(Kind.ARM, scope, permit.generation, 0, channel.name,
                                ingress, permit.flow, permit.primary, permit.backup))


def accept_arm(slot, channel, writer, packet):
    m = channel.receive(writer, packet)
    check(m.kind == Kind.ARM)
    slot.install(Permit(m.scope.domain, m.scope.epoch, m.flow, m.generation,
                        m.primary, m.target))


def request_retirement(session, channel, ingress, flow, barrier):
    scope = session._check()
    t = session.pending(flow)
    check(t.phase == "activated" and t.epoch == scope.epoch)
    return channel.send(Message(Kind.RETIRE, scope, t.grant.generation, barrier,
                                channel.name, ingress, flow, t.old_path, t.target))


def acknowledge_retirement(slot, channel, writer, packet):
    m = channel.receive(writer, packet)
    check(m.kind == Kind.RETIRE and m.scope.domain == slot.domain and m.flow == slot.flow)
    slot.retire(m.scope.epoch, m.generation)
    return channel.send(Message(Kind.RETIRED, m.scope, m.generation, m.barrier,
                                channel.name, writer, m.flow, m.primary, m.target))


def complete(session, channel, policy, flow, receipt, observations, *, barrier, keep=False):
    """Authenticate and bind the full batch before any journal mutation."""
    check(isinstance(policy, Policy) and type(keep) is bool)
    check(channel.name not in (policy.ingress, policy.forwarding, policy.quiescence))
    scope = session._check()
    check(flow in session._state.transitions)
    t = session.pending(flow)
    gen = t.grant.generation

    def expected(sender, kind):
        return Message(kind, scope, gen, barrier, sender, channel.name, flow,
                       t.old_path, t.target)

    check(channel.receive(policy.ingress, receipt) == expected(policy.ingress, Kind.RETIRED))
    # Delivery order may vary. The caller must use trusted channel identities.
    kinds = ((Kind.PRIMARY_FORWARDING, Kind.TARGET_QUIESCENT) if keep else
             (Kind.NEW_FORWARDING, Kind.OLD_QUIESCENT))
    required = dict(zip((policy.forwarding, policy.quiescence), kinds))
    verified = []
    for sender, packet in observations:
        kind = required.pop(sender, None)
        check(kind is not None)
        message = channel.receive(sender, packet)
        check(message == expected(sender, kind))
        verified.append((sender, Observation(scope, flow, gen, t.old_path, t.target,
                                             OBSERVATIONS[kind], barrier)))
    check(not required)
    action = keep_primary if keep else release
    action(session, policy, t.grant, (policy.ingress, Retired(scope.domain, scope.epoch,
                                                            flow, gen)),
           verified, barrier=barrier)
