"""Finite-backlog recovery admission model with delayed telemetry.

This is a discrete-time fluid queue, not a packet-level or PCEP implementation.
A stale zero bound is intentionally unsafe; the robust policy uses a conservative
bound until an observation with a valid generation and timestamp is available.
"""
import argparse
import csv
from pathlib import Path

CAPACITY = 100
BACKGROUND = 57
NEW = 20
OLD_RATE = 38
POLICIES = ("path_ack", "drain_confirmed", "stale_telemetry", "fresh_bound")


def run_case(queue_units, service_rate, lag, horizon=20):
    if not (0 <= queue_units <= 500 and 1 <= service_rate <= OLD_RATE and 0 <= lag <= horizon):
        raise ValueError("invalid experiment parameters")
    # A queue already admitted to the old resource drains at a bounded service rate.
    # The observed zero is only valid after the queue has actually emptied.
    true = []
    remaining = queue_units
    for t in range(horizon):
        contribution = min(service_rate, remaining)
        remaining -= contribution
        true.append(contribution)
    # Zero-observation becomes available after the last nonzero contribution plus lag.
    last_busy = max((t for t, v in enumerate(true) if v > 0), default=-1)
    zero_available = last_busy + 1 + lag
    rows = []
    for policy in POLICIES:
        admitted = False
        for t, old in enumerate(true):
            # 'stale_telemetry' treats an unqualified zero from a previous generation
            # as current: an explicit invalid-evidence counterexample.
            if policy in ("path_ack", "stale_telemetry"):
                claim = 0
            elif policy == "drain_confirmed":
                claim = 0 if t >= zero_available else OLD_RATE
            else:
                # Fresh evidence is a known queue bound and service cap.
                # It is available without telemetry lag ONLY in this oracle model.
                claim = min(service_rate, max(queue_units - service_rate * t, 0))
            if not admitted and BACKGROUND + NEW + claim <= CAPACITY:
                admitted = True
            total = BACKGROUND + old + (NEW if admitted else 0)
            rows.append(dict(queue_units=queue_units, service_rate=service_rate,
                             lag=lag, policy=policy, t=t, old_actual=old,
                             claim=claim, admitted=int(admitted),
                             over_capacity=int(total > CAPACITY),
                             total=total))
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=Path("results/research/queue-experiment.csv"))
    args = p.parse_args()
    rows = []
    for queue in (0, 20, 80, 160, 320, 480):
        for rate in (10, 20, 30, 38):
            for lag in (0, 1, 3, 5):
                rows.extend(run_case(queue, rate, lag))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for policy in POLICIES:
        group = [r for r in rows if r["policy"] == policy]
        print(policy, "over_capacity_intervals", sum(r["over_capacity"] for r in group),
              "admitted_cases", len({(r["queue_units"], r["service_rate"], r["lag"])
                                    for r in group if r["admitted"]}))


if __name__ == "__main__":
    main()
