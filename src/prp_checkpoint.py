"""Versioned, integrity-checked PRP coordinator checkpoint model.

The checkpoint captures reservations and pending transitions but NEVER
treats stored forwarding evidence as valid after recovery. Restore
requires a strictly newer epoch and reconciles every pending transition.
This is an in-memory serialization model, not durable fsync or consensus.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any, Dict, Tuple

from src.prp_safe_transition import SafeCoordinator, Transition
from src.prp_transition import Flow, Grant, edges

CHECKPOINT_VERSION = 1


def _canonical(value: Dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("ascii")


def checkpoint(coordinator: SafeCoordinator) -> bytes:
    """Capture all admission-critical state in a portable JSON envelope."""
    coordinator.assert_capacity()
    payload = {
        "version": CHECKPOINT_VERSION,
        "epoch": coordinator.epoch,
        "flows": [
            {"name": f.name, "demand_kbps": f.demand_kbps,
             "active": list(f.active), "packet_octets": f.packet_octets}
            for _, f in sorted(coordinator.flows.items())
        ],
        "generations": dict(sorted(coordinator.generation.items())),
        "transitions": [
            {"flow": name, "generation": t.grant.generation,
             "phase": t.phase, "old_path": list(t.old_path),
             "target": list(t.target), "epoch": t.epoch}
            for name, t in sorted(coordinator.transitions.items())
        ],
    }
    digest = hashlib.sha256(_canonical(payload)).hexdigest()
    return _canonical({"payload": payload, "sha256": digest})


def restore(data: bytes, links, next_epoch: int) -> SafeCoordinator:
    """Restore conservatively; never release pre-crash reservations.

    The checksum detects accidental corruption, not malicious tampering.
    The caller must supply trustworthy link capacities and a fenced epoch.
    """
    try:
        envelope = json.loads(data)
        payload = envelope["payload"]
        if (not isinstance(payload, dict)
                or envelope["sha256"] != hashlib.sha256(
                    _canonical(payload)).hexdigest()
                or payload["version"] != CHECKPOINT_VERSION):
            raise ValueError("invalid checkpoint integrity or version")
        previous_epoch = payload["epoch"]
        if (not isinstance(previous_epoch, int) or
                not isinstance(next_epoch, int) or
                next_epoch <= previous_epoch):
            raise ValueError("recovery epoch must advance")
        coordinator = SafeCoordinator(links, epoch=previous_epoch)
        flows = payload["flows"]
        generations = payload["generations"]
        transitions = payload["transitions"]
        if (len({f["name"] for f in flows}) != len(flows)
                or len({t["flow"] for t in transitions}) != len(transitions)):
            raise ValueError("duplicate checkpoint record")
        for entry in flows:
            coordinator.register(Flow(
                entry["name"], entry["demand_kbps"],
                tuple(entry["active"]), entry["packet_octets"]))
        if set(generations) != set(coordinator.flows):
            raise ValueError("generation records do not match flows")
        for name, gen in generations.items():
            if not isinstance(gen, int) or gen < 0:
                raise ValueError("invalid generation")
            coordinator.generation[name] = gen
        for entry in transitions:
            name = entry["flow"]
            if name not in coordinator.flows:
                raise ValueError("transition without flow")
            flow = coordinator.flows[name]
            target = tuple(entry["target"])
            old = tuple(entry["old_path"])
            gen = entry["generation"]
            if (entry["epoch"] != previous_epoch
                    or old != flow.active
                    or entry["phase"] not in
                    ("prepared", "activated", "verified")
                    or not isinstance(gen, int) or gen < 1
                    or gen != coordinator.generation[name]
                    or target == old
                    or target[0] != old[0] or target[-1] != old[-1]):
                raise ValueError("inconsistent transition checkpoint")
            coordinator._validate_path(target, flow.packet_octets)
            coordinator.transitions[name] = Transition(
                Grant(name, target, gen), entry["phase"],
                old, target, previous_epoch)
            coordinator.evidence[name] = frozenset()
        coordinator.assert_capacity()
        coordinator.restart(next_epoch)
        for name in sorted(coordinator.transitions):
            coordinator.reconcile(name)
        coordinator.assert_capacity()
        return coordinator
    except (KeyError, TypeError, IndexError, AttributeError,
            json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("malformed checkpoint") from exc
