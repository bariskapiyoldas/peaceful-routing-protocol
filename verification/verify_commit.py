"""Exhaustive interleaving check of commit.py on small recovery cases.

The network is the set of all messages ever sent; any of them may be delivered
at any later time, any number of times, or never. This covers loss, delay,
duplication and reordering, plus a coordinator that stops at any point.
"""
from functools import lru_cache

import commit as c
from protocol import stress
from recovery import search
from sim import I

EPOCHS = ((1, 5), (2, 8), (3, 5))   # two coordinators, one of them retries


def explore(seed, failed, fault=None, epochs=EPOCHS):
    links, demand, current = stress(seed)

    @lru_cache(maxsize=None)
    def steps_for(paths):
        r = search(links, demand, dict(paths), failed)
        if r is None:
            return ()
        out, now = [], dict(paths)
        for s in r['steps']:
            f = tuple(map(int, s['flow'].split('-')))
            out.append((f, now[f], s['via']))
            now[f] = s['via']
        return tuple(out)

    start = (tuple(c.ingress(i, current) for i in I),
             (None,) * len(epochs),           # per epoch: (steps, sent) or ()
             frozenset())
    seen, stack = {start}, [start]
    completed = 0
    while stack:
        states, coords, net = stack.pop()
        nxt = []
        for k, e in enumerate(epochs):
            co = coords[k]
            def put(value, *msgs):
                nxt.append((states, coords[:k] + (value,) + coords[k+1:],
                            net | frozenset(msgs)))
            if ('PREPARE', e) not in net:
                if k == 0 or ('PREPARE', epochs[k-1]) in net:
                    put(None, ('PREPARE', e))
                continue
            if co is None:
                got = [m for m in net if m[0] == 'PROMISE' and m[1] == e]
                # several replies from one ingress: choose any one of each
                choices = [[]]
                for i in I:
                    choices = [a + [m] for a in choices
                               for m in got if m[2] == i]
                for chosen in choices:
                    if fault == 'ignore_draining':
                        chosen = [(*m[:4], ()) for m in chosen]
                    cur = c.view(chosen, failed)
                    if cur is None:
                        put(())
                    else:
                        steps = steps_for(tuple(sorted(cur.items())))
                        if steps:
                            put((steps, 1), ('COMMIT', e, 0, *steps[0]))
                        else:
                            put(())
            elif co:
                steps, sent = co
                done = ('DONE', e, sent-1) in net or fault == 'no_drain_wait'
                if done and sent < len(steps):
                    put((steps, sent+1), ('COMMIT', e, sent, *steps[sent]))
        for n, s in enumerate(states):
            results = []
            for m in net:
                if m[0] == 'PREPARE':
                    results.append(c.on_prepare(s, m[1]))
                elif m[0] == 'COMMIT':
                    if fault == 'no_fence' and m[1] < s.promised and m[3][0] == s.id:
                        t = s._replace(promised=m[1], applied=-1)
                        t, reply = c.on_commit(t, *m[1:])
                        results.append((t._replace(promised=s.promised), reply))
                    else:
                        results.append(c.on_commit(s, *m[1:]))
            results.append(c.on_drained(s))
            for t, reply in results:
                new_net = net | {reply} if reply else net
                if t != s or new_net != net:
                    nxt.append((states[:n] + (t,) + states[n+1:], coords, new_net))
        for state in nxt:
            if state in seen:
                continue
            seen.add(state)
            used = c.occupancy(links, demand, state[0], failed)
            over = {e: v for e, v in used.items() if v > links[e].cap}
            if over:
                return dict(safe=False, states=len(seen), overload=over)
            if any(co and co[1] == len(co[0]) and ('DONE', e, co[1]-1) in state[2]
                   for e, co in zip(epochs, state[1])):
                completed += 1
            stack.append(state)
    return dict(safe=True, states=len(seen), completed_states=completed)


if __name__ == '__main__':
    print('three epochs', explore(0, 7), flush=True)
    for seed, failed in ((0, 6), (0, 5)):
        print(seed, failed, explore(seed, failed, epochs=EPOCHS[:2]), flush=True)
    for seed, failed, fault in ((0, 7, 'no_drain_wait'), (0, 5, 'ignore_draining')):
        print(seed, failed, fault, explore(seed, failed, fault, EPOCHS[:2]), flush=True)
