# Peaceful Routing Protocol (PRP)

**[Barış Kapıyoldaş](https://github.com/bariskapiyoldas)** · Protocol Designer and Project Owner  
Independent Researcher, Türkiye · [ORCID 0009-0007-5217-6138](https://orcid.org/0009-0007-5217-6138)

**Internet Engineering Task Force** (IETF) · [Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) · [Reference implementation](prpd/) · [Laboratory guide](docs/prpd-lab.md) · [Test suite](tests/) · [RFC review notes](docs/prp-rfc-review.md)

## Abstract

The Peaceful Routing Protocol (PRP) is an experimental IPv4 routing protocol. Within a domain, routers exchange signed link-state advertisements and compute three sets of routes from a common topology. Between domains, border routers exchange prefix reachability and apply policies based on their relationships with neighboring domains.

Two questions guide the experiments. How often does a route change when its cost depends on the traffic it carries? How often do transient loops occur when routers install new routes at different times?

The [architectural review response](docs/prp-architecture-response.md) explains the application, the alternatives using existing protocols and the limits of the evidence. [Revision 09](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/09/) sets out the problem and four hypotheses. A [model of ordered updates](docs/prp-ordered-fib.md) eliminated the observed loops but increased unreachable samples after sudden failure. [Recovery tests](docs/prp-exit-lab.md) found that PRP restored delivery sooner than packaged FRR mainly because of two internal FRR waits, not because of protocol design. The evidence does not establish a need to replace existing protocols.

The [documentation index](docs/README.md) separates the routing implementation from earlier design proposals and capacity experiments. The [review response](docs/prp-architecture-response.md) maps the open questions to tests and publication decisions.

## Notation and Definitions

| Term | Meaning in PRP |
| --- | --- |
| Router ID | A 32-bit identifier for a router. Dotted notation identifies the router independently of its interface addresses. |
| Domain | A set of routers under one administration that share a link-state database. |
| Adjacency | A relationship between two neighboring routers that permits the exchange of routing information. |
| LSP | Link-state packet. A signed advertisement of a router’s links, their attributes and reachable prefixes. |
| Origin | The router that created an LSP. A neighbor forwarding the LSP may be several hops from its origin. |
| Metric profile | The rules that convert advertised attributes into a link cost for each traffic class. |
| Equal-cost next hops | Neighbors through which the destination has the same minimum path cost for a given class. |
| Loop-free alternate | A precomputed next hop that can carry traffic around a local failure without forwarding it back through the repairing router under the original topology. |
| Domain path | The ordered list of domains associated with an advertised prefix. The receiving border router uses it to detect loops and select routes. |
| Microloop | A temporary forwarding loop that can arise as routers install updated routes at different times. |
| Pair observation | One check of the forwarding path from a particular source to a particular destination at one sampling instant. |

## 1. Routing within a domain

PRP uses UDP on point-to-point links with one neighbor per interface. HELLO messages establish bidirectional reachability, confirm the session and check that both routers use the same metric profile.

When an internal adjacency forms, the sender transfers its link-state database. By default, it can have advertisements from eight origins awaiting acknowledgment at once. New topology updates proceed independently of this initial exchange.

Each router originates a link-state packet (LSP) describing its links, their attributes and the prefixes it can reach. A link enters the routing graph when both endpoints advertise it. The two directions can have different costs.

### 1.1. Traffic classes

A low-delay path and a high-capacity path can connect the same pair of routers. PRP runs Dijkstra’s algorithm once per traffic class, so latency-sensitive traffic and bulk transfers can take different paths. Each calculation retains equal-cost next hops.

| Traffic class | Path selection | Linux reference mapping |
| --- | --- | --- |
| Balanced | Weighs delay, bandwidth and packet loss | Main routing table |
| Latency | Gives delay and loss greater weight relative to bandwidth | Table 101 |
| Bulk | Favors configured bandwidth and low loss, with no delay term | Table 102 |

### 1.2. Local repair

On detecting a link failure, a router can switch to a precomputed loop-free alternate. A transient loop can still form elsewhere if one router installs its new next hop while another continues to use its previous route. Section 4.2 examines this interval.

## 2. Routing between domains

A border router advertises a snapshot of reachable prefixes and the ordered sequence of domains for each prefix. A newer snapshot replaces the preceding one. Omitting a prefix withdraws it. The receiver rejects a path if it includes the local domain or if its first domain differs from the sender’s.

| Route source | Preference | Eligible export destinations |
| --- | --- | --- |
| Local | 1 | Customers, peers and providers |
| Customer | 2 | Customers, peers and providers |
| Peer | 3 | Customers |
| Provider | 4 | Customers |

The router first selects the lowest preference number. It breaks ties by domain path length, then by the sum of internal distance and prefix metric, and finally by originating router ID. Export decisions use the balanced class. A router excludes destinations already present in the domain path.

## 3. Packet exchange and authentication

| Mechanism | Function |
| --- | --- |
| HELLO | Neighbor discovery, session confirmation and link measurement |
| LSP / ACK | Signed topology distribution and acknowledgment |
| ROUTES / ROUTES_ACK | External route exchange and acknowledgment |
| SEGMENT | Transfer of large LSP and ROUTES bodies in packet version 3 |

Each packet carries a link authentication tag derived from HMAC-SHA-256. Each LSP also carries the originator’s Ed25519 signature, which other routers can verify as the advertisement crosses the domain. Operators provision a directory of authorized keys, local prefixes and border routers.

Optional origin rules check covered external prefixes against the last domain in the advertised path. The check leaves intermediate domains unverified. Control traffic is unencrypted.

## 4. Experimental results

### 4.1. Route stability

When a flow moves to a less heavily loaded path, that path’s measured utilization rises. The former path may then appear cheaper, causing the flow to move back.

In a [600-second experiment](docs/prpd-lab.md) with two paths and an 800 Mbit/s demand, the preferred route changed ten times with load damping enabled. It remained stable throughout the run with the load metric disabled. PRP therefore excludes measured utilization from the default cost calculation.

The [two-path comparison](docs/prp-architecture.md#pilot-study) covers 15 traffic conditions and six policies. Relative to the default, explicit load feedback reduced excess offered traffic in four conditions and increased it in one. Against a simple saturation rule it tied in ten conditions and produced more excess in five. These are simulated offered volumes. The comparison does not measure packet loss or compare running OSPF and IS-IS implementations.

### 4.2. Transient loops

The [convergence simulation](benchmarks/prpd_microloops.py) followed every ordered source–destination pair at 5 ms intervals. Each of the 20 simulated routers took between 0 and 100 ms to install a new forwarding table. The experiment compared two settings across 12 random seeds.

| Local delay | Observations with a loop | Observations with an unreachable destination |
| ---: | ---: | ---: |
| 0 ms | 2,003 | 2,120 |
| 300 ms | 994 | 2,120 |

A loop affecting one pair for three consecutive samples contributes three observations. The [recorded counts](results/prpd-microloops.txt) therefore measure how often the simulation encountered a loop across pairs and time. They do not give the number of distinct failures or the outage duration for a particular flow.

### 4.3. Forwarding exposure by traffic class

The [all-path observer](prpd/diagnostics.py) checks every equal-cost forwarding branch in a snapshot. In one matched failure, the balanced and bulk classes showed no loop exposure while the latency class showed 22 looping pair-samples. A clean balanced table cannot establish safety for all classes. The [study](docs/prp-class-repair.md) includes all 32 trials and explains why these counts cannot be interpreted as packet loss.

### 4.4. Does the steering decision require PRP packets?

A [standalone ingress policy](docs/prp-policy-transfer.md) reproduced the load-sensitive path at all 1,440 sampled points across twelve runs, both in replay and with its own feedback. It assumed two available paths and identical access to measurements. The experiment isolates path selection. It leaves the cost of learning, installing and maintaining those paths open.

In a [dual-exit simulation](docs/prp-boundary.md), two routers forwarded traffic back to each other for 80 consecutive 1 ms samples during a peer failure with unrelated route updates. The paired run without those updates showed no loop. Both runs selected the expected provider route by the end of the trial.

A [scheduling experiment](docs/prp-spf-timing.md) found that the order in which routers recompute paths affects loop duration. Prioritizing a withdrawal when a local external alternative exists reduced looping in this fixture. Some loops persisted, particularly on the longer link. In [216 further paired trials](docs/prp-spf-stress.md) across three nine-router topologies, loop counts were unchanged. Only the mesh showed fewer snapshots with a missing forwarding branch.

### 4.5. Reproduction after revision 09

[Route withdrawal trials](docs/prp-exit-lab.md#route-withdrawal) give first measurements whose two sides are not yet comparable. The [post-publication study](docs/prp-post09.md) checks every installed next hop on two historical carrier graphs and exercises a JavaScript border peer against the Python engine. The [exit trial summary](results/prp-exit-summary.csv) separates 200 recorded trials by software build, routing configuration and event.

## 5. Specification and implementation

PRP is an individual Internet-Draft for controlled experiments. It has no IETF endorsement and does not interoperate with OSPF, IS-IS or BGP. Revisions 07, 08 and 09 describe packet version 2 and the optional version 3. Both ends of a link must use the same packet version.

- [Published Internet-Draft, revision 09](draft/draft-kapiyoldas-prp-09.txt) · [RFCXML](draft/draft-kapiyoldas-prp-09.xml) · [Evidence and open questions](docs/prp-rfc-review.md#revision-09)
- [Previous revision 08](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/08/) · [Text](draft/draft-kapiyoldas-prp-08.txt) · [RFCXML](draft/draft-kapiyoldas-prp-08.xml)
- [Routing protocol, revision 07](draft/draft-kapiyoldas-prp-07.txt) · [RFCXML](draft/draft-kapiyoldas-prp-07.xml)
- [Draft history and companion documents](draft/README.md)
- [Implementation status and open issues](draft/protocol-readiness-matrix.md)

The [Python daemon](prpd/) installs routes on Linux. The [laboratory guide](docs/prpd-lab.md) describes the configuration and test procedures. The [benchmarks](benchmarks/) and [recorded results](results/) document the experiments.

IPv6, area hierarchy, congestion control, complete microloop prevention and independent interoperability testing remain open. The [capacity-safe transition procedure](draft/draft-kapiyoldas-prp-capacity-00.xml) is a separate experiment.

## License

The [historical graph data](benchmarks/data/README.md) retain their CC BY 4.0 attribution. The remaining source code and other repository files are licensed under the [Apache License 2.0](LICENSE), except for the Internet-Drafts in [draft/](draft/) (the `draft-kapiyoldas-*` files). Those are subject to [BCP 78 and the IETF Trust's Legal Provisions](https://trustee.ietf.org/license-info), as stated in each document.
