"""Loopback-only PRP 0.3 control plane. No kernel route changes."""
import json, os, sys, time, socket, select
from pathlib import Path
from protocol import R, F, key, snapshot, digest, encode, plan, peak, spines
from sim import Link, E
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
    if set(db)!=set(R):return None
    l,d,p={},{},{}
    for i,x in db.items():
        if sorted(x['up'])!=neighbors(i):return None
        for j,v in x['links'].items():l[i,int(j)]=Link(*v)
        for j,(rate,m) in x['flows'].items():d[i,int(j)]=rate;p[i,int(j)]=m
    if any(p[f] not in spines(f,l) for f in F):return None
    try:q=plan(l,d,p,True)
    except ValueError:return None
    return dict(view=snapshot(l,d,p),paths={key(f):q[f] for f in F},peak=peak(l,d,q))
class Node:
    def __init__(self,folder,i):
        self.folder=folder;self.i=i
        cfg=json.loads((folder/'network.json').read_text())
        self.run=cfg['run'];self.peers={cfg['ports'][str(j)]:j for j in neighbors(i)}
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        self.sock.bind((HOST,cfg['ports'][str(i)]))
        self.live={};self.records={};self.high={};self.tx=self.rx=0
    def send(self,msg,skip=None):
        raw=encode(msg)
        for port in self.peers:
            if port!=skip:self.sock.sendto(raw,(HOST,port));self.tx+=1
    def originate(self,kind,payload):
        msg=[3,self.run,kind,self.i,time.monotonic_ns(),payload]
        self.send(msg)
        if kind!='HELLO':self.records[kind,self.i]=(time.monotonic(),payload)
    def receive(self):
        raw,(host,port)=self.sock.recvfrom(4096)
        if host!=HOST or port not in self.peers:return
        try:
            packet=json.loads(raw)
            if type(packet)!=list:return
            v,run,kind,i,seq,x=packet
        except (ValueError,TypeError,RecursionError):return
        if v!=3 or run!=self.run or kind not in ('HELLO','STATE','READY'):return
        if type(i)!=int or i not in R or i==self.i or type(seq)!=int:return
        if not 0<=time.monotonic_ns()-seq<DEAD*1e9:return
        if seq<=self.high.get((kind,i),0):return
        if kind=='HELLO':
            if self.peers[port]!=i:return
            self.live[i]=time.monotonic()
        else:
            if kind=='STATE' and not valid(i,x):return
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
        self.originate('STATE',local)
        db={i:x for (k,i),(t,x) in self.records.items() if k=='STATE'}
        proposal=solve(db)
        votes=[]
        if proposal:
            h=digest(proposal)
            self.originate('READY',h)
            votes=sorted(i for (k,i),(t,x) in self.records.items() if k=='READY' and x==h)
        status='MATCH' if len(votes)==10 else 'WAIT' if proposal else 'HOLD'
        save(self.folder/f'status{self.i}.json',dict(id=self.i,pid=os.getpid(),at=now,
            up=up,origins=sorted(db),votes=votes,state=status,proposal=proposal,tx=self.tx,rx=self.rx))
    def loop(self):
        deadline=0
        while True:
            if time.monotonic()>=deadline:
                self.tick();deadline=time.monotonic()+TICK
            if select.select([self.sock],[],[],max(0,deadline-time.monotonic()))[0]:self.receive()
if __name__=='__main__':Node(Path(sys.argv[1]),int(sys.argv[2])).loop()
