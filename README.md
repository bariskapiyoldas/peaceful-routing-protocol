# Peaceful Routing Protocol (PRP)

**Publication update (30 December 2026):** [PRP -02](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) was posted as an individual Internet-Draft. Submission validation passed (one idnits warning and two informational idnits3 comments). This is not an RFC or IETF working-group adoption.


## Experimental -03 working draft (31 December 2026)

[PRP -03 RFCXML](draft/draft-kapiyoldas-prp-03.xml) is an unsubmitted candidate. The [published -02 revision](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/02/) is an individual Internet-Draft. The [recovery experiment](docs/prp-recovery-authority.md) compares rollback of complete journal records with recovery using an independent reference. A prearmed ingress can trigger without a coordinator round trip. A retirement receipt and two forwarding observations gate capacity release. The [bounded authenticated collector](docs/prp-recovery-delivery.md) tests record loss, replay and stale references without network I/O.

**Validated research:** [CI run #193](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52835754216) passed the repository tests and PRP -02 rendering/idnits check. The tests establish only properties of the specified simulation assumptions. They do not establish independent forwarding evidence, authenticated wire interoperability, durable disk recovery, leader fencing, or measured physical convergence.

| Area | Current reference implementation | Limitation |
| --- | --- | --- |
| Capacity-safe transition | [Coordinator](src/prp_safe_transition.py) · [tests](tests/test_prp_control_channel.py) | Single writer; abstract evidence |
| Prearmed local protection | [Fast recovery](src/prp_capacity_fast_recovery.py) | No FIB programming or measured switchover |
| Loss, duplicate, replay and retry | [Control channel](src/prp_control_channel.py) · [bounded retry](src/prp_control_retry.py) | No authenticated wire transport |
| Coordinator restart | [Checkpoint](src/prp_checkpoint.py) · [tests](tests/test_prp_checkpoint.py) | Trustworthy complete snapshot assumed |
| Recovery records | [Wire profile and fixtures](docs/prp-recovery-wire.md) · [Python codec](src/prp_recovery_wire.py) | Partial protocol, two compatible codecs, external trust and transport required |
| Authenticated recovery delivery | [Collector](src/prp_recovery_delivery.py) · [192 schedules](benchmarks/prp_recovery_delivery.py) | No transport or durable barrier allocator; external forwarding observations required |
| Topology freshness | [Challenge and bounded-clock model](docs/prp-topology-freshness.md) · [875 cases](benchmarks/prp_freshness.py) | Authenticated origin, direct circuit and clock assurance are external; no FIB work |
| Exact multi-metric selection | [Algorithm and proof](docs/prp-exact-selection.md) · [Deterministic comparison](benchmarks/prp_exact_selection.py) | Work limit, specific objective, no forwarding installation |
| Release validation | [Observation contract](src/prp_release.py) · [tests](tests/test_prp_release.py) | Trusted identities and stable observation interval assumed |
| Partition and competing demand | [840 event orders](benchmarks/prp_partition.py) · [controls](tests/test_prp_partition.py) | One transient indication, one competing request, trusted observations after healing |
| Ingress reboot | [Deterministic grid](benchmarks/prp_recovery_grid.py) · [restart tests](tests/test_prp_ingress_recovery.py) | Local floor survives or ingress isolates. Rearming needs external confirmation. |
| Recovery authority | [Witness and local slot](src/prp_authority.py) · [tests](tests/test_prp_authority.py) | Trusted witness, one writer and one ingress per flow |
| Intent/commit recovery | [Journal model](src/prp_wal.py) · [tests](tests/test_prp_wal.py) | No fsync, atomic disk log or durable high-water mark |

**Reproduce:** `python3 -m unittest discover -s tests -t . -v`. RFCXML rendering: `xml2rfc --text --no-network draft/draft-kapiyoldas-prp-03.xml`; submission lint: `idnits --mode submission draft/draft-kapiyoldas-prp-03.xml`. See [RFC readiness](docs/prp-rfc-readiness.md), [checkpoint recovery](docs/prp-checkpoint-recovery.md), [bounded retry](docs/prp-bounded-retransmission.md), and [write-ahead limitations](docs/prp-write-ahead-recovery.md).

> **PRP unified routing vision (research):** PRP aims to combine OSPF/IS-IS topology awareness and convergence, BGP-style inter-domain policy and scalable reachability, and PRP's multi-metric (bandwidth, delay, packet loss, MTU, utilization, stability) capacity-aware, coordinated path selection across underlay, overlay and inter-domain use cases. The inter-domain path-vector model is only one component of this wider design. The earlier [PRP-00](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) documents a single-domain capacity-coordination experiment; it does **not** specify a BGP replacement. See [unified routing vision](docs/prp-unified-routing-vision.md), [metric profiles](docs/prp-metric-profiles.md), [multi-metric selector](src/prp_multimetric.py) and [selector tests](tests/test_prp_multimetric.py), [inter-domain architecture](docs/prp-interdomain-architecture.md), [roadmap](docs/prp-interdomain-roadmap.md), [research model](src/prp_interdomain.py) and [tests](tests/test_prp_interdomain.py). The model has no socket protocol or real forwarding yet. Run `python3 -m unittest tests.test_prp_interdomain tests.test_prp_multimetric -v` to test the new research components. The metric selector is policy-first and considers bandwidth, delay, packet loss, utilization, MTU and optional jitter; it does not yet discover routes or guarantee safe concurrent installations.

PRP is an experimental routing control plane by Barış Kapıyoldaş. Each router builds a shared view of traffic demands and link measurements, then computes a path proposal locally. The experiment asks whether a router can move traffic safely when another router has yet to leave a congested link.

## Unified-routing research components

[Bounded topology discovery](src/prp_topology.py) and [topology tests](tests/test_prp_topology.py) now enumerate simple paths over an explicit directed topology snapshot and pass them to the [multi-metric selector](src/prp_multimetric.py). The selector supports optional fail-closed measurement freshness checks. This is **not** live topology flooding, a distributed routing protocol, or forwarding installation. Candidate enumeration rejects incomplete searches when its configured bound is exceeded. Run `python3 -m unittest tests.test_prp_topology tests.test_prp_multimetric tests.test_prp_interdomain -v` for these research modules.

[Link-state database and flood model](src/prp_linkstate.py) and [link-state tests](tests/test_prp_linkstate.py) provide a synchronous, explicitly connected research simulation. Each node originates a sequence-numbered record of its directed outgoing links; flooding distributes newer records and rejects conflicting equal-sequence records. Nodes can then compute multi-metric paths from their local database. There is no live adjacency handshake, authentication, aging, purging on partition, incremental packet transport or FIB installation. In particular, disconnection does **not** automatically invalidate stale remote LSAs; an origin must advertise a new record or a future expiry mechanism must be specified. Run `python3 -m unittest tests.test_prp_linkstate -v` to exercise this prototype.

[HELLO adjacency research simulator](src/prp_adjacency.py) and [adjacency regression tests](tests/test_prp_adjacency.py) add round-based bidirectional neighbor confirmation, dead-interval expiry, local LSA withdrawal and reconnection. A one-way HELLO failure cannot sustain an adjacency. This remains an in-process model: HELLOs are injected by the harness, are not authenticated, and do not run over UDP/TCP. The LSDB now expires unrefreshed remote records after a configurable number of simulation rounds and periodically refreshes locally originated LSAs. Reciprocal link advertisements remain required for path eligibility. This does not establish authenticated freshness or real-world failure detection. Run `python3 -m unittest tests.test_prp_adjacency -v`.

**Restart fencing research:** The link-state model now orders LSAs by `(incarnation, sequence)` and exposes `Node.restart(new_incarnation)`. Restart publishes an empty outgoing-link set until adjacency evidence is re-established. An external persistent authority must guarantee monotonically increasing incarnation values; this is **not** supplied by the prototype. Local logical-round LSA aging and origin periodic refresh are now modeled. Expired-version floors prevent same-version replay, and newer `(incarnation, sequence)` records can restore reachability after a partition. These are bounded simulations, not a verified distributed anti-entropy protocol. Secure origin authentication, persistent restart fencing, wall-clock skew, and adversarial partition safety remain unimplemented. Sequence exhaustion is now fail-closed at 2^31-1; the caller must explicitly establish a higher fenced incarnation before further originations. `LinkStateLab.synchronize(a,b)` compares compact LSDB version summaries across an explicitly mutual adjacency and installs only newer records. This is an in-memory anti-entropy primitive, not a packet-level database-description/request/acknowledgment exchange. Run `python3 -m unittest tests.test_prp_linkstate tests.test_prp_adjacency -v`.

**Fast recovery performance:** `src/prp_fast_protection.py` pre-reserves edge-disjoint backups and selects an armed grant without route search. `update_topology()` increments a generation and invalidates all untriggered backup grants on any changed unavailable-edge snapshot; in-flight reservations remain held pending external evidence. `python3 -m benchmarks.prp_fast_protection` reports median/p95/p99/max *Python control-decision* latency over 10,000 iterations. It does not measure failure detection, FIB programming, packet loss, real network convergence, or hardware fast reroute. Performance claims require measured end-to-end experiments.\n\n**Packet interruption experiment:** `src/prp_packet_trace.py` samples deterministic packet delivery across a failed directed link, and `python3 -m benchmarks.prp_packet_recovery` compares preinstalled protection with unprotected forwarding. All microsecond delays are configured simulation assumptions; this is **not** UDP traffic, PCAP capture, hardware fast reroute or measured network loss. `EventDrivenPRP.run_until()` advances the logical event queue incrementally.\n\n## Peaceful Routing Protocol specification

[Current PRP -03 RFCXML candidate](draft/draft-kapiyoldas-prp-03.xml) · [Historical -00 text](draft/draft-kapiyoldas-prp-00.txt) · [Historical -00 RFCXML](draft/draft-kapiyoldas-prp-00.xml) · [Selection code](src/prp_selection.py) · [Conformance tests](tests/test_prp_selection.py)

The published `draft-kapiyoldas-prp-00` defines deterministic selection for infrastructure and tenant demands on a shared topology. Run `python3 -m unittest tests.test_prp_selection -v` from the repository root. The worked example is exercised by `test_competing_scopes`. The replica test shuffles the same topology, demands and candidates across ten local evaluations over twenty rounds. It assumes identical snapshots and successful installation between rounds. The existing UDP lab still uses its earlier planner. [Round comparison](src/prp_round.py) checks ownership, inventory coverage and exact agreement on a serialized snapshot and proposed histories. Run `python3 -m unittest tests.test_prp_round -v` for the [comparison tests](tests/test_prp_round.py). The profile assumes authenticated inputs. Comparison alone cannot authorize an installation.

[Profile 1 laboratory and results](docs/prp-profile-1.md) · [Authenticated exchange](src/prp_exchange.py) · [Selection benchmark](src/prp_benchmark.py)

Five loopback endpoints exchange reports and votes. A persistent per-round vote prevents conflicting proposals after a logical restart with intact storage. The decision is local and requires every member. Installation and drain confirmation remain outside the exchange.

**Related capacity study:** [Reusing Link Capacity after a Change of Traffic Engineering Coordinator](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) — individual submission. This is a published Internet-Draft, not an RFC or an IETF working-group specification.

The repository contains a research implementation, tests, bounded verification, packet experiments, and reproducibility records. The packet-forwarding laboratory is documented in [v0.8](docs/v08.md). [v0.9](docs/v09-handover-test-plan.md) now includes **executed model, persisted-state, subprocess restart, crash-injection and concurrent-ingress regression tests** for parts of H01–H10; the full multi-coordinator partition and hardware-drain acceptance campaign remains incomplete. The lab uses loopback traffic and does not install kernel routes.

## Run the lab

From the repository root with Python 3.12 and no external dependencies, run

```sh
python3 -m unittest discover -s tests -t . -v
python3 run.py lab --execute 7 --packets
python3 run.py lab --execute 7 --packets --drop-last-old
python3 run.py packet_trials
python3 run.py verify_epoch
python3 run.py verify_recovery
python3 run.py verify_commit
```

Use `python3 run.py lab --pause` to inspect each process after startup. The harness prints the temporary directory. Inspect `status1.json` through `status10.json` before pressing Enter. The completed run writes `events.json` in the working directory.

## Repository layout

- `src/` — routing, simulation, coordination and packet-lab modules.
- `tests/` — unit tests; discover using the command above.
- `verification/` — bounded model-checking and independent verification scripts.
- `run.py` — repository-root launcher that preserves the original script imports.
- `draft/` — PRP working draft, related capacity study and example checks.
- `docs/` and `results/` — methodology and retained reproducibility evidence.

The active [PRP validation workflow](.github/workflows/ci.yml) runs on Ubuntu, executes Python regression tests, parses RFCXML, renders and lints the PRP -03 candidate, and validates the recovery-capacity and research artifacts. [PRP validation #193](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52835754216) passed on 30 December 2026. Historical standalone workflows and older CI links do not represent the current validation baseline. CI does not prove production-grade partition safety or physical queue drain.

## Architecture

Four ingress routers reach three destinations through three transit routers. This produces 21 directed data links and 12 unsplit demands. Control adjacencies are bidirectional.

```mermaid
flowchart TD
    A[HELLO and neighbor expiry] --> B[STATE flooding]
    B --> C{Consistent membership?}
    C -->|No| D[HOLD]
    C -->|Yes| E[Plan largest demands first]
    C -->|One transit missing| K[Search ordered moves and restorations]
    K -->|No recovery| D
    K -->|Feasible| G
    E --> F[Check transition capacity]
    F --> G[Exchange READY digests]
    G --> H{All active members match?}
    H -->|Yes| I[Normal, full or partial agreement]
    H -->|No| J[WAIT]
```

A link carrying 93 Gbit/s could fall to 69 Gbit/s after one demand leaves and another arrives. If the 15 Gbit/s arrival precedes the 39 Gbit/s departure, the link sees 108 Gbit/s. PRP reserves the original load while checking additions. This conservative bound assumes fixed demand and capacity throughout the transition.

## Documentation and evidence

The historical laboratory notes are maintained in English. Run the current lab from the repository root. For earlier control-plane experiments, use the corresponding [source snapshot](CHANGELOG.md).

| Version | Method | Evidence |
| --- | --- | --- |
| [0.1](docs/v01.md) | Six routing policies on simulated traffic | [Summary](results/v01.csv) |
| [0.2](docs/v02.md) | Partial migration and capacity guard | [Experiment log](results/v02.txt) |
| [0.3](docs/v03.md) | Neighbor discovery, message format and restart behavior | [Three runs](results/run.txt) · [Tests](results/tests.txt) · [Events](results/events.json) |
| [0.4](docs/v04.md) | Single transit repair and generation-bound READY | [Five runs](results/v04-run.txt) · [22 tests](results/v04-tests.txt) · [2,751 cases](results/v04-repair.csv) |
| [0.5](docs/v05.md) | Ordered transfers, partial recovery and replay | [Five runs](results/v05-run.txt) · [29 tests](results/v05-tests.txt) · [2,751 cases](results/v05-recovery.csv) |
| [0.6](docs/v06.md) | Epoch-fenced, drain-confirmed execution (model only) | [Interleaving check](results/v06-commit.txt) · [35 tests](results/v06-tests.txt) |
| [0.7](docs/v07.md) | UDP execution and delayed commands | [UDP log](results/udp-preview.txt) · [45 tests](results/udp-tests.txt) · [Epoch example](verification/verify_epoch.py) |
| [0.8](docs/v08.md) | Sequence-based drain check on loopback | [12 trials](results/v08-packets.json) · [51 tests](results/v08-tests.txt) |
| [0.9 — partial verification](docs/v09-handover-test-plan.md) | Epoch fencing, persisted ingress recovery, crash-boundary journal checks, concurrent command serialization, admission model | [Test sources](tests/) · [Validation CI](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52771717663) · Full H01–H10 campaign still open |

Of 2,740 simulated failures affecting at least one flow, 977 allowed full recovery with existing paths pinned. Moving at most one healthy flow raised the count to 1,631. Allowing each healthy flow to move once raised it to 1,931. The model assumes confirmed drain before reuse. The original execution mode uses simulated confirmation. Packet mode observes the lab streams directly. See [v0.4](https://github.com/bariskapiyoldas/peaceful-routing-protocol/tree/a7c58837d5443fea4d88aadf75a366cac39d8f7a) to reproduce the earlier control plane.

## Related capacity study

See the [Datatracker record](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) for the published version and the [review packet](draft/external-review-packet-01.md) for the repository snapshot. The document concerns capacity reuse during coordinator handover. It defines no PRP wire protocol.

## Open questions

- Can a reduced membership continue planning without conflicting decisions during a partition?
- How should a new decision epoch invalidate an earlier READY message?
- When can independent forwarding observations safely release reserved capacity?

PRP uses a shared monotonic clock in this lab. Independent clock synchronization, production key management, fast reroute and forwarding-table installation remain research work. See the [version history](CHANGELOG.md).
