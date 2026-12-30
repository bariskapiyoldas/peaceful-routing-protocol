"""Deterministic packet-delivery trace over PRP event-driven forwarding.

This is a *logical packet simulation*, not UDP/PCAP or physical forwarding.
No random loss is introduced: packets fail only if the selected path includes
an unavailable directed edge.
"""
from dataclasses import dataclass
from typing import Optional, Tuple

from src.prp_event_engine import EventDrivenPRP

Edge = Tuple[str, str]


@dataclass(frozen=True)
class PacketReport:
    flow: str
    interval_us: int
    packets: int
    delivered: int
    lost: int
    first_recovered_at_us: Optional[int]
    longest_loss_burst: int
    interruption_upper_bound_us: int


def trace_packets(lab: EventDrivenPRP, flow: str, failed_edge: Edge, *,
                  duration_us: int = 20000,
                  packet_interval_us: int = 100) -> PacketReport:
    """Inject a failure at t=0 and sample forwarding every packet interval.

    Packet at t=0 is sent after the failure. This deliberately measures
    a deterministic sampled outage, not actual link-layer or FIB behavior.
    """
    if duration_us <= 0 or packet_interval_us <= 0 or lab.now_us != 0:
        raise ValueError("invalid trace parameters or already advanced lab")
    lab.fail(flow, failed_edge)
    delivered = lost = burst = longest = 0
    first_recovered = None
    for at_us in range(0, duration_us, packet_interval_us):
        result = lab.run_until(at_us)[flow]
        path = result.active
        ok = failed_edge not in set(zip(path, path[1:]))
        if ok:
            delivered += 1
            if lost and first_recovered is None:
                first_recovered = at_us
            burst = 0
        else:
            lost += 1
            burst += 1
            longest = max(longest, burst)
    lab.run_until(duration_us)
    return PacketReport(flow, packet_interval_us, delivered + lost,
                        delivered, lost, first_recovered, longest,
                        longest * packet_interval_us)
