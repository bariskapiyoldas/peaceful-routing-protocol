"""Loopback-only PRP transport preview control plane. No kernel route changes."""
import json, os, sys, time, socket, select
from pathlib import Path
from protocol import R, F, key, snapshot, digest, encode, plan, peak, spines
from transport import seal, unseal, Endpoint
from sim import Link, E, M
from recovery import search as backup
TICK=.25
DEAD=1.25
HOST='127.0.0.1'
def neighbors(i):
    return sorted(b if a==i else a for a,b in E if i in (a,b))
def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_bytes(encode(obj))
    tmp.replace(path)
def valid(i,x):
    if not isinstance(x,dict) or set(x)!={'links','flows','up'}:return False
    if not isinstance(x['up'],list) or any(type(j)!=int or j not in neighbors(i) for j in x['up']):return False
    if not isinstance(x['links'],dict) or not isinstance(x['flows'],dict):return False
    if set(x['links'])!={str(b) for a,b in E if a==i}:return False
    if set(x['flows'])!={str(b) for a,b in F if a==i}:return False
    for v in x['links'].values():
        if not isinstance(v,list) or len(v)!=7:return False
        if not all(type(z) in (int,float) and 0<=z<=1e9 for z in v):return False
        if not v[0] or v[5]>1:return False
    for v in x['flows'].values():
        if not isinstance(v,list) or len(v)!=2 or any(type(z)!=int for z in v):return False
        if not 0<=v[0]<=10**9 or v[1] not in (5,6,7):return False
    return True
def solve(db):
    missing = set(R) - set(db)
    if set(db) - set(R) or len(missing) > 1 or not missing.issubset(M):
        return None
    links, demand, current = {}, {}, {}
    for i, x in db.items():
        expected = [j for j in neighbors(i) if j in db]
        if not valid(i, x) or sorted(x['up']) != expected:
            return None
        for j, v in x['links'].items():
            if int(j) in db:
                links[i, int(j)] = Link(*v)
        for j, (rate, m) in x['flows'].items():
            demand[i, int(j)] = rate
            current[i, int(j)] = m
    view = snapshot(links, demand, current)
    if missing:
        failed = next(iter(missing))
        result = backup(links, demand, current, failed)
        if result is None or (result['affected'] and not result['restored']):
            return None
        return dict(view=view, failed=failed, **result)
    if any(current[f] not in spines(f, links) for f in F):
        return None
    try:
        q = plan(links, demand, current, True)
    except ValueError:
        return None
    backups = {str(m): backup(links, demand, current, m) for m in M}
    return dict(view=view, paths={key(f): q[f] for f in F},
                peak=peak(links, demand, q), backups=backups)


def ballot(proposal, versions):
    return digest([proposal, sorted(versions.items())])


def decision(proposal, versions, received):
    if proposal is None:
        return 'HOLD', []
    h = ballot(proposal, versions)
    votes = sorted(i for i in versions if received.get(i) == h)
    if votes != sorted(versions):
        return 'WAIT', votes
    if proposal.get('pending'):
        return 'PARTIAL_MATCH', votes
    return ('REPAIR_MATCH' if 'failed' in proposal else 'MATCH'), votes


class Node:
    def __init__(self,folder,i):
        self.folder=folder;self.i=i
        cfg=json.loads((folder/'network.json').read_text())
        self.run=cfg['run'];self.peers={cfg['ports'][str(j)]:j for j in neighbors(i)}
        self.group=bytes.fromhex(os.environ.pop('PRP_GROUP'))
        self.coord=cfg['coord']
        self.endpoint=None
        if i in range(1,5):
            self.endpoint=Endpoint(folder,i,self.run,bytes.fromhex(os.environ.pop('PRP_INGRESS')),
                                   'RX_DRAIN' if cfg.get('packets') else 'LAB_DRAIN')
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        self.sock.bind((HOST,cfg['ports'][str(i)]))
        self.last_local=None;self.live={};self.records={};self.high={};self.tx=self.rx=0
    def send(self,msg,skip=None):
        raw=seal(self.group,b'PRP/control/',encode(msg))
        for port in self.peers:
            if port!=skip:self.sock.sendto(raw,(HOST,port));self.tx+=1
    def originate(self,kind,payload):
        msg=[6,self.run,kind,self.i,time.monotonic_ns(),payload]
        self.send(msg)
        if kind!='HELLO':self.records[kind,self.i]=(time.monotonic(),payload)
    def receive(self):
        raw,(host,port)=self.sock.recvfrom(4097)
        if host!=HOST:return
        if port==self.coord and self.endpoint:
            reply=self.endpoint.accept(raw)
            if reply:self.sock.sendto(reply,(host,port))
            return
        if port not in self.peers:return
        raw=unseal(self.group,b'PRP/control/',raw)
        if raw is None:return
        try:
            packet=json.loads(raw)
            if type(packet)!=list:return
            v,run,kind,i,seq,x=packet
        except (ValueError,TypeError,RecursionError):return
        if v!=6 or run!=self.run or kind not in ('HELLO','STATE','READY'):return
        if type(i)!=int or i not in R or i==self.i or type(seq)!=int:return
        if not 0<=time.monotonic_ns()-seq<DEAD*1e9:return
        if seq<=self.high.get((kind,i),0):return
        if kind=='HELLO':
            if self.peers[port]!=i:return
            self.live[i]=time.monotonic()
        else:
            if kind=='STATE':
                if type(x)!=list or len(x)!=2 or type(x[0])!=int:return
                if not 0<x[0]<=seq or not valid(i,x[1]):return
            if kind=='READY' and (not isinstance(x,str) or len(x)!=64):return
            self.records[kind,i]=(time.monotonic(),x)
            self.send([v,run,kind,i,seq,x],port)
        self.high[kind,i]=seq;self.rx+=1
    def tick(self):
        now=time.monotonic()
        self.records={k:v for k,v in self.records.items() if now-v[0]<DEAD}
        up=sorted(i for i,t in self.live.items() if now-t<DEAD)
        self.originate('HELLO',None)
        local=json.loads((self.folder/f'input{self.i}.json').read_text())
        local['up']=up
        if not valid(self.i,local):raise ValueError('invalid local fixture')
        if local != self.last_local:
            self.generation = time.monotonic_ns()
            self.last_local = local
        self.originate('STATE', [self.generation, local])
        states = {i: x for (k, i), (_, x) in self.records.items() if k == 'STATE'}
        db = {i: x[1] for i, x in states.items()}
        versions = {i: x[0] for i, x in states.items()}
        proposal = solve(db)
        if proposal:
            self.originate('READY', ballot(proposal, versions))
        received = {i: x for (k, i), (_, x) in self.records.items() if k == 'READY'}
        status, votes = decision(proposal, versions, received)
        if self.endpoint:
            self.endpoint.binding=ballot(proposal,versions) if proposal else None
            self.endpoint.proposal=proposal if status in ('REPAIR_MATCH','PARTIAL_MATCH') else None
        save(self.folder/f'status{self.i}.json',dict(id=self.i,pid=os.getpid(),at=now,
            versions=versions,up=up,origins=sorted(db),votes=votes,state=status,proposal=proposal,tx=self.tx,rx=self.rx))
    def loop(self):
        deadline=0
        while True:
            if time.monotonic()>=deadline:
                self.tick();deadline=time.monotonic()+TICK
            if select.select([self.sock],[],[],max(0,deadline-time.monotonic()))[0]:self.receive()
if __name__=='__main__':Node(Path(sys.argv[1]),int(sys.argv[2])).loop()
