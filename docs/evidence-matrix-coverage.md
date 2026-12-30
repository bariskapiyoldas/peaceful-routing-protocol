# E01–E09 evidence matrix: implementation coverage audit

Status: **source-level coverage assessment**, 30 December 2026. This is not a new executed test campaign, a hardware validation, or an assertion that all draft scenarios pass. Source files were inspected on `main` before this document was written. The [draft's E01–E09 matrix](../draft/draft-kapiyoldas-teas-recovery-capacity-01.xml) defines expected decisions under explicit assumptions.

## Update: executable E01–E09 decision examples (30 December 2026)

The standalone `src/capacity_admission.py` oracle and `tests/test_capacity_admission.py` now implement **deterministic model-level** E01–E09 decisions. E02 (24), E03 (23) and E04 (20) exercise the exact 100 Gbit/s boundary. E05 rejects mismatched epoch, operation, interval, resource and direction. E06–E09 fail closed on incomplete contributors, unfenced old actions, unsupported zero-counter inference and missing serialization. Additional tests reject unauthorised and invalid bounds.

**Scope warning:** These tests assume the supplied residual upper bound is sound. They do not derive it from real telemetry, authenticate evidence, perform distributed locking or validate hardware forwarding. The original table below records coverage *before* this implementation; its “not demonstrated” labels are retained as a historical snapshot rather than rewritten as physical acceptance.

## Update: local atomic reservation contention (30 December 2026)

`src/reservation_ledger.py` and `tests/test_reservation_ledger.py` add an **in-process** locked check-and-reserve operation. Two competing threads requesting the same remaining headroom cannot both succeed. Tests also require explicit confirmation before releasing an accepted reservation, reject duplicate operation IDs and reject invalid numeric inputs.

This is a narrower E09 precursor, **not** a distributed reservation system. The ledger is volatile, applies to one resource, and relies on an externally supplied, correctly scoped residual bound. It does not prove safe cross-process admission, crash recovery, fencing of multiple coordinators, or real traffic measurement. Passing these tests must not be interpreted as physical or distributed safety evidence.

## Update: durable single-writer reservation experiment (30 December 2026)

`src/durable_reservation.py` and `tests/test_durable_reservation.py` implement a separate JSON/fsync journal experiment. A successful reserve or confirmed release is written through a temporary file, atomic replacement and directory fsync before returning success. Restart tests retain pending capacity, reject a duplicate completed operation, and refuse malformed or overcommitted journal state. A new object reading the same journal represents **sequential restart**, not concurrent independent processes.

**Critical restrictions:** This model assumes exactly one writer at a time, a trusted and durable local filesystem, and a journal file that has not been deleted or replaced. An unexpected I/O error must halt the operator and require reconciliation. It does not provide an inter-process lock, leader fencing, distributed agreement, authenticated device evidence, or automatic recovery from a partially failed filesystem write. The caller-supplied residual bound is still an unverified assumption. This experiment does not justify cross-process or network-level admission.

## Coverage by scenario

| Draft case | Relevant existing source or result | Coverage assessment | What remains |
| --- | --- | --- | --- |
| E01: path switched, no residual evidence; block | `tests/test_handover_persistence.py`, `tests/test_evidence.py` | **Partial model precursor**: pending claims and explicit release gates, not a complete rate-bound admission decision | End-to-end rate-bound decision with an identical selected-path report in both safe and unsafe histories |
| E02: O=24, total=101; block | No case-specific numeric test identified in inspected sources | **Not demonstrated** | Exact boundary test for resource, direction and interval |
| E03: O=23, total=100; admit conditionally | No case-specific numeric test identified in inspected sources | **Not demonstrated** | Exact boundary test plus provenance, completeness and atomic admission checks |
| E04: O=20, total=97; admit without zero drain | `tests/test_evidence.py` models claim release, not bounded partial release | **Not demonstrated** | Partial residual-load reduction without treating it as full completion |
| E05: stale evidence after path-ID reuse; block | `tests/test_evidence.py::TestEvidence.test_h08_stale_evidence_cannot_release_reused_path` and duplicate-completion test | **Covered in isolated in-memory model** | Authenticated cross-device evidence and real process restart |
| E06: missing ingress promise; block | `tests/test_h07_partial_view_admission.py::TestH07PartialViewAdmission.test_missing_each_ingress_blocks_admission` | **Covered in in-memory admission model** | Actual network partition and independently bounded missing contribution |
| E07: pending old-path reinjection; block | `tests/test_handover_persistence.py`, `tests/test_journal.py` | **Partial precursor**: persisted pending claims and unverified installation | Real asynchronous hardware action reconciliation |
| E08: zero counter delta without residence bound; block | No direct counter-based negative-control test identified | **Not demonstrated** | Explicit negative-control trace with buffered old-path traffic |
| E09: concurrent reservations without serialization; reject | `tests/test_h10_concurrent_commit.py`, `tests/test_h10_partition.py`, `tests/test_h10_concurrent_write_probe.py` | **Partial precursor**: local ingress locking and competing commands | Cross-resource admission ledger and truly distributed partition/split-brain |

## Evidence interpretation

The repository's `src/evidence.py` and related tests model *operation-bound full claim release*. That is not equivalent to a defensible **nonzero residual traffic bound O** for a particular measurement interval. In particular, E03 and E04 must not be marked passed merely because a boolean drain event allows a claim to be removed. The numerical inequalities are simple arithmetic; the research question is whether the claimed bound is justified by observable, operation-specific evidence.

The CI workflow for commit `5e894c1` reports successful PRP validation ([run #53](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52775523930)). Python regression run #15 was queued when checked. A passing workflow validates the checks it executes; it does not turn unimplemented E-cases into executed evidence.

## Smallest useful next technical artifact

Implement a standalone, deterministic **admission-bound decision test** with explicit inputs `B`, `O`, `N`, `C`, contributor completeness, operation identity, interval applicability and concurrent reservation serialization. Include E01–E04 positive/negative boundary tests and E05–E09 fail-closed controls. Keep this distinct from real forwarding or telemetry validation.

Separately, obtain a real measurement source or operator review showing whether an upper bound on already-admitted old-path traffic can actually be established. If no defensible source exists, document the rule as conditional guidance rather than a deployable safety guarantee.

## RFC decision gate

The novelty claim is still **unverified**. RFC 8231 and the related recovery-admission Internet-Draft cover substantial adjacent work. Before requesting standalone Informational publication, ask PCE/TEAS reviewers whether evidence sufficiency is an independently useful gap or belongs as an extension to existing recovery-admission guidance. Do not treat GitHub commits, CI success, or a Datatracker individual submission as WG adoption or RFC publication.
