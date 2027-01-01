"""Strict validator for live pre-09 evidence (not a benchmark runner)."""
import json
import sys
from pathlib import Path

ARMS = {"ospf-bgp-fixed", "ospf-bgp-saturation", "ospf-bgp-prp-policy", "isis-bgp-fixed", "isis-bgp-saturation", "isis-bgp-prp-policy", "prp-default", "prp-load"}
SCENARIOS = {"withdrawal", "internal-failure", "internal-then-withdrawal", "withdrawal-then-internal", "simultaneous", "update-burst", "restart"}
FIELDS = {"schema_version", "run_id", "arm", "scenario", "seed", "status", "git_sha", "topology_sha256", "config_sha256", "environment", "events", "observations", "forbidden_exports"}
EVENTS = {"injection_ns", "detection_ns", "selection_ns", "fib_installed_ns"}
OBS = {"usable_exit_ns", "probes_sent", "probes_received", "loop_samples", "blackhole_samples", "cpu_peak_percent", "rss_peak_bytes", "control_bytes", "clock_uncertainty_ns"}

def validate(r):
    if not isinstance(r, dict): return ["record must be object"]
    missing = FIELDS - r.keys()
    if missing: return ["missing: " + ", ".join(sorted(missing))]
    e = []
    if r["schema_version"] != 1: e.append("schema_version must be 1")
    if r["arm"] not in ARMS: e.append("invalid arm")
    if r["scenario"] not in SCENARIOS: e.append("invalid scenario")
    if r["status"] not in {"completed", "censored", "not-run"}: e.append("invalid status")
    if type(r["seed"]) is not int: e.append("invalid seed")
    if any(not isinstance(r[k], str) or not r[k] for k in ("run_id", "git_sha", "topology_sha256", "config_sha256")): e.append("missing identifier")
    env = r["environment"]
    if not isinstance(env, dict) or any(not env.get(k) for k in ("kernel", "routing_software", "routing_version", "clock_source")): e.append("incomplete environment")
    if type(r["forbidden_exports"]) is not int or r["forbidden_exports"] < 0: e.append("invalid forbidden_exports")
    ev, ob = r["events"], r["observations"]
    if r["status"] == "not-run":
        if ev or ob: e.append("not-run must not have measurements")
        return e
    if not isinstance(ev, dict) or EVENTS - ev.keys(): return e + ["missing events"]
    if not isinstance(ob, dict) or OBS - ob.keys(): return e + ["missing observations"]
    for k in EVENTS:
        if ev[k] is not None and (type(ev[k]) is not int or ev[k] < 0): e.append("invalid event " + k)
    for k in OBS:
        if ob[k] is not None and (type(ob[k]) not in (int, float) or ob[k] < 0): e.append("invalid observation " + k)
    if e: return e
    if ev["injection_ns"] is None: e.append("missing injection")
    for before, after in (("injection_ns", "detection_ns"), ("detection_ns", "selection_ns"), ("selection_ns", "fib_installed_ns")):
        if ev[before] is not None and ev[after] is not None and ev[after] < ev[before]: e.append("time reversal: " + after)
    if ob["usable_exit_ns"] is not None and ev["injection_ns"] is not None and ob["usable_exit_ns"] < ev["injection_ns"]: e.append("exit before injection")
    if ob["probes_sent"] is not None and ob["probes_received"] is not None and ob["probes_received"] > ob["probes_sent"]: e.append("received exceeds sent")
    if r["status"] == "completed" and ob["usable_exit_ns"] is None: e.append("completed without usable exit")
    if r["status"] == "censored" and ob["usable_exit_ns"] is not None: e.append("censored with usable exit")
    return e

if __name__ == "__main__":
    failures = 0
    for name in sys.argv[1:]:
        try: errors = validate(json.loads(Path(name).read_text()))
        except (OSError, ValueError, TypeError) as exc: errors = [str(exc)]
        print(name, "PASS" if not errors else "FAIL: " + "; ".join(errors))
        failures += bool(errors)
    sys.exit(1 if failures or len(sys.argv) < 2 else 0)
