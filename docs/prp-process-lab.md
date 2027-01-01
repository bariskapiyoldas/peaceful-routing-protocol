# PRP independent-process UDP fast-recovery milestone

> Independent operating-system processes here run project code. They do not satisfy the requirement for independently developed PRP implementations. See the [publication review](prp-rfc-review.md).

`benchmarks/prp_process_lab.py` creates **three independent OS processes**:
a UDP sender, a primary UDP receiver and a prebound backup UDP receiver.
A parent controller injects a synthetic failure, then signals the sender
to switch to the backup after a configurable detection delay. All sockets
are bound to `127.0.0.1` with ephemeral ports; no privileges are needed.

Run:

```sh
python3 -m benchmarks.prp_process_lab --runs 20
python3 -m benchmarks.prp_process_lab --runs 20 --no-preinstall
python3 -m unittest tests.test_prp_process_lab -v
```

A short local exploratory run (three trials, 100 packets each, 2 ms
spacing, 60 ms failure injection, 5 ms assumed detection delay) observed
1–3 lost packets and 5.952–9.997 ms until the first backup UDP packet,
with a 6.011 ms median. A separate two-trial no-backup run observed
68–69 losses / 100 and no recovery. This is **not** a statistically
sufficient benchmark; results vary with OS scheduling.

**Scope and caveats:** The parent simulates a link failure by stopping
the primary receiver and changing a multiprocessing Event. The sender
changes the UDP destination port, not a kernel route. No IETF PRP wire
format, neighbor authentication, BFD, FIB programming, physical link
failure, or end-to-end distributed routing is present. This does not
demonstrate sub-50ms router convergence. Queue delivery and process
startup are excluded from the reported signal-to-first-backup interval.
For performance claims, repeat across independent runs, report p50/p95/
p99, compare to baseline implementations, and capture actual packets
on distinct network namespaces/interfaces.
