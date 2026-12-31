# Peaceful Routing Protocol (PRP)

**Experimental unified routing architecture** · [Internet-Draft -03 (posted 31 December 2026)](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) · [RFCXML](draft/draft-kapiyoldas-prp-03.xml)

PRP investigates a unified control plane for intra-domain and inter-domain routing. Its design combines topology-aware reachability, policy-controlled inter-domain exchange, deterministic multi-metric path selection, and capacity-safe traffic transitions. The current implementation is a research prototype, **not an interoperable routing protocol or an IETF standard**.

## Protocol architecture

PRP separates route computation from authorization to change forwarding state:

1. **Discover and validate topology.** Neighbor and link-state research models construct a directed topology view. Candidate paths require reciprocal connectivity and bounded, sufficiently fresh measurements.
2. **Select feasible paths.** Apply reachability, policy, MTU and capacity constraints before ranking candidates using bandwidth, utilization, delay, loss and stability. Exact bounded selection avoids ambiguous floating-point comparisons for the prototype objective.
3. **Coordinate transitions.** Check prospective additions against existing reservations; an intended path change does not immediately release capacity on the old path.
4. **Protect and recover.** Prearmed local repair can operate within a previously authorized bound. Restart recovery uses independently retained journal references, per-flow repair permits and ingress retirement barriers.
5. **Release capacity only with evidence.** Reservation release depends on operation-bound retirement and forwarding observations, rather than an acknowledgment of intent alone.

```mermaid
flowchart LR
    A[Neighbor and topology state] --> B[Freshness and policy checks]
    B --> C[Multi-metric path selection]
    C --> D[Capacity admission]
    D --> E[Transition authorization]
    E --> F[Ingress activation / local repair]
    F --> G[Retirement and forwarding evidence]
    G --> H[Release old-path capacity]
```

### Multi-metric path selection

Candidate routes are evaluated against explicit constraints rather than assuming one universal shortest-path metric. The prototype considers capacity, utilization, delay, packet loss, MTU and stability, subject to policy and measurement freshness. Candidate enumeration and exact optimization have configured work limits; exceeding a limit is not silently treated as proof of optimality.

**Implementation:** [topology](src/prp_topology.py) · [link-state model](src/prp_linkstate.py) · [multi-metric selector](src/prp_multimetric.py) · [exact selection analysis](docs/prp-exact-selection.md)

### Capacity-safe transitions

The core safety question is whether two individually feasible path changes can transiently overload a shared link. PRP retains old-path claims while accounting for new-path demand; installation, activation, verified retirement and capacity release are distinct events.

For a link with capacity `C`, the conservative admission condition is:

```text
existing reserved load + admitted new load <= C
```

This simplified bound is meaningful only under the model's stated demand, observation and reservation assumptions. A successful signaling exchange is **not** proof that packets have drained from the old path.

**Implementation:** [transition model](src/prp_safe_transition.py) · [release contract](src/prp_release.py) · [recovery authority](src/prp_authority.py)

### Recovery and authority

The experimental recovery profile examines coordinator restart, lost receipts, replay, ingress restart and bounded local repair. It distinguishes a retained journal tip from the authority to issue a new reservation or retire an old one. An ingress may execute a prearmed repair permit without a coordinator round trip, but it cannot infer safe capacity reuse solely from its own restart.

**Design:** [recovery authority](docs/prp-recovery-authority.md) · [authenticated recovery records](docs/prp-recovery-wire.md) · [delivery and retry](docs/prp-recovery-delivery.md)

## Protocol status and boundaries

| Component | Research status | Not yet specified or established |
| --- | --- | --- |
| Topology and adjacency | Deterministic link-state, HELLO and freshness simulations | Production discovery transport, authenticated origin and distributed convergence |
| Path computation | Bounded multi-metric selection and exact prototype objective | Full routing-policy semantics and production forwarding integration |
| Capacity admission | Reservation and transition state-machine models | Independently verified hardware drain and concurrent multi-writer safety |
| Local repair and restart | Permits, journal references, receipt-loss and restart tests | Durable fencing across arbitrary partitions and storage failures |
| Recovery messages | Experimental bounded record encoding and validation | Complete interoperable wire protocol, negotiation and key lifecycle |
| Inter-domain routing | Policy-aware architecture and research model | Complete inter-domain exchange and interoperability |

The current work **does not claim** production convergence latency, FIB installation, physical packet-loss performance, arbitrary split-brain safety, or independent-vendor interoperability. See the [standardization readiness matrix](draft/protocol-readiness-matrix.md) and [PCEP gap analysis](draft/pcep-gap-analysis.md).

## Specification and reproducibility

- **Current published draft:** [draft-kapiyoldas-prp-03](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) — Individual Internet-Draft, posted 31 December 2026; not an RFC or working-group adoption.
- **Source RFCXML:** [draft/draft-kapiyoldas-prp-03.xml](draft/draft-kapiyoldas-prp-03.xml).
- **Source code:** [src/](src/) · **Tests:** [tests/](tests/) · **Verification:** [verification/](verification/) · **Technical design:** [docs/](docs/).

Run the deterministic regression suite from the repository root:

```sh
python3 -m unittest discover -s tests -t . -v
```

Render the draft with `xml2rfc` when installed:

```sh
xml2rfc --text --no-network draft/draft-kapiyoldas-prp-03.xml
```

GitHub Actions validates the repository's research checks; a passing run is not a proof of correctness under unmodeled faults. The separate [capacity-reuse Internet-Draft](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) studies coordinator handover and is not the PRP wire specification.

## Research priorities

1. Define coordinator authorization and durable epoch fencing under partition and restart.
2. Formalize replay-resistant record identity, membership and recovery state synchronization.
3. Specify message exchange, error behavior and key management sufficiently for independent implementations.
4. Validate forwarding observations and transition safety beyond the deterministic model.

**Author:** Barış Kapıyoldaş · Independent research.
