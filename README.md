# Peaceful Routing Protocol (PRP)

### An experimental routing protocol

**Designed by Barış Kapıyoldaş**  
Network Protocol Design & Development

[**IETF Internet-Draft**](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) · [**Reference Implementation**](prpd/)

---

## Overview

**PRP** is an experimental routing protocol: signed link-state flooding and shortest-path trees inside a domain, path-vector routing with customer/peer/provider policy between domains, and delay, loss, bandwidth and load in the metric. It is a laboratory implementation, not for production, and it does not interoperate with OSPF, IS-IS or BGP.

## Documents

| Internet-Draft source | Scope | Status |
|---|---|---|
| [draft-kapiyoldas-prp-07](draft/draft-kapiyoldas-prp-07.xml) | The routing protocol, next revision | Not submitted |
| [draft-kapiyoldas-prp-06](draft/draft-kapiyoldas-prp-06.xml) | The routing protocol | Published individual Internet-Draft |
| [draft-kapiyoldas-prp-capacity-00](draft/draft-kapiyoldas-prp-capacity-00.xml) | Optional capacity-safe path transition | Not submitted |

The latest revision on the [IETF Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) on 31 December 2026 was -06, an individual draft with no IETF endorsement.

## Run

```sh
pip install -r prpd/requirements.txt
python3 -m unittest discover -s tests -t .
python3 -m prpd.keygen                        # one signing key per router
python3 -m prpd.daemon router.json            # Linux, CAP_NET_ADMIN
python3 benchmarks/prpd_netns.py 8            # root, iproute2, nftables, FRR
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

The default limit is 1000. Use a positive integer. An over-limit snapshot withdraws all routes learned from that neighbor. A newer snapshot within the limit can restore them. The 65000-octet message body limit still applies. The primary key and each additional key in `accept_keys` must contain at least 32 octets.

The optional `route_origins` list checks the final domain and maximum prefix length for covered routes. Unlisted address space remains eligible. Intermediate domains are not authenticated by this check.

Two options are off by default: `"packet_version": 3` segments messages larger than 1100 octets (set it at both ends of a link), and `"load_metric": true` adds link load to the cost. The load option can make routes oscillate; damping slows this but does not remove it.

## Measurements

Longest packet loss at 200 probes/s, four routers in network namespaces on one VM, median of 8 runs except where noted.

| Failure | PRP signed (hello 50, dead 150 ms) | FRR OSPF default | FRR OSPF + BFD 50 ms x 3 |
|---|---|---|---|
| Link loses carrier | 4 ms | 10 ms | 20 ms |
| Silent packet drop | 115 ms | 32 s (1 run) | 142 ms |

The OSPF figures come from an earlier session on the same setup ([raw](results/prpd-netns.txt), [signed PRP](results/prpd-netns-signed.txt)). On this small topology PRP and tuned OSPF are in the same range.

Parts of the code and documents were written with the help of an AI system (Claude, by Anthropic).

Larger runs with the -07 code, on the same two-core machine:

| Experiment | Result | Raw |
|---|---|---|
| 50 real routers, namespaces | routes correct 2.5 s after start; 0.4 to 3.3 s after a link failure | [netns](results/prpd-netns-scale.txt) |
| 100 simulated routers, 2% loss | no lasting loops or unreachable pairs after silent failures | [sim](results/prpd-sim-scale.txt) |
| 6000 prefixes, 3 routers, 5% loss | all installed two hops away within a second | [segments](results/prpd-netns-segments.txt) |

## Project Resources

- [Protocol specification (RFCXML)](draft/draft-kapiyoldas-prp-07.xml)
- [Routing protocol implementation](prpd/)
- [Capacity-transition models and earlier experiments](src/)
- [Technical documentation](docs/)
- [Validation and tests](tests/)
- [Protocol readiness and open issues](draft/protocol-readiness-matrix.md)

---

**Peaceful Routing Protocol (PRP)**  
*Designed by Barış Kapıyoldaş*
