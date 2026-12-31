# Peaceful Routing Protocol (PRP)

### A Unified, Multi-Metric Routing Protocol

**Designed by Barış Kapıyoldaş**  
Network Protocol Design & Development

[**IETF Internet-Draft**](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/) · [**Reference Implementation**](src/)

---

## Overview

**Peaceful Routing Protocol (PRP)** is a routing protocol under development that brings topology awareness, policy-driven routing, multi-metric path selection, and capacity-aware traffic transitions into a unified framework.

Conventional routing approaches typically emphasize different objectives: rapid intra-domain convergence, scalable inter-domain policy exchange, or traffic-engineered path control. PRP explores how these capabilities could coexist within a coherent routing architecture, with particular attention to predictable path selection and safe network-state changes.

PRP defines a routing architecture and experimental protocol mechanisms; complete interoperable routing exchanges remain under development.

## Design Principles

- **Unified routing model** — A common architectural approach spanning intra-domain, inter-domain, and overlay routing scenarios.
- **Multi-metric intelligence** — Path selection informed by bandwidth, latency, packet loss, utilization, MTU, stability, and routing policy.
- **Capacity awareness** — Routing decisions account for available resources and the temporary impact of traffic migrations.
- **Fast, controlled recovery** — Explore local protection and bounded recovery without compromising capacity safety.
- **Deterministic decisions** — Explicit constraints and reproducible route-selection behavior.
- **Resilient coordination** — Mechanisms for safe transitions during failures, restarts, and changes of control authority.

## Architectural Vision

PRP aims to make routing decisions that consider not only **which path is preferred**, but also **whether and when a transition to that path can occur safely**.

## Protocol Development

PRP development covers a unified routing model, bounded multi-metric optimization, capacity-safe traffic transitions, coordinated and local recovery, and resilient control-plane state.

The repository contains protocol design documents, deterministic simulations, reference code, and validation tests. Live multi-vendor interoperability, complete wire-protocol specification, production forwarding integration, and real-network convergence performance remain open implementation and interoperability work.

## IETF Publication

**Peaceful Routing Protocol (PRP): Unified Routing Architecture**  
**Author:** Barış Kapıyoldaş  
**Document:** `draft-kapiyoldas-prp-03`  
**Status:** Individual Internet-Draft — posted 31 December 2026

[Read the Internet-Draft on IETF Datatracker](https://datatracker.ietf.org/doc/draft-kapiyoldas-prp/)


## Project Resources

- [Protocol specification (RFCXML)](draft/draft-kapiyoldas-prp-03.xml)
- [Reference implementation](src/)
- [Technical documentation](docs/)
- [Validation and tests](tests/)
- [Protocol readiness and open issues](draft/protocol-readiness-matrix.md)

---

**Peaceful Routing Protocol (PRP)**  
*Designed by Barış Kapıyoldaş*
