"""Profile 1 laboratory exchange. A unanimous vote selects a plan, never releases capacity."""
import json
import sqlite3
from contextlib import closing

from prp_round import Report, propose
from prp_selection import Demand, Link, natural, require
from transport import seal, unseal

REPORT, VOTE = 1, 2
LABEL = b'PRP1/'
MAX_INT = (1 << 63) - 1


def canonical(value):
    return json.dumps(value, separators=(',', ':')).encode('ascii')


def bounded(value, depth=0):
    require(depth <= 10)
    if isinstance(value, list):
        for item in value:
            bounded(item, depth+1)
    else:
        require(natural(value) and value <= MAX_INT)


def payload(report):
    return [report.version,
            [[e.source, e.target, e.capacity, e.background, e.mtu, e.delay_us,
              e.loss_ppm, e.sample_round] for e in report.links],
            [[d.identifier, d.scope, d.rate, d.packet, d.overhead, d.paths, d.active,
              d.installed, d.winner, d.hits] for d in report.demands]]


def read_report(ctx, data):
    version, links, demands = data
    require(natural(version))
    result = []
    for i, scope, rate, size, overhead, paths, active, installed, winner, hits in demands:
        result.append(Demand(i, scope, rate, size, overhead, tuple(map(tuple, paths)),
                             tuple(active), installed, tuple(winner), hits))
    return Report(ctx.domain, ctx.generation, ctx.number, version,
                  tuple(Link(*e) for e in links), tuple(result))


def pack(ctx, sender, recipient, kind, body, key):
    require(sender in ctx.members and recipient in ctx.members and kind in (REPORT, VOTE))
    raw = canonical([1, ctx.domain, ctx.generation, ctx.number, sender, recipient, kind, body])
    require(len(raw) <= 4064)
    bounded(json.loads(raw))
    return seal(key, LABEL, raw)


def unpack(ctx, sender, recipient, packet, key):
    raw = unseal(key, LABEL, packet)
    require(raw is not None)
    try:
        frame = json.loads(raw)
        bounded(frame)
        require(canonical(frame) == raw)
        profile, domain, generation, number, origin, target, kind, data = frame
        require((profile, domain, generation, number, origin, target) ==
                (1, ctx.domain, ctx.generation, ctx.number, sender, recipient))
        require(kind in (REPORT, VOTE))
        if kind == REPORT:
            return kind, read_report(ctx, data)
        return kind, canonical(data)
    except (TypeError, RecursionError, ValueError) as exc:
        raise ValueError("Rejected PRP frame") from exc


def lock_vote(path, ctx, member, record):
    """One durable value per member and round. Reopening must use the same database."""
    require(str(path) not in ('', ':memory:'))
    args = (ctx.domain, ctx.generation, ctx.number, member)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("""CREATE TABLE IF NOT EXISTS votes
                   (domain INTEGER, generation INTEGER, round INTEGER, member INTEGER,
                    record BLOB NOT NULL, PRIMARY KEY(domain,generation,round,member))""")
        db.execute("INSERT OR IGNORE INTO votes VALUES (?,?,?,?,?)", (*args, record))
        row = db.execute("""SELECT record FROM votes WHERE domain=? AND generation=?
                         AND round=? AND member=?""", args).fetchone()
        require(row == (record,))


class Peer:
    """Single-threaded round. The transport supplies the expected member for each endpoint."""
    def __init__(self, ctx, member, checkpoint, local, keys, journal, *, settled):
        require(settled is True and member in ctx.members)
        require(set(keys) == set(ctx.members) - {member})
        require(len(set(keys.values())) == len(keys) and all(len(k) == 32 for k in keys.values()))
        require((local.domain, local.generation, local.number) ==
                (ctx.domain, ctx.generation, ctx.number))
        self.ctx, self.member, self.keys = ctx, member, dict(keys)
        self.previous, self.journal = checkpoint, journal
        self.reports, self.votes = {member: local}, {}
        self.plan, self.blocked = None, False

    def send(self, target, kind):
        require(not self.blocked and target in self.keys)
        if kind == REPORT:
            data = payload(self.reports[self.member])
        else:
            require(kind == VOTE and self.plan is not None)
            data = json.loads(self.plan.record)
        return pack(self.ctx, self.member, target, kind, data, self.keys[target])

    def receive(self, sender, packet):
        require(not self.blocked and sender in self.keys)
        kind, item = unpack(self.ctx, sender, self.member, packet, self.keys[sender])
        table = self.reports if kind == REPORT else self.votes
        if ((sender in table and table[sender] != item) or
                (kind == VOTE and self.plan is not None and item != self.plan.record)):
            self.blocked = True
            raise ValueError("Conflicting PRP contribution")
        table[sender] = item

    def prepare(self):
        require(not self.blocked and len(self.reports) == len(self.ctx.members))
        try:
            p = propose(self.ctx, self.previous, self.reports.items(), settled=True)
            require(all(v == p.record for v in self.votes.values()))
            # Check representability before taking the durable lock.
            for target in self.keys:
                pack(self.ctx, self.member, target, VOTE, json.loads(p.record), self.keys[target])
            lock_vote(self.journal, self.ctx, self.member, p.record)
        except Exception:
            self.blocked = True
            raise
        self.plan = p
        self.votes[self.member] = p.record

    def chosen(self):
        require(not self.blocked and self.plan is not None)
        require(self.votes.keys() == set(self.ctx.members))
        require(all(v == self.plan.record for v in self.votes.values()))
        return self.plan
