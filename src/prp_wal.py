"""Fail-closed PRP write-ahead journal *model*, with full-state records.

The journal is an abstract committed-state log, NOT a durable WAL:
a caller must guarantee that records are persisted before applying
corresponding external forwarding actions. A dangling intent is
ambiguous and recovery refuses to admit new work.
"""
import hashlib
import json

from src.prp_checkpoint import checkpoint, restore

VERSION = 1


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _hash(value):
    return hashlib.sha256(_encode(value)).hexdigest()


def _snapshot(coordinator):
    return json.loads(checkpoint(coordinator))


class Journal:
    def __init__(self, coordinator):
        self.base = _snapshot(coordinator)
        self.records = []
        self._head = _hash(self.base)

    def intent(self, coordinator, label):
        if not isinstance(label, str) or not label:
            raise ValueError("invalid operation label")
        if self.records and self.records[-1]["kind"] == "intent":
            raise ValueError("unresolved prior intent")
        before = _snapshot(coordinator)
        if _hash(before) != self._head:
            raise ValueError("state changed without a committed record")
        record = {"kind": "intent", "seq": len(self.records) + 1,
                  "prev": self._head, "label": label}
        self.records.append(record)

    def commit(self, coordinator):
        if not self.records or self.records[-1]["kind"] != "intent":
            raise ValueError("commit without intent")
        after = _snapshot(coordinator)
        if after["payload"]["epoch"] != self.base["payload"]["epoch"]:
            raise ValueError("epoch changed within journal")
        previous = self.records[-1]
        record = {"kind": "commit", "seq": len(self.records) + 1,
                  "prev": _hash(previous), "state": after}
        self.records.append(record)
        self._head = _hash(after)

    def export(self):
        return _encode({"version": VERSION, "base": self.base,
                        "records": self.records})


def recover(data, links, next_epoch):
    """Require complete, unmodified intent/commit pairs.

    Replay is by verified committed full-state snapshots. An unfinished
    intent cannot be safely interpreted as 'not applied', so fail closed.
    """
    try:
        document = json.loads(data)
        if document["version"] != VERSION:
            raise ValueError("unsupported journal version")
        base = document["base"]
        records = document["records"]
        if not isinstance(records, list) or len(records) % 2:
            raise ValueError("incomplete write-ahead intent")
        # Validate the base as a real coordinator state before replay.
        epoch = base["payload"]["epoch"]
        current = restore(_encode(base), links, epoch + 1)
        head = _hash(base)
        for i in range(0, len(records), 2):
            intent, commit_record = records[i:i + 2]
            if (intent["kind"] != "intent"
                    or intent["seq"] != i + 1
                    or intent["prev"] != head
                    or not isinstance(intent["label"], str)
                    or not intent["label"]
                    or commit_record["kind"] != "commit"
                    or commit_record["seq"] != i + 2
                    or commit_record["prev"] != _hash(intent)):
                raise ValueError("journal chain mismatch")
            state = commit_record["state"]
            if state["payload"]["epoch"] != epoch:
                raise ValueError("mixed coordinator epochs")
            # Checkpoint checksum, paths, link capacity and transitions.
            current = restore(_encode(state), links, epoch + 1)
            head = _hash(state)
        if next_epoch <= epoch:
            raise ValueError("recovery epoch must advance")
        return restore(_encode(base if not records else records[-1]["state"]),
                       links, next_epoch)
    except (KeyError, TypeError, IndexError, AttributeError,
            UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("malformed journal") from exc
