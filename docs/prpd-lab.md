# PRP reference implementation and laboratory guide

[Protocol overview](../README.md) · [Implementation](../prpd/) · [Test suite](../tests/)

Run commands from the repository root. Use an isolated Linux laboratory for the daemon and namespace experiments. The daemon modifies kernel routes and policy rules. The examples below use placeholders for keys. Create a distinct signing key for each router and a shared secret for each link.

## Run

```sh
pip install -r prpd/requirements.txt
python3 -m unittest discover -s tests -t .
python3 -m prpd.keygen                        # one signing key per router
python3 -m prpd.daemon router.json            # Linux, CAP_NET_ADMIN
python3 -m benchmarks.prpd_netns 8            # root, iproute2, nftables, FRR
```

`router.json`:

```json
{"id": "21.3.19.89", "domain": 65000, "signing_key": "<hex>", "directory": "directory.json",
 "state_file": "/var/lib/prpd/boot", "prefixes": ["10.0.1.0/24"],
 "interfaces": [{"name": "eth0", "key": "<64 hex digits>", "bandwidth_mbps": 1000}]}
```

`directory.json`, identical on all routers (`route_origins` is optional and limits which domain may originate a prefix):

```json
{"routers": {"21.3.19.89": {"keys": ["<public hex>"], "prefixes": ["10.0.1.0/24"], "border": false}},
 "route_origins": [{"prefix": "10.2.0.0/16", "max_length": 24, "domain": 65002}]}
```

### Border links

Set `external` to `customer`, `peer` or `provider` on each border interface. For example, the following interface accepts at most 500 prefixes per snapshot.

```json
{"name": "eth1", "key": "<64 hex digits>", "external": "peer", "max_prefixes": 500}
```

The default limit is 1000. Use a positive integer. An over-limit snapshot withdraws all routes learned from that neighbor. A newer snapshot within the limit can restore them. Packet version 2 permits up to 65,000 octets per body. Version 3 permits up to 524,288 octets per reassembled message. The primary key and each additional key in `accept_keys` must contain at least 32 octets.

The optional `route_origins` list checks the final domain and maximum prefix length for covered routes. Unlisted address space remains eligible. Intermediate domains are not authenticated by this check.

Two options are off by default: `"packet_version": 3` segments messages larger than 1100 octets (set it at both ends of a link), and `"load_metric": true` adds link load to the cost. The load option can make routes oscillate; damping slows this but does not remove it.

### Initial database synchronization

Set `"sync_window": 8` in an internal interface entry in `router.json`. The value is a positive integer and defaults to eight. The sender counts distinct outstanding origins during initial synchronization. A smaller value reduces the initial burst but requires more acknowledgment rounds. The window does not delay live updates or pace the segments of a single message.

Run `python3 -m benchmarks.prpd_sync` to reproduce the following virtual-time experiment. One sender starts with 98 preloaded signed entries and sends its own LSP as the 99th origin. The receiver contributes its own entry. The link has 1 ms delay in each direction, no loss and a 1 ms simulation step. The timer starts before neighbor discovery and stops when the receiver holds all 100 origins and the sender has no outstanding LSPs.

| Window | LSPs sent in first transmission step | Total LSPs sent | Virtual completion time |
| --- | --- | --- | --- |
| 100 | 99 | 99 | 5 ms |
| 8 | 8 | 99 | 29 ms |
| 1 | 1 | 99 | 201 ms |

Packet versions 2 and 3 produced identical results for these small messages. This measures replication on one simulated link. It does not measure physical link throughput or convergence of a 100-router network.

## Architectural controls

Run these read-only simulations before any namespace experiments. The [capacity and steering study](prp-architecture.md) tests the optional load term. The [class and repair study](prp-class-repair.md) checks every equal-cost branch after a failure. The two studies use different workloads and observation intervals.

```sh
python3 -m benchmarks.prp_architecture > /tmp/prp-architecture.csv
diff -u results/prp-architecture.csv /tmp/prp-architecture.csv
python3 -m benchmarks.prpd_class_repair > /tmp/prpd-class-repair.csv
diff -u results/prpd-class-repair.csv /tmp/prpd-class-repair.csv
```

## Laboratory results

These measurements describe the tested configurations. The namespace runs used a single two-core host. The four-router results were obtained with the revision 07 implementation and have not been repeated. For later recovery measurements see [PRP and FRR on Linux](prp-exit-lab.md).

| Experiment | Observation | Results |
| --- | --- | --- |
| Four routers, eight trials per failure, 200 probes/s | Median longest loss interval of 5 ms after carrier loss and 116 ms after silent packet loss | [Failure recovery](../results/prpd-netns-07.txt) |
| 50 Linux network namespaces | Three runs: routes correct 3.4–3.8 s after startup and 0.6–4.5 s after five individual link failures, with the host near its CPU capacity | [Namespace scale](../results/prpd-netns-scale.txt) |
| 100 simulated routers, 2% packet loss | All ordered pairs reachable at the final check | [Simulated scale](../results/prpd-sim-scale.txt) |
| Three routers, 6,000 prefixes, 5% control packet loss | All prefixes installed two hops away after 0.5 s | [Segmentation](../results/prpd-netns-segments.txt) |

Earlier measurements used different runs. See the [initial comparison](../results/prpd-netns.txt) and [signed routing measurements](../results/prpd-netns-signed.txt). These results do not establish a performance advantage over other protocols.

### Reproduce the simulations

```sh
python3 -m benchmarks.prpd_stability
python3 -m benchmarks.prpd_sim_scale 20 50 100
```

In a 600-second two-path experiment with an 800 Mbit/s demand and 1,300 µs delay on each link of the second path, the preferred route changed 10 times with load damping and zero times with load disabled. Damping can reduce oscillation without eliminating it.

## Acknowledgments

[Author and contributor acknowledgments in PRP-09](https://datatracker.ietf.org/doc/html/draft-kapiyoldas-prp-09#name-acknowledgments)

## Pacing and local convergence delay

- `"segment_rate"` on an interface: version 3 segments per second (default 2000, 0 disables pacing).
- `"local_delay_ms"` at the top level: RFC 8333 local delay after a link failure (default 0, at most 10000).
  It reduces, but does not eliminate, transient loops: see
  [the experiment](../results/prpd-microloops.txt), `python3 -m benchmarks.prpd_microloops`.
