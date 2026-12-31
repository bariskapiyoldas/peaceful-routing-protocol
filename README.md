# Peaceful Routing Protocol (PRP)

### A Unified, Multi-Metric Routing Architecture

**Designed by Barış Kapıyoldaş**  
Independent Network Protocol Research

[**IETF Internet-Draft**](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) · [**Protocol Specification (v3)**](draft/draft-kapiyoldas-prp-03.xml) · [**Research Implementation**](src/)

---

## Overview

**Peaceful Routing Protocol (PRP)** is a proposed routing architecture designed to bring topology awareness, policy-driven routing, multi-metric path selection, and capacity-aware traffic transitions into a unified framework.

Conventional routing approaches typically emphasize different objectives: rapid intra-domain convergence, scalable inter-domain policy exchange, or traffic-engineered path control. PRP explores how these capabilities could coexist within a coherent routing architecture, with particular attention to predictable path selection and safe network-state changes.

PRP is currently an **experimental research architecture**, not a deployed routing standard or a replacement for existing protocols.

## Design Principles

- **Unified routing model** — A common architectural approach spanning intra-domain, inter-domain, and overlay routing scenarios.
- **Multi-metric intelligence** — Path selection informed by bandwidth, latency, packet loss, utilization, MTU, stability, and routing policy.
- **Capacity awareness** — Routing decisions account for available resources and the temporary impact of traffic migrations.
- **Fast, controlled recovery** — Explore local protection and bounded recovery without compromising capacity safety.
- **Deterministic decisions** — Explicit constraints and reproducible route-selection behavior.
- **Resilient coordination** — Research into safe transitions during failures, restarts, and changes of control authority.

## Architectural Vision

```mermaid
flowchart TD
    A[Network Topology and Reachability] --> D[PRP Routing Intelligence]
    B[Network Metrics and Capacity] --> D
    C[Routing Policy] --> D
    D --> E[Multi-Metric Path Selection]
    E --> F[Capacity-Aware Transition Control]
    F --> G[Routing and Recovery Decisions]
```

PRP aims to make routing decisions that consider not only **which path is preferred**, but also **whether and when a transition to that path can occur safely**.

## Research Scope

The project investigates a unified routing model, bounded multi-metric optimization, capacity-safe traffic transitions, coordinated and local recovery, and resilient control-plane state.

The repository contains protocol design documents, deterministic simulations, reference code, and validation tests. Live multi-vendor interoperability, complete wire-protocol specification, production forwarding integration, and real-network convergence performance remain open research areas.

## IETF Publication

**Peaceful Routing Protocol (PRP): Unified Routing Architecture**  
**Author:** Barış Kapıyoldaş  
**Document:** `draft-kapiyoldas-prp-03`  
**Status:** Individual Internet-Draft — posted 31 December 2026

[Read the Internet-Draft on IETF Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/)

Publication as an Internet-Draft does not imply IETF endorsement, working-group adoption, RFC status, or standardization.

## Project Resources

- [Protocol specification (RFCXML)](draft/draft-kapiyoldas-prp-03.xml)
- [Research implementation](src/)
- [Technical documentation](docs/)
- [Validation and tests](tests/)
- [Protocol readiness and open issues](draft/protocol-readiness-matrix.md)

---

**Peaceful Routing Protocol (PRP)**  
*Designed by Barış Kapıyoldaş*
