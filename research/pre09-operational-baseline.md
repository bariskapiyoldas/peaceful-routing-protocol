# Pre-09 operational baseline: reproducible lab contract

Status: **design only — no FRRouting or physical-network results claimed**. This work is deliberately separate from the unsubmitted revision-09 XML/TXT.

## Experimental arms

| Arm | Routing stack | Traffic selection | Purpose |
|---|---|---|---|
| A | FRRouting OSPFv2 + BGP | fixed-cost preferred exit | Conventional baseline |
| B | FRRouting OSPFv2 + BGP | ingress saturation policy | Simple steering baseline |
| C | FRRouting OSPFv2 + BGP | external selector implementing PRP's decision/hold rules | Isolate policy from protocol |
| D | FRRouting IS-IS + BGP | same three selection modes | Test IGP dependence |
| E | PRP daemon | default then opt-in load term | Experimental candidate |

All arms require identical IPv4 topology, traffic demand, allowed export relationships, observation timestamps and physical or emulated failure schedule. Do not equate a simulator with a live routing daemon.

## Required fixture and schedule

Topology: at least four internal nodes with two distinct border exits; two external peers; one permitted prefix with a primary and alternate exit; one explicitly forbidden export prefix. Record all interface addresses, link capacity, propagation delay, loss, administrative costs and relationships in a versioned manifest. Use isolated Linux network namespaces or containers; never connect the test control plane to production interfaces.

Run paired scenarios: (1) external withdrawal alone, (2) internal failure alone, (3) internal failure followed by external withdrawal at +75 ms, (4) reverse order, (5) simultaneous events, (6) unrelated update bursts during repair, (7) rollback/restart. Fix deterministic seeds and repeat each scenario at least 12 times per arm. Randomize run order and preserve every trial, including failures. A 75 ms offset requires independently validated event injection and timestamp precision; otherwise report the achieved offset and uncertainty.

## Raw evidence schema

For every trial store a machine-readable manifest and event log with: git SHA, FRR version/build, Linux kernel, topology hash, configuration hashes, seed, arm, scenario, run ID, monotonic event timestamps, timestamp uncertainty, injection and detection times, route-selection time, per-router FIB installation times, first continuously usable permitted exit, per-class loop and blackhole probe intervals, lost/received probes, forbidden export count, control bytes, CPU and RSS, rejected routes, telemetry age and clock synchronization method.

Keep three separate categories: (a) simulated forwarding snapshots, (b) actual packet probes, (c) daemon/kernel telemetry. Do not infer packet loss from snapshot loop counts.

## Analysis and rejection rules

- Compare time to **continuously usable permitted exit**, measured from the physical cut or withdrawal transmission. Separate detection from selection and installation.
- Report medians, distributions, confidence intervals and censored/non-convergent runs; publish raw data, not only successful examples.
- Any forbidden export or unauthorized topology disclosure fails the policy gate, regardless of speed.
- Equal results within timing resolution do not support PRP superiority.
- If arm C reproduces E under matched inputs, credit the selection policy, not the new wire protocol.
- If a live stack is unavailable, mark the corresponding arm NOT RUN. Never silently substitute simulated results.

## Implementation checkpoints

1. Build a topology/config generator with strict namespace isolation and an allow-list of prefixes.
2. Record FRR OSPF+BGP adjacency, routing tables and BGP policy; then add IS-IS+BGP.
3. Implement synchronized fault injector and packet probes, with pcap and FIB monitoring.
4. Run and archive all arms under identical manifests.
5. Add independent PRP peer and interoperability trials separately.
6. Update the RFC review evidence matrix only after inspecting raw outputs.

## Publication gate

Keep draft-kapiyoldas-prp-09.xml and .txt unchanged until the comparative evidence is reviewed. Datatracker submission and Stewart completion email remain on hold.
