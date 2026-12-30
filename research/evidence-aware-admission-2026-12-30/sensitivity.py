"""Reproduce additional paired headroom sweep and nominal confidence intervals."""
from recovery_evidence import *
from statistics import mean, stdev
import math

def main():
    out=Path("results"); out.mkdir(exist_ok=True)
    traces=[generate(202700000+k,CONFIGS[0]) for k in range(1000)]
    rows=[]
    for n in (10,20,30,35,40):
        for p in POLICIES:
            rs=[evaluate(tr,p,n) for tr in traces]
            rows.append(dict(new=n,policy=p,admitted=sum(r['first'] is not None for r in rs),
                unsafe_cases=sum(r['exceed']>0 for r in rs),restricted_wait=mean(r['wait'] for r in rs)))
    with (out/"headroom-2027.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for seed in (2027,2028,2029):
        rows=list(csv.DictReader((out/f"cases-{seed}.csv").open()))
        ns=[r for r in rows if r["config"]=="nominal"]
        waits={p:{int(r["case"]):int(r["wait"]) for r in ns if r["policy"]==p} for p in POLICIES}
        D=[waits["component_drain"][k]-waits["validated_bound"][k] for k in sorted(waits["component_drain"])]
        m=mean(D); margin=1.96*stdev(D)/math.sqrt(len(D))
        print(seed,m,m-margin,m+margin)

if __name__=="__main__":main()
