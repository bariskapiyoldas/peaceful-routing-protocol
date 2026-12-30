import csv
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
import matplotlib.pyplot as plt
from pathlib import Path
r=list(csv.DictReader(open("results/headroom-2027.csv")))
colors=["#222222","#777777","#1d6689"]
fig,ax=plt.subplots(figsize=(3.4,2.0))
for p,label,c,m in zip(["drain","component_drain","validated_bound"],
                       ["All-drain","Component-drain","Validated bound"],colors,["s","^","o"]):
    a=[x for x in r if x["policy"]==p]
    ax.plot([int(x["new"]) for x in a],[float(x["restricted_wait"]) for x in a],label=label,color=c,marker=m,lw=1.25,ms=3.5)
ax.set_xlabel("New demand (Gbit/s)",fontsize=8)
ax.set_ylabel("Restricted wait (s)",fontsize=8)
ax.tick_params(labelsize=7)
ax.set_ylim(5.5,14.5)
ax.grid(axis="y",alpha=.25)
ax.legend(loc="lower right",fontsize=6.5,frameon=False)
fig.tight_layout(pad=.4)
fig.savefig("headroom.pdf")
