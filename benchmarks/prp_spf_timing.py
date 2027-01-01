"""Simulation-only counterfactuals for the dual-exit failure experiment."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor

from benchmarks.prp_boundary import run

MODES = ("baseline", "r2", "r3", "both", "withdrawal", "standby")
GAPS = (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 75, 100)


def immediate(router):
    def schedule(now):
        router.spf_at = now
    router._schedule = schedule


def expedited(router, counters, require_standby):
    """Advance pending SPF after an adjacent origin drops an installed prefix."""
    receive = router._on_lsp

    def observe(itf, body, now):
        neighbor = itf.neighbor
        before = router.lsdb.get(neighbor)
        receive(itf, body, now)
        after = router.lsdb.get(neighbor)
        if before is None or after is None or before is after:
            return
        removed = {p[:2] for p in before.prefixes} - {p[:2] for p in after.prefixes}
        if router.spf_at is None or router.spf_at <= now:
            return
        if require_standby:
            removed.intersection_update(router._best_external())
        if any(name == itf.name for table in router.fib.values()
               for prefix in removed for _, name in table.get(prefix, ())):
            router.spf_at = now
            counters["advanced"] += 1

    router._on_lsp = observe


def trial(gap, live, burst, mode, boot=1, delay_us=1000):
    if mode not in MODES or gap not in GAPS:
        raise ValueError("unknown timing trial")
    case = "internal_first" if gap == 25 else f"internal_first_{gap}"
    counters = {"advanced": 0}
    routers = {}
    initial = {}

    def setup(network):
        for rid in (1, 2, 3):
            router = routers[rid] = network.routers[rid]
            initial[rid] = router.stats["spf"]
            if mode in ("withdrawal", "standby"):
                expedited(router, counters, mode == "standby")
            elif mode == f"r{rid}" or (mode == "both" and rid in (2, 3)):
                immediate(router)

    rows = list(run(case, boot, burst, live=live, setup=setup, delay_us=delay_us))
    result = dict(delay_us=delay_us, gap_ms=gap, live=int(live), burst=int(burst), mode=mode, boot=boot)
    for row in rows:
        for key in ("loop", "unreachable", "final_from_ms"):
            result[row["traffic"] + "_" + key] = row[key]
    result.update({f"spf_{rid}": router.stats["spf"] - initial[rid]
                   for rid, router in routers.items()})
    result.update(counters)
    result["route_bytes"] = rows[0]["route_bytes"]
    return result


def matrix():
    for gap in GAPS:
        for live in (0, 1):
            for burst in (0, 1):
                for mode in MODES:
                    for boot in ((1, 2, 3) if gap == 75 else (1,)):
                        for delay in (1000, 5000):
                            yield gap, live, burst, mode, boot, delay


def execute(args):
    return trial(*args)


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(execute, matrix()))
    writer = csv.DictWriter(sys.stdout, records[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
