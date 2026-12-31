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
flowchart TB
    subgraph INPUT["01 · NETWORK INTELLIGENCE"]
        direction LR
        TOPO["Topology & Reachability"]
        METRICS["Link Metrics & Capacity"]
        POLICY["Routing Policy & Constraints"]
    end

    subgraph CORE["02 · PRP UNIFIED CONTROL PLANE"]
        direction TB
        VALIDATE["Topology & State Validation"]
        SELECT["Deterministic Multi-Metric<br/>Path Selection"]
        ADMIT["Capacity-Aware Admission<br/>& Transition Coordination"]
        VALIDATE --> SELECT --> ADMIT
    end

    subgraph EXEC["03 · ROUTING & RESILIENCE"]
        direction LR
        ROUTE["Path Decision<br/>& Activation"]
        RECOVER["Local Protection<br/>& Recovery"]
        VERIFY["Retirement Evidence<br/>& Capacity Release"]
        ROUTE --> VERIFY
        RECOVER --> VERIFY
    end

    TOPO --> VALIDATE
    METRICS --> VALIDATE
    POLICY --> VALIDATE
    ADMIT --> ROUTE
    ADMIT --> RECOVER
    VERIFY -. "validated state feedback" .-> VALIDATE

    classDef input fill:#eef2f7,stroke:#8293aa,color:#253449,stroke-width:1px;
    classDef core fill:#17324f,stroke:#345d82,color:#ffffff,stroke-width:1.5px;
    classDef exec fill:#e8f1f0,stroke:#5d8983,color:#193e3a,stroke-width:1px;
    class TOPO,METRICS,POLICY input;
    class VALIDATE,SELECT,ADMIT core;
    class ROUTE,RECOVER,VERIFY exec;
    style INPUT fill:#f8fafc,stroke:#d6dfe8,stroke-width:1px,color:#475569
    style CORE fill:#edf3f8,stroke:#b9c9d8,stroke-width:1px,color:#17324f
    style EXEC fill:#f4f9f7,stroke:#c8ddd7,stroke-width:1px,color:#27514b
    linkStyle default stroke:#8193a6,stroke-width:1.5px;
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
