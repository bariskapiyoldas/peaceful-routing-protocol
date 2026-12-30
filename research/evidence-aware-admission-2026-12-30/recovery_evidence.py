"""Causal finite-backlog model. Python standard library only.
All rates in Gbit/s, all backlogs in Gbit, steps one second.
Controller receives only delivered reports; ground truth kept in trace generator.
"""
from dataclasses import dataclass, replace
from collections import defaultdict
import random, csv, json, argparse
from pathlib import Path

C, B, N = 100, 57, 20
CAPS = (19, 19)
H = 24
EPOCH = 2
POLICIES = ("path_ack", "drain", "component_drain", "validated_bound", "unchecked_bound")
@dataclass(frozen=True)
class Report:
    source: int
    epoch: int
    scope: str
    observed: int
    received: int
    backlog: int
    authenticated: bool = True

@dataclass(frozen=True)
class Config:
    name: str
    period: int = 2
    lag: int = 3
    loss: float = 0.1
    quant: int = 5
    fence_delay: int = 2
    missing: bool = False
    no_fence: bool = False
    inject_stale: bool = False
    inject_wrong_scope: bool = False

CONFIGS = (
    Config("nominal"),
    Config("fast_reports", period=1, lag=1, loss=0),
    Config("slow_reports", period=4, lag=6, loss=.25),
    Config("coarse_reports", quant=20),
    Config("missing_source", missing=True),
    Config("stale_epoch", inject_stale=True),
    Config("wrong_scope", inject_wrong_scope=True),
    Config("unknown_fence", no_fence=True, inject_stale=True),
)

@dataclass
class Trace:
    actual: list
    reports: list
    fence_received: int | None

def generate(seed, cfg, horizon=H):
    # Separate RNG streams ensure workload matched across telemetry configurations.
    work = random.Random(seed)
    obs = random.Random(seed ^ 0x9E3779B9)
    q = [work.randrange(0,151), work.randrange(0,151)]
    actual, reports = [], []
    for t in range(horizon):
        if cfg.no_fence and t in (4, 10, 16):
            q[0] += 60   # previously pending injections; no trusted cessation
            q[1] += 60
        if t % cfg.period == 0:
            for i in range(2):
                if cfg.missing and i == 1:
                    continue
                if obs.random() >= cfg.loss:
                    bound = ((q[i] + cfg.quant - 1) // cfg.quant) * cfg.quant
                    reports.append(Report(i, EPOCH, "link-A", t,
                                          t + obs.randint(0,cfg.lag), bound))
        # Per-source offered traffic capped independently, but variable service.
        d = [min(q[i], work.randrange(0, CAPS[i]+1)) for i in range(2)]
        q = [q[i]-d[i] for i in range(2)]
        actual.append(sum(d))
    if cfg.inject_stale:
        reports.extend(Report(i, EPOCH-1, "link-A", -1, 0, 0) for i in range(2))
    if cfg.inject_wrong_scope:
        reports.extend(Report(i, EPOCH, "link-B", 0, 0, 0) for i in range(2))
    return Trace(actual, reports, None if cfg.no_fence else cfg.fence_delay)

class Controller:
    def __init__(self, policy, new=N):
        self.policy = policy
        self.new = new
        self.bounds = [None, None]
        self.pending = []
        self.admitted = False

    def step(self,t, delivered, fence_received):
        p = self.policy
        if p == "path_ack":
            claim = 0
        elif p == "unchecked_bound":
            for r in delivered:
                if r.source in (0,1) and r.backlog >= 0:
                    old = self.bounds[r.source]
                    self.bounds[r.source] = r.backlog if old is None else min(old,r.backlog)
            claim = sum(cap if v is None else min(cap,v) for cap,v in zip(CAPS,self.bounds))
        else:
            # Reports received before authenticated fence proof are buffered,
            # never used until its valid-from boundary (0) is certified.
            self.pending.extend(delivered)
            if fence_received is not None and t >= fence_received:
                for r in self.pending:
                    if (r.authenticated and r.epoch == EPOCH and r.scope == "link-A"
                        and r.source in (0,1) and 0 <= r.observed <= r.received <= t
                        and r.backlog >= 0):
                        old = self.bounds[r.source]
                        self.bounds[r.source] = r.backlog if old is None else min(old,r.backlog)
                self.pending.clear()
            if p == "drain":
                claim = 0 if self.bounds == [0,0] else sum(CAPS)
            elif p == "component_drain":
                claim = sum(cap for cap,v in zip(CAPS,self.bounds) if v != 0)
            else:
                claim = sum(cap if v is None else min(cap,v) for cap,v in zip(CAPS,self.bounds))
        if B+self.new+claim <= C:
            self.admitted = True
        return claim, self.admitted

def evaluate(trace, policy, new=N):
    by_time = defaultdict(list)
    for r in trace.reports:
        by_time[r.received].append(r)
    ctrl = Controller(policy,new)
    first = None
    exceed = 0
    bad_bound = 0
    for t,actual in enumerate(trace.actual):
        claim, admitted = ctrl.step(t, by_time[t], trace.fence_received)
        bad_bound += actual > claim
        if admitted and first is None: first = t
        exceed += B + actual + (new if admitted else 0) > C
    return dict(first=first, exceed=exceed, bad_bound=bad_bound,
                wait=len(trace.actual) if first is None else first)

def run(cases=1000, seed=2027):
    rows = []
    for cfg in CONFIGS:
        for k in range(cases):
            trace = generate(seed*100000+k, cfg)
            for p in POLICIES:
                result = evaluate(trace, p)
                rows.append(dict(config=cfg.name, case=k, seed=seed, policy=p,
                                 reports_delivered=sum(r.received < H for r in trace.reports),
                                 **result))
    return rows

def summarize(rows):
    g=defaultdict(list)
    for row in rows: g[row["config"],row["policy"]].append(row)
    return [dict(config=c,policy=p,cases=len(rs),
                 admitted=sum(r["first"] is not None for r in rs),
                 unsafe_cases=sum(r["exceed"]>0 for r in rs),
                 unsafe_intervals=sum(r["exceed"] for r in rs),
                 invalid_bound_cases=sum(r["bad_bound"]>0 for r in rs),
                 restricted_wait=round(sum(r["wait"] for r in rs)/len(rs),3),
                 mean_reports=round(sum(r["reports_delivered"] for r in rs)/len(rs),3))
            for (c,p),rs in g.items()]

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--cases", type=int, default=1000)
    a.add_argument("--seed",type=int,default=2027)
    a.add_argument("--output",type=Path,default=Path("results"))
    args=a.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows=run(args.cases,args.seed)
    summary=summarize(rows)
    for name,data in [("cases",rows),("summary",summary)]:
        with (args.output/f"{name}-{args.seed}.csv").open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    print(json.dumps(summary,indent=2))

if __name__ == "__main__":
    main()
