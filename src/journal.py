"""Experimental crash-recovery journal for installation intent, not hardware control."""
import json
import os
from pathlib import Path


class Journal:
    def __init__(self, path):
        self.path = Path(path)

    def read(self):
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text())

    def write(self, records):
        tmp = self.path.with_suffix(self.path.suffix + '.tmp')
        with tmp.open('w') as stream:
            json.dump(records, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, self.path)
        directory = os.open(self.path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    def intent(self, operation_id, epoch, flow, old, new):
        if not operation_id:
            raise ValueError('operation ID required')
        records = self.read()
        item = dict(epoch=list(epoch), flow=list(flow), old=old, new=new, status='PENDING')
        if operation_id in records:
            if {k: records[operation_id][k] for k in ('epoch','flow','old','new')} != {k:item[k] for k in ('epoch','flow','old','new')}:
                raise ValueError('operation ID reused with different payload')
            return records[operation_id]
        records[operation_id] = item
        self.write(records)
        return item

    def installed(self, operation_id, independently_verified=False):
        if not independently_verified:
            return False
        records = self.read()
        if operation_id not in records:
            return False
        records[operation_id]['status'] = 'INSTALLED_UNDRAINED'
        self.write(records)
        return True

    def pending_reconciliation(self):
        return {k:v for k,v in self.read().items() if v['status'] in ('PENDING','INSTALLED_UNDRAINED')}
