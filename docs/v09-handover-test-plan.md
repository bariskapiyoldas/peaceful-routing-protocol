# PRP v0.9 — Coordinator handover and restart verification

> The 0.9 label belongs to a historical coordinator test series. It does not denote Internet-Draft revision 09. See the [handover evidence](teas-02-review.md).

Status: **partial verification implemented and executed**; the full H01–H10 multi-coordinator, multi-device acceptance campaign is **not complete**. Model, persistent-ingress, subprocess crash, journal and concurrent-command precursor tests are maintained in the repository. The individual -00 Internet-Draft was posted on 29 December 2026; this plan is not a submitted IETF document.

## Hypothesis
A successor must not admit dependent traffic until all relevant ingress devices have durably fenced the predecessor and unresolved installation/drain claims have been reconciled. Merely observing the selected new path is insufficient.

## Mandatory scenarios

| ID | Injection | Expected invariant |
| --- | --- | --- |
| H01 | Two live coordinators attempt distinct generations with delayed PREPARE | Only commands for each ingress's highest durably promised generation may apply; no conflicting admission |
| H02 | Kill coordinator after COMMIT transmission but before reply | Successor learns active and pending operations, retains outstanding claims |
| H03 | Kill coordinator after forwarding switch but before old-path drain | New-path delivery must not release old-path capacity |
| H04 | Restart coordinator from persisted journal with duplicate COMMIT | Duplicate cannot apply twice or bypass drain |
| H05 | Restart ingress after persisting generation but before sending PROMISE | Earlier-generation COMMIT remains fenced |
| H06 | Delay predecessor COMMIT until after successor PREPARE | Old COMMIT rejected even if network later delivers it |
| H07 | Withhold one ingress report during handover | Dependent admission blocks unless independently bounded |
| H08 | Reuse path ID for later operation; replay earlier drain evidence | Earlier evidence cannot release newer claim |
| H09 | Crash between durable journal write and hardware completion | Successor identifies pending installation rather than assuming completion |
| H10 | Partition coordinators while both remain running | No split-brain admission; explicit fail-closed outcome |

## Required evidence
- Run separate OS processes for both coordinators and ingress participants; isolate transport and persistent state.
- Inject process termination at each transition boundary, including before and after durable writes.
- Persist generation, operation identifier, accepted commands, active forwarding, pending installation, and outstanding claims with explicit recovery semantics.
- Record monotonic event identifiers, message source, generation, operation ID, process ID, restart count, and forwarding observations.
- Assert **at every step**: resource offered-load upper bound <= capacity; no old-generation application after a durable promise; no release based on mismatched drain evidence; no dependent admission with unresolved relevant ingress.
- Produce machine-readable trace, seeds, environment, pass/fail summary, and negative controls. Do not claim physical queue-drain guarantees from loopback packet observations.

## Important model gaps (verified against main commit.py)
1. `Ingress` in `src/commit.py` is an in-memory NamedTuple; durable storage and recovery are not implemented in that model. The separate transport lab has file-backed ingress state; this does not establish full crash-safe coordinator handover.
2. `on_commit` uses the highest applied step index but does not persist an operation payload fingerprint for idempotency across restart.
3. `on_drained` is driven by trusted positive evidence in the model; independent cross-device drain evidence is not implemented.
4. `verify_commit.py` explores message interleavings, not actual coordinator process crash/restart.
5. The existing UDP lab runs forwarding sockets in one process and does not demonstrate independent device queues.

These are validation gaps, not confirmed production vulnerabilities.

## Publication gates
- [ ] H01–H10 implemented and executed, including failing negative controls.
- [ ] Reproducible logs and exact version/commit documented.
- [ ] RFC 3209, 8231, 8232 and the related recovery-admission Internet-Draft compared claim-by-claim; avoid claiming novelty where prior mechanisms suffice.
- [ ] Draft scope remains Informational, with no PRP wire protocol specification.
- [ ] Seek technical feedback from TEAS/PCE contributors; distinguish informal review from WG adoption.
- [ ] Verify RFCXML rendering, idnits, references and submission metadata.
- [ ] Explicit author approval **before** any Datatracker submission.

## Model-level precursor checks

`tests/test_handover_model.py` exercises selected H01, H06 and H07 invariants in the existing deterministic ingress model. These are **not** process-kill, durable-restart, partition or packet-drain tests and do not satisfy the H01–H10 publication gate. Run `python3 -m unittest tests.test_handover_model -v` from the repository root.

## Persistent-ingress precursor checks (H02–H05)

`tests/test_handover_persistence.py` tests file-backed ingress state through endpoint object re-instantiation: pending claim retention, no release from new-path state alone, duplicate command handling after a trusted lab drain, and persistence of a higher promised epoch. These are **endpoint restart simulations**, not OS process-kill tests, coordinator journal recovery, durable hardware acknowledgments, or independent drain evidence. In particular, H03 uses state assertions rather than physical forwarding observations. The H02–H05 full acceptance gates remain unchecked.

Run `python3 -m unittest tests.test_handover_persistence -v`.

## Abrupt ingress-process exit precursor checks

`tests/test_process_restart.py` launches a separate Python subprocess, persists a promised epoch or pending drain claim, then terminates it with `os._exit(17)`. The parent process reloads the state and asserts that old commands remain fenced and outstanding claims remain recorded. This tests **after-successful-write** recovery only: it does not inject termination during a write, simulate power loss, restart a coordinator, or verify hardware state. The H02 and H05 full acceptance gates remain open.

Run `python3 -m unittest tests.test_process_restart -v`.

## H08/H10 isolated precursor models

`src/evidence.py` and `tests/test_evidence.py` model operation-specific evidence binding, trusted issuer checks, duplicate release rejection, and fail-closed admission after epoch changes. These are isolated in-memory reference checks, **not** integrated transport, authenticated evidence verification, process partition, external leader election, or production split-brain guarantees. H08 and H10 remain unfulfilled at the process-level acceptance gate.

## H09 coordinator journal precursor

`src/journal.py` and `tests/test_journal.py` introduce a file-backed **intent journal**. An operation written before hardware action remains `PENDING` after object restart; only an explicit independent verification flag may mark `INSTALLED_UNDRAINED`. Duplicate operation IDs with conflicting payloads are rejected. This does **not** implement actual hardware verification, coordinator leader election, atomicity across the journal and a device, or crash injection during writes. H09 full acceptance remains open.

## Journal fault-injection precursor (H09)

`tests/test_journal_crash.py` uses child-process `os._exit` injection immediately before and after the journal's atomic file replacement. The parent verifies that the pre-replacement crash preserves the old journal, while a post-replacement crash exposes the new operation as `PENDING`, never as confirmed hardware installation. These checks cover process termination at two local filesystem boundaries, **not** storage power-loss durability, concurrent writers, partial hardware updates, or a full multi-coordinator recovery. H09 remains open.

## H10 two-process sequential-delivery precursor

`tests/test_h10_partition.py` runs two distinct coordinator command processes against the same persisted ingress state, in a controlled sequential delivery order. The higher epoch fences the lower epoch's delayed COMMIT and lower PREPARE. **This is not a true concurrent network-partition test**: it does not model races in concurrent file access, leader election, different ingress views, or cross-device admission. H10 remains open pending full multi-process partition tests.


## H10 concurrency hardening (main branch)

The experimental ingress transport now uses a per-ingress advisory `flock`
lock around reload, epoch validation, and durable state replacement in
`Endpoint.accept`. Standalone `prepare_locked` and `commit_locked`
helpers use the same lock convention. The lock file is separate from the
atomically replaced state file, so its inode remains stable across replacements.

Added regression cases:

- `test_h10_concurrent_write_probe.py`: two independent subprocesses take
  stale snapshots, then attempt generation changes in adversarial order using
  the locked transaction helper. The highest generation must remain durable.
- `test_h10_endpoint_locking.py`: an Endpoint with an outdated cached state
  must not overwrite a higher generation persisted by another Endpoint.
- `test_h10_stale_commit.py`: delayed authenticated COMMIT and repeated
  lower-generation PREPARE must not alter the higher promised generation.
- `test_h10_concurrent_commit.py`: competing OS processes issue distinct
  same-generation COMMIT payloads against one ingress; only one path change
  may persist, with a single outstanding drain claim.

These are lab-level invariants, not a full H10 partition result. The lock is
advisory: a writer that bypasses it (including direct calls to `store`) can
still overwrite state. No distributed lock or leader election is provided.
The endpoint's token and proposal/binding setup remain local lab state;
this test campaign does not establish authenticated cross-process takeover.
No independent forwarding-plane, drain, or capacity evidence is generated by
these cases.

**Verification:** [PRP validation #46](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52771717663) and [Python regression #8](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/52771717527) completed successfully for commit `612d819` on 30 December 2026. This commit includes the concurrent-COMMIT regression and H07 reconciliation fixes. H10 remains open at the full distributed-partition acceptance level, as do the other unchecked publication gates.

## H07 report retransmission and admission precursor

`tests/test_h07_partial_view_admission.py` exercises missing-ingress blocking, conflicting epochs, conflicting same-owner reports, idempotent identical retransmissions, external-authorization gating, and unresolved-claim blocking. `src/commit.py` treats an identical duplicate promise as a harmless retransmission but rejects a conflicting promise for the same ingress. An earlier strict duplicate-rejection change broke the established idempotency test; the corrected behavior passed in the CI runs linked above. These checks use an in-memory `AdmissionFence` and do **not** prove externally coordinated leader authorization or partition safety.
