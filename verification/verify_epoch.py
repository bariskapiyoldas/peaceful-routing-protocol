"""Two individually feasible recovery plans with a delayed command."""
from commit import ingress, on_commit, on_prepare, occupancy, view
from sim import I, F, E, Link, load, spines


def witness():
    a, b = (1,8), (2,8)
    net = {e: Link(100,9000,10,1,0,0,30 if e==(5,8) else 0) for e in E}
    rate = {f: 40 if f in (a,b) else 0 for f in F}
    initial = {f: 7 if f in (a,b) else 6 for f in F}
    assert max(load(net,rate,initial).values()) <= 100
    for first,second in [(a,b),(b,a)]:
        target = {**initial,first:5,second:6}
        assert max(load(net,rate,target).values()) == 70
        assert all(m in spines(f,net) for f,m in target.items())
    states = {i:ingress(i,initial) for i in I}
    old, fresh = (1,5),(2,8)
    for e in (old, fresh):
        replies=[]
        for i in I:
            states[i],reply = on_prepare(states[i],e)
            replies.append(reply)
        assert view(replies,7) == initial
        # Old coordinator sends A -> 5, but delivery is delayed.
    states[2],_ = on_commit(states[2],fresh,0,b,7,5)
    before=states[1]
    states[1],_ = on_commit(before,old,0,a,7,5)
    assert states[1]==before
    guarded=occupancy(net,rate,states.values(),7)[5,8]
    # Negative control only. Simulate an ingress that forgot its promise.
    states[1],_ = on_commit(before._replace(promised=old),old,0,a,7,5)
    return guarded, occupancy(net,rate,states.values(),7)[5,8]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    print('protected, lost promise (Gbit/s)',witness())
