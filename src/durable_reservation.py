"""Crash-recoverable single-writer reservation model (not distributed safety).

State changes are atomically replaced and fsynced before success is returned.
A missing/corrupt existing journal fails closed. Only one process may write the
journal at a time; no inter-process lock, fencing, or hardware evidence exists.
"""
import json
import os
from pathlib import Path
from threading import RLock
from math import isfinite


class DurableReservationLedger:
    def __init__(self, path, *, capacity, background=0):
        self.path = Path(path)
        self._lock = RLock()
        self._valid_number(capacity, positive=True)
        self._valid_number(background)
        if background > capacity:
            raise ValueError("background exceeds capacity")
        self.capacity = capacity
        self.background = background
        if self.path.exists():
            self._state = self._read()
            if (self._state["capacity"] != capacity or
                    self._state["background"] != background):
                raise ValueError("journal parameters changed")
        else:
            # Only a new journal path is a new experiment. Do not reconstruct
            # missing files from external assumptions after a crash.
            self._state = dict(capacity=capacity, background=background,
                               active={}, completed=[])
            self._write(self._state)

    @staticmethod
    def _valid_number(value, positive=False):
        if (type(value) not in (int, float) or not isfinite(value) or
                value < 0 or (positive and value == 0)):
            raise ValueError("invalid numeric value")

    def _read(self):
        state = json.loads(self.path.read_text(encoding="utf-8"))
        if (not isinstance(state, dict) or
                set(state) != {"capacity", "background", "active", "completed"} or
                type(state["active"]) is not dict or
                type(state["completed"]) is not list or
                len(state["completed"]) != len(set(state["completed"])) or
                not all(type(x) is str and x for x in state["completed"]) or
                set(state["active"]).intersection(state["completed"])):
            raise ValueError("invalid journal")
        self._valid_number(state["capacity"], positive=True)
        self._valid_number(state["background"])
        for key, amount in state["active"].items():
            if type(key) is not str or not key:
                raise ValueError("invalid operation ID")
            self._valid_number(amount, positive=True)
        if (state["background"] > state["capacity"] or
                sum(state["active"].values()) + state["background"] >
                state["capacity"]):
            raise ValueError("invalid reservation totals")
        return state

    def _write(self, state):
        tmp = self.path.with_name(self.path.name + ".tmp")
        with tmp.open("x", encoding="utf-8") as stream:
            try:
                json.dump(state, stream, sort_keys=True, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                stream.close()
                tmp.unlink(missing_ok=True)
                raise
        try:
            os.replace(tmp, self.path)
            fd = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except BaseException:
            raise  # caller must stop and reconcile from disk

    def reserve(self, operation_id, amount, *, residual_bound,
                evidence_complete=False):
        try:
            self._valid_number(amount, positive=True)
            self._valid_number(residual_bound)
        except ValueError:
            return False
        if (type(operation_id) is not str or not operation_id or
                evidence_complete is not True):
            return False
        with self._lock:
            state = self._read()
            if (operation_id in state["active"] or
                    operation_id in state["completed"] or
                    self.background + residual_bound +
                    sum(state["active"].values()) + amount > self.capacity):
                return False
            updated = dict(state, active={**state["active"], operation_id: amount})
            self._write(updated)
            self._state = updated
            return True

    def release(self, operation_id, *, completion_confirmed=False):
        if completion_confirmed is not True:
            return False
        with self._lock:
            state = self._read()
            if operation_id not in state["active"]:
                return False
            active = dict(state["active"])
            del active[operation_id]
            updated = dict(state, active=active,
                           completed=state["completed"] + [operation_id])
            self._write(updated)
            self._state = updated
            return True

    def snapshot(self):
        with self._lock:
            state = self._read()
            return dict(active=dict(state["active"]),
                        completed=tuple(state["completed"]))
