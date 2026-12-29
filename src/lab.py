"""Launch isolated OS processes. Test harness never distributes a plan."""
from router import *
from sim import I
from commit import ingress
from transport import store
from execute_lab import execute
from forwarding import Forwarding, MissingEvidence
from transport import read_state
from protocol import stress
import tempfile,secrets,subprocess,argparse
def lab(folder,pause=False,down=None,packets=False,inject=False):
    sockets=[socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for i in R]
    for s in sockets:s.bind((HOST,0))
    coord=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    coord.bind((HOST,0))
    cfg=dict(packets=packets,run=secrets.token_hex(8),ports={i:s.getsockname()[1] for i,s in zip(R,sockets)},
             coord=coord.getsockname()[1])
    save(folder/'network.json',cfg)
    group=secrets.token_hex(32)
    keys={i:secrets.token_bytes(32) for i in I}
    for s in sockets:s.close()
    l,d,p=stress(0)
    for i in R:
        save(folder/f'input{i}.json',dict(links={str(b):v for (a,b),v in l.items() if a==i},
            flows={str(b):[v,p[a,b]] for (a,b),v in d.items() if a==i}))
    for i in I:
        store(folder/f'ingress-{i}.json',ingress(i,p))
    ps={};events=[];data=None
    def start(i):
        env=dict(os.environ,PRP_GROUP=group)
        if i in I:env['PRP_INGRESS']=keys[i].hex()
        ps[i]=subprocess.Popen([sys.executable,str(Path(__file__).with_name('router.py')),str(folder),str(i)],env=env)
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
            if state in ('MATCH','REPAIR_MATCH','PARTIAL_MATCH'):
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
        for failed, state in [(6,'REPAIR_MATCH'), (5,'PARTIAL_MATCH'), (7,'REPAIR_MATCH')]:
            if down and down!=failed:continue
            expected = after['backups'][str(failed)]
            generation = events[-1]['routers'][0]['versions'][str(failed)]
            if packets:
                data=Forwarding(p,inject=inject)
                data.fail(failed)
            stop(failed)
            result = wait(f'stop_R{failed}',state)
            assert result['failed'] == failed and failed not in result['paths'].values()
            assert expected == {k: result[k] for k in expected}
            assert result['restored'] == {5:146, 6:80, 7:56}[failed]
            if down:
                row=events[-1]['routers'][0]
                versions={int(k):v for k,v in row['versions'].items()}
                blocked=False
                try:
                    execute(coord,cfg,keys,folder,ballot(result,versions),result,(l,d,p),data)
                except MissingEvidence:
                    if not inject or data.drop is None:
                        raise
                    f,_=data.drop
                    state=read_state(folder/f'ingress-{f[0]}.json')
                    if state.draining!=((f,p[f]),) or len(data.steps)!=1:
                        raise RuntimeError('unexpected release or advance')
                    blocked=True
                if data:
                    if blocked != inject:
                        raise RuntimeError('unexpected drain outcome')
                    report=data.finish()
                    report['blocked']=blocked
                    events[-1]['packets']=report
                    print('UDP',failed,'blocked',blocked,'steps',len(data.steps),flush=True)
                return events
            start(failed)
            restored = wait(f'restart_R{failed}','MATCH')
            assert restored == after
            assert events[-1]['routers'][0]['versions'][str(failed)] != generation
        return events
    finally:
        if data:data.close()
        coord.close()
        for i in list(ps):stop(i)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('disable optimization')
    ap=argparse.ArgumentParser();ap.add_argument('--pause',action='store_true')
    ap.add_argument('--execute',type=int,choices=[5,6,7])
    ap.add_argument('--packets',action='store_true')
    ap.add_argument('--drop-last-old',action='store_true')
    ap.add_argument('--runs',type=int,default=1);args=ap.parse_args()
    if args.packets and not args.execute:ap.error('--packets needs --execute')
    if args.drop_last_old and (not args.packets or args.execute not in (5,7)):
        ap.error('drop experiment needs --packets and --execute 5 or 7')
    runs=[]
    for _ in range(args.runs):
        with tempfile.TemporaryDirectory() as folder:runs.append(lab(Path(folder),args.pause,args.execute,args.packets,args.drop_last_old))
    save(Path('events.json'),runs)
