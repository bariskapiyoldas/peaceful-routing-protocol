"""PRP v0.1. Offline, standard-library-only model. All input rates in Gbit/s."""
import csv, random, statistics, time, sys, platform
from pathlib import Path
from itertools import product
from collections import defaultdict
from typing import NamedTuple
R=tuple(range(1,11)); I=R[:4]; M=R[4:7]; D=R[7:]
F=tuple(product(I,D))
E=tuple(product(I,M))+tuple(product(M,D))
MODES=('SPF','Local','Shared','LocalFast','SharedFast','SharedRetryFast')
CASES=('steady','burst','shift','failure')
DT=10; HOLD=6; HITS=3; GAIN=0.20; STEPS=60
# service: required MTU, bottleneck weight, latency weight, jitter weight, loss weight
SERVICE={'bulk':(8000,0.70,0.1,0.05,0.15),'interactive':(1400,0.20,0.45,0.15,0.20),'ordinary':(1500,0.50,0.25,0.05,0.20)}
CLASS={f:('ordinary','interactive','bulk')[(f[0]+f[1])%3] for f in F}
class Link(NamedTuple):
    cap:int; mtu:int; cost:int; delay:float; jitter:float; loss:float; bg:int
def legs(f,m):return ((f[0],m),(m,f[1]))
def spines(f,links):
    return [m for m in M if all(e in links and links[e].mtu>=SERVICE[CLASS[f]][0] for e in legs(f,m))]
def spf(f,links):
    return min(spines(f,links),key=lambda m:(sum(links[e].cost for e in legs(f,m)),m))
def make(case,seed,t):
    rng=random.Random(seed*10000+t)
    demand={}
    for i,d in F:
        v=9+((i+3*d+seed)%6)+rng.randint(-1,1)
        if case in ('burst','failure') and 14<=t<45 and d==8:v+=13
        if case=='shift' and d==8+(t//8)%3:v+=10
        demand[i,d]=v
    links={}
    for e in E:
        if case=='failure' and e==(5,8) and 24<=t<37:continue
        m=e[0] if e[0] in M else e[1]
        j=m-5
        bg=7+((e[0]*7+e[1]+seed)%9)+rng.randint(-2,2)
        if case in ('burst','failure') and e==(5,8) and 14<=t<45:bg+=32
        if case=='shift' and e==(5+(t//8)%3,8+(t//8)%3):bg+=40
        links[e]=Link(100,(9000,9000,1500)[j],10+j,(1,1.5,2.2)[j]+rng.randint(0,4)/20,
                      .1+.04*j+rng.randint(0,2)/100,(1+j+rng.randint(0,2))/10000,bg)
    return links,demand
def load(links,demand,plan):
    u={e:l.bg for e,l in links.items()}
    for f,m in plan.items():
        for e in legs(f,m):u[e]+=demand[f]
    return u
def measures(f,m,links,u,delta=0):
    # synthetic per-path estimate, conditional on offered load
    peak=delay=jitter=0.;survival=1.
    for e in legs(f,m):
        l=links[e];x=(u[e]+delta)/l.cap
        peak=max(peak,x);q=min(x,1)**4
        delay+=l.delay+3*q;jitter+=l.jitter+.6*q
        survival*=(1-l.loss)/max(1,x)
    return peak,delay,jitter,1-survival
def cost(f,m,links,u,delta=0):
    x,d,j,p=measures(f,m,links,u,delta)
    _,a,b,c,h=SERVICE[CLASS[f]]
    return a*x*x+b*d/10+c*j/2+h*p/.01+10*max(0,x-1)
def propose(f,links,demand,plan,u):
    cur=plan[f];old=cost(f,cur,links,u)
    # distinct spines have disjoint two-hop paths for the same flow
    new,m=min((cost(f,m,links,u,0 if m==cur else demand[f]),m) for m in spines(f,links))
    return m if m!=cur and new<=(1-GAIN)*old else cur
def decide(mode,links,demand,plan,last,history,t):
    if mode=='SPF':return {f:spf(f,links) for f in F},{}
    u=load(links,demand,plan);out=dict(plan);next_h={};ready=[]
    for f in F:
        urgent=mode.endswith("Fast") and any(u[e]>links[e].cap for e in legs(f,plan[f]))
        if not urgent and t-last[f]<HOLD:continue
        m=propose(f,links,demand,plan,u)
        if m==plan[f]:continue
        a,n=history.get(f,(None,0));n=n+1 if m==a else 1
        next_h[f]=(m,n)
        if n>=HITS or urgent:ready.append(f)
    # Local: all decisions use the same pre-migration load.
    # Shared: recheck each intent against earlier accepted moves.
    for f in sorted(ready,key=lambda f:(-demand[f],f)):
        m=next_h[f][0]
        if mode.startswith('Shared'):
            alternative=propose(f,links,demand,out,u)
            if alternative!=m:
                if mode!='SharedRetryFast' or alternative==plan[f] or not any(u[e]>links[e].cap for e in legs(f,plan[f])):continue
                m=alternative
            for e in legs(f,plan[f]):u[e]-=demand[f]
            for e in legs(f,m):u[e]+=demand[f]
        out[f]=m;del next_h[f]
    return out,next_h
def flood(links,demand,plan,last,hist,t):
    # Each origin advertises its own links and ingress demands. Synchronous rounds.
    adj={i:set() for i in R}
    for i,j in links:adj[i].add(j);adj[j].add(i)
    db={i:{i:(t,tuple((e,l) for e,l in links.items() if e[0]==i),
              tuple((f,demand[f],plan[f],last[f],hist.get(f)) for f in F if f[0]==i))} for i in R}
    for _ in range(len(R)):
        if all(len(v)==len(R) for v in db.values()):break
        nxt={i:dict(db[i]) for i in R}
        for i in R:
            for j in adj[i]:nxt[i].update(db[j])
        db=nxt
    return db
def replica(view,t,mode='Shared'):
    if set(view)!=set(R) or any(a!=t for a,b,c in view.values()):return None
    links={};demand={};plan={};last={};hist={}
    for origin in sorted(view):
        epoch,edges,flows=view[origin];links.update(edges)
        for f,v,m,l,h in flows:
            demand[f]=v;plan[f]=m;last[f]=l
            if h:hist[f]=h
    return decide(mode,links,demand,plan,last,hist,t)
def agree(db,t,mode="Shared"):
    results=[replica(db[i],t,mode) for i in R]
    if None in results or any(r!=results[0] for r in results):return None
    return results[0]
def run(case,seed,mode,steps=STEPS):
    plan={};last={};hist={};rows=[]
    for t in range(steps):
        links,demand=make(case,seed,t)
        if not plan:
            plan={f:spf(f,links) for f in F};last={f:0 for f in F}
        forced=0
        for f in F:
            if plan[f] not in spines(f,links):
                plan[f]=spf(f,links);last[f]=t;hist.pop(f,None);forced+=1
        if mode.startswith('Shared'):
            db=flood(links,demand,plan,last,hist,t)
            out=agree(db,t,mode)
            assert out is not None
            new,h=out
        else:new,h=decide(mode,links,demand,plan,last,hist,t)
        moves=0
        for f in F:
            assert new[f] in spines(f,links)
            if new[f]!=plan[f]:
                if mode!='SPF' and t-last[f]<HOLD:
                    assert mode.endswith('Fast') and any(load(links,demand,plan)[e]>links[e].cap for e in legs(f,plan[f]))
                last[f]=t;moves+=1
        plan,hist=new,h;u=load(links,demand,plan)
        assert sum(u.values())==sum(l.bg for l in links.values())+2*sum(demand.values())
        delay=sum(demand[f]*measures(f,plan[f],links,u)[1] for f in F)/sum(demand.values())
        peak=max(u[e]/l.cap for e,l in links.items())
        rows.append(dict(case=case,seed=seed,mode=mode,seconds=t*DT,peak_pct=round(peak*100,4),
           over=int(peak>1),excess=sum(max(0,u[e]-l.cap) for e,l in links.items()),
           delay_ms=round(delay,6),moves=moves,forced=forced,paths=' '.join(str(plan[f]) for f in F)))
    return rows
def bench():
    # One decision including proposal generation, excluding flood, scheduling and I/O.
    links,demand=make('burst',2,20);plan={f:spf(f,links) for f in F}
    last={f:0 for f in F};hist=decide('Local',links,demand,plan,last,{},18)[1]
    hist=decide('Local',links,demand,plan,last,hist,19)[1]
    db=flood(links,demand,plan,last,hist,20)
    ans=[]
    for name,fn in [(m,lambda m=m:decide(m,links,demand,plan,last,hist,20)) for m in MODES]+[('All10',lambda:agree(db,20))]:
        for _ in range(20):fn()
        samples=[]
        for _ in range(300):
            start=time.perf_counter_ns();fn();samples.append((time.perf_counter_ns()-start)/1000)
        ans.append(dict(operation=name,median_us=round(statistics.median(samples),2),p95_us=round(sorted(samples)[284],2)))
    return ans
def write(path,rows):
    with path.open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main(folder):
    if not __debug__:raise RuntimeError('Do not use -O')
    root=Path(folder);root.mkdir(exist_ok=True)
    rows=[]
    for case,seed,mode in product(CASES,range(10),MODES):rows.extend(run(case,seed,mode))
    stats=[]
    for case,mode in product(CASES+('all',),MODES):
        subset=[r for r in rows if (r['case']==case or case=='all') and r['mode']==mode]
        avg=lambda k:statistics.mean(x[k] for x in subset)
        stats.append(dict(case=case,mode=mode,epochs=len(subset),over=sum(x['over'] for x in subset),
            mean_peak_pct=round(avg('peak_pct'),2),max_peak_pct=max(x['peak_pct'] for x in subset),
            mean_excess_gbps=round(avg('excess'),3),mean_delay_ms=round(avg('delay_ms'),3),
            moves=sum(x['moves'] for x in subset),forced=sum(x['forced'] for x in subset)))
    write(root/'epochs.csv',rows);write(root/'summary.csv',stats);write(root/'timing.csv',bench())
    print(platform.python_version(),len(rows),'rows')
if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'results')
