"""Run isolated Linux network-namespace reachability trials; not a PRP/FRR benchmark."""
import argparse
import json
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path

def run(args, check=True):
    return subprocess.run(args, text=True, capture_output=True, check=check)

def main():
    p=argparse.ArgumentParser(description="Isolated two-namespace packet probe smoke test")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--execute",action="store_true",help="Explicitly create isolated network namespaces (requires Linux root)")
    a=p.parse_args()
    if not a.execute:
        print("DRY RUN: no namespaces or routing daemons created; use --execute on disposable Linux test host")
        return
    if platform.system()!="Linux" or os.geteuid()!=0: p.error("--execute requires Linux root")
    for name in ("ip","ping"):
        if not shutil.which(name): p.error("missing binary: "+name)
    prefix="prp09-"+str(os.getpid())
    left,right=prefix+"-a",prefix+"-b"
    created=[]
    started=time.monotonic_ns()
    try:
        for name in (left,right):
            run(["ip","netns","add",name]);created.append(name)
        run(["ip","link","add",prefix+"-a","type","veth","peer","name",prefix+"-b"])
        run(["ip","link","set",prefix+"-a","netns",left])
        run(["ip","link","set",prefix+"-b","netns",right])
        for ns,iface,addr in ((left,prefix+"-a","198.18.0.1/30"),(right,prefix+"-b","198.18.0.2/30")):
            run(["ip","-n",ns,"addr","add",addr,"dev",iface])
            run(["ip","-n",ns,"link","set","lo","up"])
            run(["ip","-n",ns,"link","set",iface,"up"])
        result=run(["ip","netns","exec",left,"ping","-n","-c","3","-W","1","198.18.0.2"],check=False)
        record={"kind":"namespace-smoke-test","status":"pass" if result.returncode==0 else "fail",
                "started_monotonic_ns":started,"finished_monotonic_ns":time.monotonic_ns(),
                "kernel":platform.release(),"routing_software":"none","probe_command":"ping -n -c 3 -W 1 198.18.0.2",
                "exit_code":result.returncode,"stdout":result.stdout,"stderr":result.stderr,
                "limitations":"Direct veth reachability only; no OSPF, IS-IS, BGP, PRP, convergence, or forwarding-loop evidence."}
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(json.dumps(record,indent=2)+"\n")
        print("SMOKE TEST",record["status"],a.output)
        if result.returncode: raise SystemExit(1)
    finally:
        for name in reversed(created):
            run(["ip","netns","del",name],check=False)

if __name__=="__main__":
    main()
