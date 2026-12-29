"""PRP 0.2. One isolated epoch, explicit two-hop paths, no device access."""
import json,hashlib,itertools,random,statistics,csv,socket
from sim import R,I,F,CLASS,SERVICE,legs,load,make,spines,cost

def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(o):return hashlib.sha256(encode(o)).hexdigest()
def initial():
    return {f:(5+(f[0]+f[1])%(2 if CLASS[f]=='bulk' else 3)) for f in F}
def key(f):return '%d-%d'%f
def plan(links,d,p,guard):
    cur=load(links,d,p)
    # Upper bound under independent old/new choices for every flow.
    bound=cur.copy()
    if guard and any(cur[e]>links[e].cap for e in cur):raise ValueError("infeasible starting state")
    out=dict(p)
    for f in sorted(F,key=lambda f:(-d[f],f)):
        old=p[f]
        candidates=[]
        for m in spines(f,links):
            extra=0 if m==old else d[f]
            if guard and m!=old and any(bound[e]+extra>links[e].cap for e in legs(f,m)):continue
            candidates.append((round(cost(f,m,links,cur,extra),9),m))
        best,m=min(candidates)
        if m==old or best>0.8*cost(f,old,links,cur):continue
        for e in legs(f,old):cur[e]-=d[f]
        for e in legs(f,m):
            cur[e]+=d[f]
            bound[e]+=d[f]
        out[f]=m
    return out

def message(i,epoch,view,paths):
    return dict(version=2,kind='READY',origin=i,epoch=epoch,view=view,
                plan=digest({key(f):v for f,v in paths.items()}))
def ready(i,own,arrivals):
    peers={i}
    for raw in arrivals:
        try:
            obj=json.loads(raw)
            j=obj['origin']
            if type(j)!=int or j not in R or j==i:return False
            if raw!=encode(dict(own,origin=j)):return False
            peers.add(j)
        except (ValueError,KeyError,TypeError):return False
    return peers==set(R)
def scenario(seed):
    l,d=make('shift',seed,seed%60)
    p=initial()
    assert all(p[f] in spines(f,l) for f in F)
    return l,d,p
def stress(seed):
    rng=random.Random(seed+4711)
    l,d,p=scenario(seed)
    l={e:v._replace(bg=rng.randint(10,42)) for e,v in l.items()}
    d={f:rng.randint(12,42) for f in F}
    p={}
    for f in sorted(F,key=lambda f:-d[f]):
        u=load(l,d,p)
        options=[m for m in spines(f,l) if all(u[e]+d[f]<=100 for e in legs(f,m))]
        if not options:return None
        p[f]=rng.choice(options)
    return l,d,p
def snapshot(l,d,p):
    return digest([[list(e),v] for e,v in sorted(l.items())]+[[list(f),d[f],p[f],CLASS[f]] for f in F]+[SERVICE])
def peak(l,d,p):return max(load(l,d,p).values()) # all capacities 100
def apply(p,q,active):return {f:q[f] if f[0] in active else p[f] for f in F}
def masks():
    return [set(i for i in I if k>>(i-1)&1) for k in range(16)]
def sample(seed,profile):
    rng=random.Random(seed+321)
    lag,loss,skew={'clean':(10,0,1),'late':(50,0,5),'loss':(10,.02,1),'mixed':(50,.02,5)}[profile]
    offsets={i:rng.uniform(-skew,skew) for i in R}
    # send at local t=0, receive deadline at local t=45 ms
    return {i:[j for j in R if j!=i and rng.uniform(1,lag)+offsets[i]-offsets[j]<=45 and rng.random()>=loss] for i in I}
def experiment(generator):
    rows=[]
    for seed in range(1000):
        inp=generator(seed)
        if inp is None:continue
        l,d,p=inp
        if peak(l,d,p)>100:continue
        view=snapshot(l,d,p)
        for guard in (False,True):
            q=plan(l,d,p,guard)
            msgs={i:message(i,seed,view,q) for i in R}
            wire={i:encode(v) for i,v in msgs.items()}
            worst=max(peak(l,d,apply(p,q,s)) for s in masks())
            if guard:assert worst<=100
            for profile in ('clean','late','loss','mixed'):
                recv=sample(seed,profile)
                active={i for i in I if ready(i,msgs[i],[wire[j] for j in recv[i]])}
                new=apply(p,q,active)
                rows.append([seed,profile,int(guard),peak(l,d,p),peak(l,d,q),worst,peak(l,d,new),
                             len(active),sum(new[f]!=p[f] for f in F),''.join(map(str,sorted(active)))])
    with open(generator.__name__+".csv",'w') as fp:
        w=csv.writer(fp);w.writerow('seed profile guard old target worst actual ready moves ingress'.split());w.writerows(rows)
    for profile in ('clean','late','loss','mixed'):
        for g in (0,1):
            a=[r for r in rows if r[1:3]==[profile,g]]
            print(profile,g,len(a),'target_over',sum(r[4]>100 for r in a),'mixed_risk_only',sum(r[4]<=100<r[5] for r in a),'actual_over',sum(r[6]>100 for r in a),'mean_peak',round(statistics.mean(r[6] for r in a),2),'ready4',sum(r[7]==4 for r in a),'moves',sum(r[8] for r in a))
def udp():
    l,d,p=scenario(0)
    peers=[]
    try:
        for i in R:
            s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.bind(('127.0.0.1',0));s.settimeout(2);peers.append(s)
        local={}
        for i,s in enumerate(peers,1):
            local[i]=message(i,0,snapshot(l,d,p),plan(l,d,p,True))
            for t in peers:
                if t!=s:s.sendto(encode(local[i]),t.getsockname())
        for i,s in enumerate(peers,1):
            assert ready(i,local[i],[s.recv(1024) for _ in range(9)])
        print('10 UDP endpoints, 90 READY datagrams verified')
    finally:
        for s in peers:s.close()
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O')
    udp();experiment(scenario);experiment(stress)
