# Peaceful Routing Protocol (PRP)

**An experimental, multi-metric IPv4 routing protocol**  
**Barış Kapıyoldaş** · Protocol Designer and Project Owner

[Internet-Draft](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) · [Reference implementation](prpd/) · [Laboratory guide](docs/prpd-lab.md) · [Test suite](tests/) · [RFC review notes](docs/prp-rfc-review.md)

## Protocol overview

The Peaceful Routing Protocol (PRP) combines link-state routing within a domain with policy-based path-vector routing between domains. Routers in the same domain build a common topology database from signed advertisements. Each router uses that database to compute separate forwarding paths for three traffic classes.

A low-delay link and a higher-capacity link can therefore serve different traffic between the same endpoints. Border routers control which prefixes cross domain boundaries and which external paths are eligible for selection.

## Routing within a domain

PRP operates over UDP on point-to-point IPv4 links. Each interface has one neighbor. HELLO messages establish bidirectional reachability, confirm the current session and check that both routers use the same metric profile.

When an internal neighbor joins, the sender transfers its database in an acknowledgment window of eight origins by default. New topology updates proceed independently of this initial exchange.

Routers flood link-state packets (LSPs) containing their links, measured attributes and reachable prefixes. A link enters the routing graph only when both endpoints advertise it. Each direction retains its own cost.

| Traffic class | Path selection | Linux reference mapping |
| --- | --- | --- |
| Balanced | Weighs delay, bandwidth and packet loss | Main routing table |
| Latency | Gives delay and loss greater weight relative to bandwidth | Table 101 |
| Bulk | Favors configured bandwidth and low loss, with no delay term | Table 102 |

Each router runs Dijkstra’s algorithm for each class and retains equal-cost next hops. When a link fails, the router can switch to a precomputed loop-free alternate before the next shortest-path calculation. Transient loops remain possible while routers converge.

**Load-sensitive routing is disabled by default.** Moving traffic changes measured utilization and can repeatedly reverse the preferred path. When enabled, PRP delays reductions in the advertised load level to slow these changes.

## Routing between domains

Border routers exchange prefix snapshots with ordered domain paths. A newer snapshot replaces the previous one. Omitting a prefix withdraws it. A router rejects paths that contain its own domain or do not start with the sending domain.

| Route source | Preference | Eligible export destinations |
| --- | --- | --- |
| Local | 1 | Customers, peers and providers |
| Customer | 2 | Customers, peers and providers |
| Peer | 3 | Customers |
| Provider | 4 | Customers |

Lower preference numbers win. For otherwise eligible routes, selection proceeds by domain path length, internal distance plus prefix metric, then originating router ID. Export policy uses the balanced class and excludes destinations already present in the domain path.

## Packet exchange and trust

| Mechanism | Function |
| --- | --- |
| HELLO | Neighbor discovery, session confirmation and link measurement |
| LSP / ACK | Signed topology distribution and acknowledgment |
| ROUTES / ROUTES_ACK | External route exchange and acknowledgment |
| SEGMENT | Transfer of large LSP and ROUTES bodies in packet version 3 |

Every packet carries a link authentication tag derived from HMAC-SHA-256. An Ed25519 signature identifies the originator of each LSP. A shared directory lists authorized keys, local prefixes and border routers. Optional route-origin rules check covered external prefixes against the final domain in the path. They provide no assurance about intermediate domains. PRP does not encrypt control traffic.

## Specification and scope

PRP is documented in an individual Internet-Draft. It is an experimental protocol for controlled networks and has no IETF endorsement. It does not interoperate with OSPF, IS-IS or BGP.

- [Published Internet-Draft, revision 08](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/08/) · [Text](draft/draft-kapiyoldas-prp-08.txt) · [RFCXML](draft/draft-kapiyoldas-prp-08.xml)
- [Routing protocol, revision 07](draft/draft-kapiyoldas-prp-07.txt) · [RFCXML](draft/draft-kapiyoldas-prp-07.xml)
- [Draft history and companion documents](draft/README.md)
- [Implementation status and open issues](draft/protocol-readiness-matrix.md)

Document revisions and packet versions are independent. Revisions 07 and 08 describe the default packet version 2 and optional version 3. Both ends of a link must use the same packet version.

The current implementation supports IPv4. IPv6, area hierarchy, congestion control, complete microloop prevention and independent interoperability testing remain open. The optional [capacity-safe transition procedure](draft/draft-kapiyoldas-prp-capacity-00.xml) is a separate experiment.

## Implementation and validation

The [Python routing daemon](prpd/) installs routes on Linux. The [laboratory guide](docs/prpd-lab.md) covers configuration, test commands and measurements. The [benchmarks](benchmarks/) and [recorded results](results/) document the conditions of each experiment.

## License

The source code and other repository files are licensed under the [Apache License 2.0](LICENSE), except for the Internet-Drafts in [draft/](draft/) (the `draft-kapiyoldas-*` files). Those are subject to [BCP 78 and the IETF Trust's Legal Provisions](https://trustee.ietf.org/license-info), as stated in each document.
