"""Exploratory H10 concurrent-write race probe.

Two coordinator processes read the same ingress state before either writes.
This is a controlled stale-snapshot experiment, NOT a network partition or
complete split-brain acceptance test. It verifies a locked read-modify-write transaction rejects stale epochs.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import commit as c
from protocol import stress
from transport import read_state, store

ROOT = Path(__file__).resolve().parents[1]
CHILD = r"""
import json, os, sys, time
from pathlib import Path
import commit as c
from transport import read_state, store, prepare_locked
p=Path(sys.argv[1]); ready=Path(sys.argv[2]); go=Path(sys.argv[3])
epoch=(int(sys.argv[4]),int(sys.argv[5]))
snapshot=read_state(p)
ready.write_text('ready')
deadline=time.monotonic()+10
while not go.exists():
    if time.monotonic()>deadline: sys.exit(70)
    time.sleep(.001)
new,reply=prepare_locked(p,epoch)
print(json.dumps(dict(epoch=epoch,read=snapshot.promised,wrote=new.promised,changed=new!=snapshot)))
"""


class TestH10ConcurrentWriteProbe(unittest.TestCase):
    def test_stale_snapshot_cannot_regress_epoch_with_locked_transaction(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            state=root/'ingress-1.json'
            store(state,c.ingress(1,stress(0)[2]))
            env=dict(os.environ)
            env['PYTHONPATH']=str(ROOT/'src')+os.pathsep+env.get('PYTHONPATH','')
            children=[]
            try:
                for epoch in ((1,11),(2,12)):
                    ready=root/f'ready-{epoch[0]}'
                    go=root/f'go-{epoch[0]}'
                    proc=subprocess.Popen(
                        [sys.executable,'-c',CHILD,str(state),str(ready),str(go),
                         str(epoch[0]),str(epoch[1])],
                        cwd=ROOT,env=env,stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,text=True)
                    children.append((proc,ready,go,epoch))
                import time
                deadline=time.monotonic()+10
                while not all(ready.exists() for _,ready,_,_ in children):
                    self.assertTrue(all(proc.poll() is None for proc,_,_,_ in children),
                                    'child exited before barrier')
                    if time.monotonic()>deadline:
                        self.fail('children did not reach read barrier')
                    time.sleep(.002)
                # Higher generation is written first, then a stale lower
                # generation write: deterministic adverse delivery ordering.
                higher=children[1]
                higher[2].touch()
                out,err=higher[0].communicate(timeout=10)
                self.assertEqual(higher[0].returncode,0,err)
                self.assertEqual(read_state(state).promised,(2,12))
                lower=children[0]
                lower[2].touch()
                out,err=lower[0].communicate(timeout=10)
                self.assertEqual(lower[0].returncode,0,err)
                observed=read_state(state).promised
                # A stale lower-epoch request must re-read under the lock
                # and must not overwrite the higher durable promise.
                self.assertEqual(observed,(2,12),
                    'Lower epoch must not overwrite the higher durable promise')
            finally:
                for proc,_,_,_ in children:
                    if proc.poll() is None:
                        proc.kill()
                    proc.communicate()
