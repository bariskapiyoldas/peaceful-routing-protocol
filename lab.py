"""Launch isolated OS processes. Test harness never distributes a plan."""
from router import *
from protocol import stress
import tempfile,secrets,subprocess,argparse
def lab(folder,pause=False):
    sockets=[socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for i in R]
    for s in sockets:s.bind((HOST,0))
    save(folder/'network.json',dict(run=secrets.token_hex(8),ports={i:s.getsockname()[1] for i,s in zip(R,sockets)}))
    for s in sockets:s.close()
    l,d,p=stress(0)
    for i in R:
        save(folder/f'input{i}.json',dict(links={str(b):v for (a,b),v in l.items() if a==i},
            flows={str(b):[v,p[a,b]] for (a,b),v in d.items() if a==i}))
    ps={};events=[]
    def start(i):
        ps[i]=subprocess.Popen([sys.executable,str(Path(__file__).with_name('router.py')),str(folder),str(i)])
    def stop(i):
        proc=ps.pop(i);proc.terminate();proc.wait(timeout=4)
    def wait(label,state,prev=None):
        begin=time.monotonic()
        while time.monotonic()-begin<15:
            time.sleep(.025)
            if any(proc.poll()!=None for proc in ps.values()):raise RuntimeError('daemon exited')
            try:rows=[json.loads((folder/f'status{i}.json').read_text()) for i in ps]
            except FileNotFoundError:continue
            if any(r['pid']!=ps[r['id']].pid or r['at']<begin or r['state']!=state for r in rows):continue
            if state in ('MATCH','REPAIR_MATCH'):
                q=rows[0]['proposal']
                if any(r['proposal']!=q or r['up']!=[j for j in neighbors(r['id']) if j in ps] or r['versions']!=rows[0]['versions'] or r['votes']!=sorted(ps) for r in rows):continue
                if prev and prev['paths']==q['paths']:continue
                assert q['peak']<=100
            else:
                if any(r['origins']!=sorted(ps) or r['up']!=[j for j in neighbors(r['id']) if j in ps] or r['proposal'] for r in rows):continue
                q=None
            elapsed=round(time.monotonic()-begin,3)
            events.append(dict(stage=label,seconds=elapsed,routers=rows))
            print(label,state,len(rows),elapsed,'s',q and q['peak'],flush=True)
            return q
        raise TimeoutError(label)
    try:
        for i in R:start(i)
        before=wait('boot','MATCH')
        if pause:input(f'Inspect {folder} and press Enter to continue ')
        path=folder/'input1.json';obj=json.loads(path.read_text())
        obj['links']['5'][3]=40
        save(path,obj)
        after=wait('delay_R1_R5','MATCH',before)
        assert before['view']!=after['view']
        stop(6)
        repair = wait('stop_R6','REPAIR_MATCH')
        assert repair['failed']==6 and 6 not in repair['paths'].values()
        assert after['backups']['6']=={k:repair[k] for k in ('paths','peak')}
        start(6);again=wait('restart_R6','MATCH')
        assert again==after
        assert events[1]['routers'][0]['versions']['6']!=events[3]['routers'][0]['versions']['6']
        assert after["backups"]["5"] is None
        stop(5)
        wait("stop_R5","HOLD")
        start(5)
        restored = wait("restart_R5","MATCH")
        assert restored==after
        return events
    finally:
        for i in list(ps):stop(i)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('disable optimization')
    ap=argparse.ArgumentParser();ap.add_argument('--pause',action='store_true')
    ap.add_argument('--runs',type=int,default=1);args=ap.parse_args()
    runs=[]
    for _ in range(args.runs):
        with tempfile.TemporaryDirectory() as folder:runs.append(lab(Path(folder),args.pause))
    save(Path('events.json'),runs)
