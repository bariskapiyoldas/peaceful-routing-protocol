# Peaceful Routing Protocol (PRP)

PRP is an experimental routing control plane by Barış Kapıyoldaş. Each router builds a shared view of traffic demands and link measurements, then computes a path proposal locally. The experiment asks whether a router can move traffic safely when another router has yet to leave a congested link.

**Latest implemented lab · v0.8** — Ten local processes exchange authenticated control messages. The optional [UDP forwarding experiment](docs/v08.md) uses real loopback datagrams and a user-space relay table. The coordinator waits for the complete old sequence and a delivery on the new path before reusing capacity for a move. The lab does not install kernel routes. Use it only on an isolated host.

**Published individual Internet-Draft (-00, 29 December 2026)** — [IETF Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/) · [Repository text](draft/draft-kapiyoldas-teas-recovery-capacity-00.txt) · [RFCXML source](draft/draft-kapiyoldas-teas-recovery-capacity-00.xml) · [Review notes](draft/README.md). Publication as an Internet-Draft does not imply RFC status, IETF consensus or working-group adoption.

**v0.9 verification plan (not yet implemented or executed)** — [Coordinator handover, crash/restart and split-brain test plan](docs/v09-handover-test-plan.md). This document specifies ten planned scenarios and publication gates; it is not evidence of successful execution. The current in-memory commit model does not implement durable restart recovery. The plan is on `main`.

**Publication scope** — The published individual Internet-Draft targets *Informational* status and describes capacity accounting and coordinator-handover safety considerations without defining a new wire protocol. A complete PRP protocol specification, if pursued, will be a separate work item. The -00 individual Internet-Draft was posted on 29 December 2026; no TEAS working-group endorsement or RFC status is claimed.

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
- `draft/` — Informational Internet-Draft source and example checks.
- `docs/` and `results/` — methodology and retained reproducibility evidence.

The directory refactor has not yet been independently regression-tested in a clean Python environment. Historical docs may show pre-refactor script paths; use the commands above for the current layout.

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

The detailed lab notes are in Turkish. Run the current lab from the repository root. For earlier control-plane experiments, use the corresponding [source snapshot](CHANGELOG.md).

| Version | Method | Evidence |
| --- | --- | --- |
| [0.1](docs/v01.md) | Six routing policies on simulated traffic | [Summary](results/v01.csv) |
| [0.2](docs/v02.md) | Partial migration and capacity guard | [Experiment log](results/v02.txt) |
| [0.3](docs/v03.md) | Neighbor discovery, message format and restart behavior | [Three runs](results/run.txt) · [Tests](results/tests.txt) · [Events](results/events.json) |
| [0.4](docs/v04.md) | Single transit repair and generation-bound READY | [Five runs](results/v04-run.txt) · [22 tests](results/v04-tests.txt) · [2,751 cases](results/v04-repair.csv) |
| [0.5](docs/v05.md) | Ordered transfers, partial recovery and replay | [Five runs](results/v05-run.txt) · [29 tests](results/v05-tests.txt) · [2,751 cases](results/v05-recovery.csv) |
| [0.6](docs/v06.md) | Epoch-fenced, drain-confirmed execution (model only) | [Interleaving check](results/v06-commit.txt) · [35 tests](results/v06-tests.txt) |
| [0.7](docs/v07.md) | UDP execution and delayed commands | [UDP log](results/udp-preview.txt) · [45 tests](results/udp-tests.txt) · [Epoch example](verify_epoch.py) |
| [0.8](docs/v08.md) | Sequence-based drain check on loopback | [12 trials](results/v08-packets.json) · [51 tests](results/v08-tests.txt) |
| [0.9 — planned](docs/v09-handover-test-plan.md) | Independent coordinator handover and crash/restart verification | Test design only; no execution results |

Of 2,740 simulated failures affecting at least one flow, 977 allowed full recovery with existing paths pinned. Moving at most one healthy flow raised the count to 1,631. Allowing each healthy flow to move once raised it to 1,931. The model assumes confirmed drain before reuse. The original execution mode uses simulated confirmation. Packet mode observes the lab streams directly. See [v0.4](https://github.com/bariskapiyoldas/peaceful-routing-protocol/tree/a7c58837d5443fea4d88aadf75a366cac39d8f7a) to reproduce the earlier control plane.

## Open questions

- Can a reduced membership continue planning without conflicting decisions during a partition?
- How should a new decision epoch invalidate an earlier READY message?
- When can independent forwarding observations safely release reserved capacity?

PRP uses a shared monotonic clock in this lab. Independent clock synchronization, production key management, fast reroute and forwarding-table installation remain research work. See the [version history](CHANGELOG.md).
