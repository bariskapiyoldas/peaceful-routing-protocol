# PRP localhost UDP recovery experiment

> This early recovery experiment uses its own datagrams. See the [current router lab](prpd-lab.md) for PRP packet exchange.

This is the first **real UDP packet I/O** experiment in the PRP repository.
It uses two localhost UDP receiver sockets and a sequenced sender. The sender
stops sending to the simulated failed primary and selects a prearmed backup
after a configured detection delay. It records actual receiver timestamps
with `time.perf_counter_ns()` and missing sequence numbers.

Run:

```sh
python3 -m benchmarks.prp_udp_lab
python3 -m benchmarks.prp_udp_lab --no-preinstall
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Default configuration: 150 packets, 2 ms packet spacing, failure at packet
40, assumed detection delay 5 ms. UDP ports are dynamically allocated on
127.0.0.1. No elevated privileges or external targets are required.

One initial container execution (not a CI result) observed:

| Mode | Received / sent | Lost | First backup packet after failure |
| --- | ---: | ---: | ---: |
| Preinstalled | 147 / 150 | 3 | 6.485 ms |
| No preinstallation | 40 / 150 | 110 | none |

These numbers depend on the host scheduler and are **not repeatability or
performance guarantees**. The sender itself chooses the backup; the experiment
does **not** implement a real routing control plane, kernel FIB update,
BFD, external forwarding or independent router processes. The injected
failure and detection delay are synthetic. Packet gaps include scheduling
and sample interval. Further work must isolate separate processes, introduce
an authenticated control plane, capture real traffic and evaluate distributions
over many independent runs before claiming PRP convergence performance.
