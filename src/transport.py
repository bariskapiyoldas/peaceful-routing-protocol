"""Experimental UDP authentication and execution endpoint for isolated PRP runs."""
import hmac
import fcntl
from contextlib import contextmanager
import json
import os
from pathlib import Path
import commit as c
from protocol import encode


def seal(secret, domain, body):
    if len(secret) != 32:
        raise ValueError("expected a 32-byte key")
    return hmac.digest(secret, domain + body, 'sha256') + body


def unseal(secret, domain, raw):
    if len(raw) <= 32 or len(raw)>4096:
        return None
    body = raw[32:]
    tag = hmac.digest(secret, domain + body, 'sha256')
    return body if len(secret)==32 and hmac.compare_digest(tag,raw[:32]) else None


def freeze(x):
    return tuple(map(freeze,x)) if isinstance(x,list) else x


def read_state(path):
    return c.Ingress(*freeze(json.loads(path.read_bytes())["state"]))


def store(path, state, token=None):
    tmp = path.with_suffix('.tmp')
    with tmp.open('wb') as fp:
        fp.write(encode(dict(state=state, token=token)))
        fp.flush()
        os.fsync(fp.fileno())
    tmp.replace(path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def ingress_lock(path):
    """Cross-process advisory lock; all writers must participate."""
    path = Path(path)
    lock_path = path.with_name(path.name + '.lock')
    with lock_path.open('a+b') as fp:
        fcntl.flock(fp.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fp.fileno(), fcntl.LOCK_UN)


def prepare_locked(path, epoch):
    """Atomically reload, validate and persist a PREPARE generation."""
    with ingress_lock(path):
        current = read_state(path)
        updated, reply = c.on_prepare(current, epoch)
        if updated != current:
            store(path, updated)
        return updated, reply


def commit_locked(path, epoch, index, flow, old, new):
    """Atomically reload, validate and persist a COMMIT."""
    with ingress_lock(path):
        current = read_state(path)
        updated, reply = c.on_commit(current, epoch, index, flow, old, new)
        if updated != current:
            store(path, updated)
        return updated, reply


class Endpoint:
    """One recovery transaction per lab. Coordinator 11 is the test harness."""
    def __init__(self,folder,i,run,secret,drain_kind="LAB_DRAIN"):
        self.drain_kind = drain_kind
        self.path = Path(folder)/f'ingress-{i}.json'
        self.s = read_state(self.path)
        self.token = json.loads(self.path.read_bytes())['token']
        if self.s.id!=i:
            raise ValueError("wrong state owner")
        self.run, self.secret = run, secret
        self.binding = None
        self.proposal = None

    def accept(self,raw):
        data = unseal(self.secret, b'PRP/exec/request/', raw)
        if data is None or self.proposal is None:
            return None
        try:
            run, dest, binding, msg = freeze(json.loads(data))
            if run != self.run or dest != self.s.id or binding != self.binding:
                return None
            kind, epoch, *args = msg
            if (len(epoch) != 2 or type(epoch[0]) != int or epoch[0] <= 0
                    or epoch[1] != 11):
                return None
            # Reload inside the same inter-process critical section as the
            # epoch check and durable write. Cached self.s is not authoritative.
            with ingress_lock(self.path):
                payload = json.loads(self.path.read_bytes())
                s = c.Ingress(*freeze(payload['state']))
                token = payload['token']
                if s.id != dest:
                    return None
                self.s, self.token = s, token
                if epoch == s.promised and binding != token:
                    return None
                if kind == 'PREPARE' and not args:
                    if epoch != s.promised and s.draining:
                        return None
                    new, reply = c.on_prepare(s, epoch)
                else:
                    if len(args) != 4:
                        return None
                    idx, flow, old, via = args
                    if (epoch != s.promised or type(idx) != int or idx < 0
                            or flow[0] != s.id):
                        return None
                    step = self.proposal['steps'][idx]
                    if step['flow'] != f'{flow[0]}-{flow[1]}' or via != step['via']:
                        return None
                    if old != (step['old'] if 'old' in step else self.proposal['failed']):
                        return None
                    if kind == 'COMMIT':
                        new, reply = c.on_commit(s, epoch, idx, flow, old, via)
                    elif (kind == self.drain_kind and idx == s.applied
                          and s.draining == ((flow, old),)):
                        new, reply = c.on_drained(s)
                    else:
                        return None
                if new != s:
                    store(self.path, new, binding)
                    self.token = binding
                    self.s = new
        except (ValueError, TypeError, IndexError, KeyError, RecursionError):
            return None
        if reply:
            return seal(self.secret, b'PRP/exec/reply/',
                        encode([run, dest, binding, reply]))
        return None
