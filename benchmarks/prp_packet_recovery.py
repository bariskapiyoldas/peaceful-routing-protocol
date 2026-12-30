"""Compare PRP preinstalled fast protection with unprotected logical forwarding.

Run: python3 -m benchmarks.prp_packet_recovery
Results are simulated packet samples, not hardware or PCAP measurements.
"""
import json
from src.prp_event_engine import EventDrivenPRP
from src.prp_multimetric import Link
from src.prp_transition import Flow
from src.prp_packet_trace import trace_packets


def run():
    links = {(a, b): Link(a, b, 1000, 0, 10, 0, 1500)
             for a, b in (("a", "b"), ("b", "d"), ("a", "c"), ("c", "d"))}
    results = {}
    for preinstalled in (False, True):
        lab = EventDrivenPRP(links)
        lab.register_and_arm(Flow("flow", 100, ("a", "b", "d"), 1400),
                             forwarding_preinstalled=preinstalled)
        report = trace_packets(lab, "flow", ("b", "d"))
        results["preinstalled" if preinstalled else "not_preinstalled"] = {
            "packets": report.packets,
            "lost": report.lost,
            "delivered": report.delivered,
            "first_recovered_at_us": report.first_recovered_at_us,
            "sampled_outage_upper_bound_us": report.interruption_upper_bound_us,
        }
    return {
        "method": "deterministic logical-time packet sampling",
        "packet_interval_us": 100,
        "assumed_detection_us": 1000,
        "assumed_switch_us": 100,
        "assumed_control_convergence_us": 10000,
        "results": results,
        "not_measured": ["real packet loss", "BFD", "FIB programming",
                         "physical failover", "wall-clock latency"],
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
