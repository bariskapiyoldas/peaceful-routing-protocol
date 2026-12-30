"""PRP profile 1. Sender identities and the inventory come from a trusted caller."""
import json
from dataclasses import dataclass, replace

from prp_selection import Demand, Link, natural, require, select


@dataclass(frozen=True)
class Round:
    domain: int
    generation: int
    number: int
    members: tuple[int, ...]
    edges: tuple[tuple[int, int], ...]
    owners: tuple[tuple[int, int], ...]  # demand ID, authorized ingress


@dataclass(frozen=True)
class Report:
    domain: int
    generation: int
    number: int
    version: int
    links: tuple[Link, ...]
    demands: tuple[Demand, ...]


@dataclass(frozen=True)
class Proposal:
    members: tuple[int, ...]
    record: bytes
    decisions: tuple[Demand, ...]


def unique(values):
    items = tuple(values)
    require(len(items) == len(set(items)))
    return set(items)


@dataclass(frozen=True)
class Checkpoint:
    """Local, externally settled state. Never reconstruct it from incoming reports."""
    domain: int
    generation: int
    number: int
    decisions: tuple[Demand, ...]


def reconcile(old, current):
    require(old.active == current.active and old.installed == current.installed)
    require(natural(current.installed, current.hits, *current.winner))
    require(type(current.winner) is tuple)
    changed = (old.scope != current.scope or sorted(old.paths) != sorted(current.paths)
               or old.packet != current.packet or old.overhead != current.overhead
               or old.rate != current.rate)
    prior = (old.winner, old.hits)
    reported = (current.winner, current.hits)
    if changed:
        require(reported in (prior, ((), 0)))
        return replace(current, winner=(), hits=0)
    require(reported == prior)
    return current


def propose(context, previous, reports, *, settled):
    """Validate a closed batch of (authenticated sender, report) pairs."""
    c = context
    require(natural(c.domain, c.generation, c.number, *c.members) and c.members)
    require(isinstance(previous, Checkpoint))
    require((previous.domain, previous.generation) == (c.domain, c.generation))
    require(natural(previous.domain, previous.generation, previous.number))
    require(unique(d.identifier for d in previous.decisions) == {i for i, _ in c.owners})
    prior = {d.identifier: d for d in previous.decisions}
    for d in prior.values():
        require(natural(d.installed, d.hits) and d.installed <= previous.number)
        require((d.hits == 0 and d.winner == ()) or
                (d.hits in (1, 2) and d.winner in d.paths and d.winner != d.active
                 and previous.number - d.installed >= 5 + d.hits))
    group = unique(c.members)
    expected = unique(c.edges)
    for a, b in expected:
        require(natural(a, b) and a in group and b in group and a != b)
    ids = unique(i for i, _ in c.owners)
    for i, owner in c.owners:
        require(natural(i, owner) and owner in group)
    owners = dict(c.owners)
    versions, links, demands = {}, [], []
    for sender, report in reports:
        require(natural(sender, report.domain, report.generation, report.number, report.version))
        require(sender in group and sender not in versions)
        require((report.domain, report.generation, report.number) ==
                (c.domain, c.generation, c.number))
        versions[sender] = report.version
        for link in report.links:
            require(link.source == sender)
            links.append(link)
        for d in report.demands:
            require(owners.get(d.identifier) == sender and d.active and d.active[0] == sender)
            normalized = reconcile(prior[d.identifier], d)
            demands.append(replace(normalized, paths=tuple(sorted(d.paths))))
    require(group == versions.keys())
    require(unique((e.source, e.target) for e in links) == expected)
    require(unique(d.identifier for d in demands) == ids)
    plan = select(c.number, previous.number, links, demands, settled=settled)
    record = [1, c.domain, c.generation, c.number, sorted(versions.items()),
              [[e.source, e.target, e.capacity, e.background, e.mtu, e.delay_us,
                e.loss_ppm, e.sample_round] for e in sorted(links, key=lambda x: (x.source, x.target))],
              [[d.identifier, d.scope, d.rate, d.packet, d.overhead, d.paths,
                d.active, d.installed, d.winner, d.hits]
               for d in sorted(demands, key=lambda x: x.identifier)],
              [[d.identifier, d.active, d.installed, d.winner, d.hits] for d in plan]]
    encoded = json.dumps(record, separators=(',', ':')).encode('ascii')
    return Proposal(tuple(sorted(group)), encoded, plan)


def matches(proposal, observations):
    """Compare exactly one record per member, including self. No commit semantics."""
    seen = set()
    for sender, data in observations:
        if (not natural(sender) or sender in seen or sender not in proposal.members
                or type(data) is not bytes or data != proposal.record):
            return False
        seen.add(sender)
    return seen == set(proposal.members)
