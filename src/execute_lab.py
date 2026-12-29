"""One local recovery with a controlled drain oracle. No FIB installation."""
import json
import socket
import time
import commit as c
from transport import seal, unseal, read_state, freeze
from protocol import encode
from sim import I


def execute(sock, cfg, keys, folder, binding, plan, case, forwarding=None):
    links,demand,current = case
    epoch = (1,11)
    peak = 0
    retries = 0

    def inspect():
        nonlocal peak
        states = [read_state(folder/f'ingress-{i}.json') for i in I]
        used = c.occupancy(links,demand,states,plan['failed'])
        if any(x>links[e].cap for e,x in used.items()):
            raise RuntimeError('capacity violation')
        peak=max(peak,max(used.values()))
        return states

    def send(i,msg):
        data=encode([cfg['run'],i,binding,msg])
        sock.sendto(seal(keys[i],b'PRP/exec/request/',data),('127.0.0.1',cfg['ports'][i]))

    def get(i,kind,idx=None):
        deadline=time.monotonic()+.12
        while time.monotonic()<deadline:
            sock.settimeout(max(.001,deadline-time.monotonic()))
            try:
                raw,addr=sock.recvfrom(4097)
            except socket.timeout:
                return None
            if addr!=('127.0.0.1',cfg['ports'][i]):
                continue
            data=unseal(keys[i],b'PRP/exec/reply/',raw)
            if not data:
                continue
            run,origin,token,reply=freeze(json.loads(data))
            if (run,origin,token)!=(cfg['run'],i,binding) or reply[:2]!=(kind,epoch):
                continue
            if reply[2]==(idx if kind=='DONE' else i):
                return reply
        return None

    promises=[]
    for i in I:
        for _ in range(12):
            send(i,('PREPARE',epoch))
            answer=get(i,'PROMISE')
            if answer:
                promises.append(answer)
                break
    if c.view(promises,plan['failed']) != current:
        raise RuntimeError('missing or inconsistent promises')
    inspect()
    for idx,step in enumerate(plan['steps']):
        f=tuple(map(int,step['flow'].split('-')))
        i=f[0]
        args=(epoch,idx,f,current[f],step['via'])
        for _ in range(12):
            send(i,('COMMIT',*args))
            if get(i,'DONE',idx):
                raise RuntimeError('premature completion')
            if inspect()[i-1].draining==((f,current[f]),):
                break
        else:
            raise TimeoutError('not applied')
        if forwarding:
            forwarding.switch(f,current[f],step['via'])
        else:
            send(i,('COMMIT',*args))
            retries+=1
            if get(i,'DONE',idx) or not inspect()[i-1].draining:
                raise RuntimeError('timeout released capacity')
        for _ in range(12):
            send(i,('RX_DRAIN' if forwarding else 'LAB_DRAIN',*args))
            send(i,('COMMIT',*args))  # recover a lost DONE
            if get(i,'DONE',idx):
                break
        else:
            raise TimeoutError('blocked awaiting DONE')
        if inspect()[i-1].draining:
            raise RuntimeError('still draining')
    actual={f:m for s in inspect() for f,m in s.paths if m!=plan['failed']}
    if {f'{a}-{b}':m for (a,b),m in actual.items()}!=plan['paths']:
        raise RuntimeError('wrong final state')
    print('execution',plan['failed'],'promises',len(promises),'done',len(plan['steps']),
          'withheld',retries,'peak',peak,'pending',plan['pending'],flush=True)
