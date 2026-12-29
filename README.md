# Peaceful Routing Protocol (PRP)

PRP is an experimental routing control plane by Barış Kapıyoldaş. Each router builds a shared view of traffic demands and link measurements, then computes a path proposal locally. The experiment asks whether a router can move traffic safely when another router has yet to leave a congested link.

**Current scope · v0.4** — Ten Python processes exchange UDP messages over loopback on one Linux host. The lab does not install routes or forward application packets. Do not expose the unauthenticated protocol to a production network.

## Run the lab

From the repository root with Python 3.12 and no external dependencies, run

```sh
python3 -m unittest -v
python3 lab.py --runs 5
python3 verify_repair.py
```

Use `python3 lab.py --pause` to inspect each process after startup. The harness prints the temporary directory. Inspect `status1.json` through `status10.json` before pressing Enter. The completed run writes `events.json` in the working directory.

## Architecture

Four ingress routers reach three destinations through three transit routers. This produces 21 directed data links and 12 unsplit demands. Control adjacencies are bidirectional.

```mermaid
flowchart TD
    A[HELLO and neighbor expiry] --> B[STATE flooding]
    B --> C{Consistent membership?}
    C -->|No| D[HOLD]
    C -->|Yes| E[Plan largest demands first]
    C -->|One transit missing| K[Repair affected paths]
    K -->|No assignment| D
    K -->|Feasible| G
    E --> F[Check transition capacity]
    F --> G[Exchange READY digests]
    G --> H{All active members match?}
    H -->|Yes| I[MATCH or REPAIR_MATCH]
    H -->|No| J[WAIT]
```

A link carrying 93 Gbit/s could fall to 69 Gbit/s after one demand leaves and another arrives. If the 15 Gbit/s arrival precedes the 39 Gbit/s departure, the link sees 108 Gbit/s. PRP reserves the original load while checking additions. This conservative bound assumes fixed demand and capacity throughout the transition.

## Documentation and evidence

The detailed lab notes are in Turkish. Each experiment can be run independently from the repository root.

| Version | Method | Evidence |
| --- | --- | --- |
| [0.1](docs/v01.md) | Six routing policies on simulated traffic | [Summary](results/v01.csv) |
| [0.2](docs/v02.md) | Partial migration and capacity guard | [Experiment log](results/v02.txt) |
| [0.3](docs/v03.md) | Neighbor discovery, message format and restart behavior | [Three runs](results/run.txt) · [Tests](results/tests.txt) · [Events](results/events.json) |
| [0.4](docs/v04.md) | Single transit repair and generation-bound READY | [Five runs](results/v04-run.txt) · [22 tests](results/v04-tests.txt) · [2,751 cases](results/v04-repair.csv) |

With R6 stopped, nine processes agreed on replacement paths for all four affected demands. With R5 stopped instead, the same fixture had no feasible repair with surviving paths pinned. The nine processes withheld their proposal. These observations refer to a fixed baseline and separate failures. See [v0.3](https://github.com/bariskapiyoldas/peaceful-routing-protocol/tree/prp-v0.3) for the earlier lab.

## Open questions

- Can a reduced membership continue planning without conflicting decisions during a partition?
- How should a new decision epoch invalidate an earlier READY message?
- When can independent forwarding observations safely release reserved capacity?

PRP uses a shared monotonic clock in this lab. Independent clock synchronization, authenticated messaging, fast reroute and forwarding-table installation remain research work. See the [version history](CHANGELOG.md).
