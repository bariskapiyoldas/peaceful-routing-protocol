"""H10 precursor: two independent coordinator processes, ingress epoch fencing.

No network partition or leader election is emulated. Tests the shared ingress
fencing invariant only, not complete distributed split-brain safety.
"""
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


class TestH10PartitionPrecursor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'ingress-1.json'
        store(self.path, c.ingress(1, stress(0)[2]))

    def coordinator(self, epoch, operation):
        script = '''
import json, sys
from pathlib import Path
import commit as c
from transport import read_state, store
p=Path(sys.argv[1]); epoch=(int(sys.argv[2]),int(sys.argv[3])); action=sys.argv[4]
s=read_state(p)
if action == 'prepare':
    new,reply=c.on_prepare(s,epoch)
else:
    new,reply=c.on_commit(s,epoch,0,(1,9),5,6)
if new!=s: store(p,new)
print(json.dumps({'applied':new.applied,'promised':new.promised,'draining':bool(new.draining),'changed':new!=s}))
'''
        env = dict(os.environ)
        env['PYTHONPATH'] = str(ROOT / 'src') + os.pathsep + env.get('PYTHONPATH','')
        result = subprocess.run([sys.executable, '-c', script, str(self.path),
                                 str(epoch[0]), str(epoch[1]), operation],
                                cwd=ROOT, env=env, text=True, capture_output=True,
                                timeout=10, check=True)
        import json
        return json.loads(result.stdout)

    def test_h10_sequential_partition_delivery_fences_old_coordinator(self):
        self.coordinator((1, 11), 'prepare')
        self.coordinator((2, 12), 'prepare')
        old = self.coordinator((1, 11), 'commit')
        self.assertFalse(old['changed'])
        self.assertEqual(read_state(self.path).promised, (2, 12))
        new = self.coordinator((2, 12), 'commit')
        self.assertTrue(new['changed'])
        self.assertTrue(read_state(self.path).draining)

    def test_h10_lower_epoch_prepare_cannot_reverse_promise(self):
        self.coordinator((2, 12), 'prepare')
        old = self.coordinator((1, 11), 'prepare')
        self.assertFalse(old['changed'])
        self.assertEqual(read_state(self.path).promised, (2, 12))


if __name__ == '__main__':
    unittest.main()
