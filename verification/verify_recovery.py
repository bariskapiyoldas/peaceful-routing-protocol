"""Independent subset recurrence and transition replay for PRP 0.5."""
import csv
from functools import lru_cache
from pathlib import Path

from protocol import stress, key
from recovery import search
from sim import F, M, CLASS, SERVICE


def reference(links, rates, original, down):
    # Rebuild resource usage from scratch for each subset. A feasible subset
    # is reachable iff some one-move predecessor is itself reachable.
    live = [m for m in M if m != down]
    lost = [f for f in F if original[f] == down]
    healthy = [f for f in F if original[f] != down]

    def allowed(f, m):
        return min(links[f[0],m].mtu, links[m,f[1]].mtu) >= SERVICE[CLASS[f]][0]

    alt = {f: sum(live)-original[f] for f in healthy}
    choices = [f for f in healthy if allowed(f, alt[f])]
    initial = {e: link.cap-link.bg for e,link in links.items() if down not in e}

    def reserve(room, f, m):
        i,j = f
        new = room.copy()
        new[i,m] -= rates[f]
        new[m,j] -= rates[f]
        return new if min(new[i,m],new[m,j]) >= 0 else None

    @lru_cache(None)
    def reachable(mask):
        room = initial
        changed = {f for k,f in enumerate(choices) if mask & (1<<k)}
        for f in healthy:
            room = reserve(room,f,alt[f] if f in changed else original[f])
            if room is None:
                return None
        if not mask or any(reachable(mask ^ (1<<k)) is not None
                           for k in range(len(choices)) if mask & (1<<k)):
            return room
        return None

    def admit(room, n):
        if n == len(lost):
            return 0
        f = lost[n]
        best = admit(room, n+1)
        for m in live:
            if allowed(f,m):
                rest = reserve(room,f,m)
                if rest is not None:
                    best = max(best, rates[f]+admit(rest,n+1))
        return best

    opt = [(-1,0)]*3
    total = sum(rates[f] for f in lost)
    for mask in sorted(range(1<<len(choices)),key=int.bit_count):
        room = reachable(mask)
        if room is None:
            continue
        score = (admit(room,0),-mask.bit_count())
        for i,budget in enumerate((0,1,12)):
            if mask.bit_count() <= budget:
                opt[i] = max(opt[i],score)
        if opt[-1][0] == total:
            break
    reachable.cache_clear()
    return opt


def replay(links, rates, original, down, result, confirmed=True):
    """Model each reservation at its simultaneous old + new load."""
    used = {e:v.bg for e,v in links.items() if down not in e}
    flows = {key(f):f for f in F}
    active = {f:m for f,m in original.items() if m != down}
    def change(f,m,sign):
        for e in ((f[0],m),(m,f[1])):
            assert e in used and links[e].mtu >= SERVICE[CLASS[f]][0]
            used[e] += sign*rates[f]
            assert 0 <= used[e] <= links[e].cap
    for f,m in active.items():
        change(f,m,1)
    highest = max(used.values())
    moved = set()
    for step in result['steps']:
        f,m = flows[step['flow']],step['via']
        change(f,m,1)
        highest = max(highest,max(used.values()))
        if step['op']=='MOVE':
            assert f not in moved and active[f]==step['old']!=m
            assert step['require']=='DRAIN_CONFIRMED'
            if not confirmed:
                return None
            change(f,active[f],-1)
            moved.add(f)
        else:
            assert step['op']=='RESTORE' and f not in active
        active[f]=m
    assert len(moved)==result['moves']
    assert result['paths']=={key(f):m for f,m in active.items()}
    assert set(result['pending'])=={key(f) for f in F if f not in active}
    assert sum(rates[f] for f in active if original[f]==down)==result['restored']
    assert max(used.values())==result['peak']
    return highest


def run():
    if not __debug__:
        raise RuntimeError('Run without -O')
    root = Path(__file__).parent
    with (root/'results/v04-repair.csv').open() as fp:
        old = {(int(r['seed']),int(r['failed'])):int(r['reference_feasible'])
               for r in csv.DictReader(fp)}
    rows = []
    for seed in range(1000):
        case = stress(seed)
        if case is None:
            continue
        for m in M:
            opt = reference(*case,m)
            candidates = [search(*case,m,k) for k in (0,1,12)]
            peaks = [replay(*case,m,r) for r in candidates]
            assert opt == [(r['restored'],-r['moves']) for r in candidates], (seed,m)
            assert old[seed,m] == int(not candidates[0]['pending'])
            r = candidates[-1]
            rows.append([seed,m,r['affected'],*[x['restored'] for x in candidates],
                         r['moves'],len(r['pending']),r['peak'],peaks[-1]])
    assert len(rows) == len(old) == 2751
    with open('recovery.csv','w',newline='') as fp:
        writer=csv.writer(fp,lineterminator='\n')
        writer.writerow('seed failed affected pinned one unrestricted moves pending final_peak transient_peak'.split())
        writer.writerows(rows)
    print(len(rows), 'cases verified')
    print('affected and restored rate sums', [sum(r[j] for r in rows) for j in range(2,6)])
    print('full repairs', [sum(0<r[2]==r[j] for r in rows) for j in range(3,6)])
    print('partial, zero, unaffected',sum(0<r[5]<r[2] for r in rows),
          sum(r[5]==0<r[2] for r in rows),sum(r[2]==0 for r in rows))


if __name__ == '__main__':
    run()
