"""Cross-check constrained repair by enumerating both surviving transits."""
import csv
from itertools import product
from collections import Counter
from protocol import stress
from repair import repair
from sim import F, M, CLASS, SERVICE


def allowed(l, d, p, q, failed):
    loads = {e: v.bg for e, v in l.items() if failed not in e}
    for f in F:
        i, j = f
        m = q[f]
        if m == failed or m not in M or (p[f] != failed and m != p[f]):
            return False
        for e in [(i, m), (m, j)]:
            if l[e].mtu < SERVICE[CLASS[f]][0]:
                return False
            loads[e] += d[f]
            if loads[e] > l[e].cap:
                return False
    return True


def possible(l, d, p, failed):
    affected = [f for f in F if p[f] == failed]
    for choice in product([m for m in M if m != failed], repeat=len(affected)):
        if allowed(l, d, p, {**p, **dict(zip(affected, choice))}, failed):
            return True
    return False


def verify():
    totals = Counter()
    rows = []
    for seed in range(1000):
        case = stress(seed)
        if not case:
            continue
        l, d, p = case
        for failed in M:
            result = repair(l, d, p, failed)
            feasible = possible(l, d, p, failed)
            if feasible != (result is not None) or (feasible and not allowed(l,d,p,result,failed)):
                raise AssertionError((seed, failed))
            n = sum(m == failed for m in p.values())
            state = 'unaffected' if n == 0 else 'repaired' if feasible else 'blocked'
            totals[failed, state] += 1
            rows.append([seed, failed, n, state, int(feasible)])
    with open('repair.csv', 'w', newline='') as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(['seed','failed','affected_flows','outcome','reference_feasible'])
        w.writerows(rows)
    print(len(rows), 'checked', sorted(totals.items()))


if __name__ == '__main__':
    verify()
