# PRP recovery authority and local repair

[Experimental -03 candidate](../draft/draft-kapiyoldas-prp-03.xml) · [Model](../src/prp_authority.py) · [Tests](../tests/test_prp_authority.py)

**Question.** If an ingress can switch without a round trip, when can another writer safely spend the same capacity?

A local slot can outlive the writer that armed it. A backup consumes its reservation even while idle. A journal checksum cannot establish that the last surviving entry was the last committed one. The model adds a separate trusted reference to the exact authoritative journal. It also separates prevention of future triggers from evidence about prior traffic.

## Reproduce

Run `python3 -m unittest tests.test_prp_authority tests.test_prp_release -v` at the repository root. No network or third-party package is needed.

| Scenario | Expected observation |
| --- | --- |
| Negative control, journal alone | A valid stale image permits 50 units while a 60-unit backup can still occupy a 100-unit link. |
| Six successive states, zero through five pairs | All 30 strict prefixes fail. Six exact images preserve link charges on restart. The 15 even cuts include valid but obsolete complete prefixes. |
| Equal length, different history | The digest differs. Pair count alone would miss this. |
| Acknowledgment lost or witness unavailable | No permit escapes from a failed update. The writer stops. A new session needs the exact authoritative image. |
| Ten orderings preserving crash before restart before fence and trigger before retry | Nine allow exactly one trigger before the fence. One fences first. No trigger succeeds after the fence. |
| Retirement arrives before the permit | The delayed permit cannot arm. A retirement receipt alone cannot release capacity. |
| Second restart during reconciliation | Both reservations survive. Earlier evidence must be collected again. |

## Release evidence

The [strict release procedure](../src/prp_release.py) accepts the retirement receipt and both observations as a closed batch. Use it for the session model. The private journal mutation method is exercised separately to inject failures at every record boundary. The [release tests](../tests/test_prp_release.py) change each binding on each observation, substitute roles, replay a prior interval and interrupt the update after its first observation.

An external authority supplies the current barrier and ensures a stable observation interval from after retirement through release publication. Its number does not imply a synchronized clock or elapsed time. Distinct trusted roles are necessary but cannot by themselves establish that two sensors have independent failure modes. The model cannot derive queue drain from a silent link.

## Ingress reboot and rearming

Run `python3 -m benchmarks.prp_recovery_grid` and `python3 -m unittest tests.test_prp_ingress_recovery -v`. The [driver](../benchmarks/prp_recovery_grid.py) uses only in-memory state. The [tests](../tests/test_prp_ingress_recovery.py) include an unsafe reset-to-zero control that accepts a previously retired permit.

The model records the highest installed or retired generation before returning a slot or receipt. A trigger consumes volatile state. Restart invalidates the old object and clears its armed slot. It preserves the local floor, or isolates the ingress on loss. Provisioning a new object with the same identity and an empty floor is unsafe. A first delivery after reboot can still be valid if no higher floor or fence excludes it. Keep that reservation.

Restoring protection requires a fresh recovery base, a matching fence and an external primary-only observation. The observation must exclude a delayed switch and confirm backup feasibility throughout reinstallation. A fresh bootstrap is insufficient. This deliberately restrictive model cannot restore protection after the base has advanced without further reconciliation.

### Two reproducible checks

- **Admission.** Two private primary paths share a common potential backup. All six directed links have capacity 100. Demand rates independently range from 10 to 100 in steps of 10. Background on the final backup edge ranges from 0 to 80 in steps of 20. Both arrival orders are tested. The oracle adds a rate exactly when the new sum fits. Each attempt is followed by recovery of the authoritative image. Across 1000 cases, 950 requests fit and 1050 were refused. All 2000 recovered totals matched the oracle.
- **Ordering.** Start with an installed permit, then permute six events. The coordinator recovers before the ingress fence and the first attempt precedes the retry. The other events are ingress reboot and permit replay. Of 180 orders, 108 allow one trigger before both the fence and the reboot. The remaining 72 allow none. All 180 replays and 252 of 360 trigger attempts are rejected. Both reservations remain charged throughout. The 108/180 ratio describes this finite enumeration, not an availability estimate.

## Cost and boundaries

The trigger performs one lookup in a prebuilt set of primary directed edges, clears the slot and returns an existing tuple. Expected lookup work is constant for bounded-size node identifiers under ordinary hashing. It performs zero graph searches, zero witness accesses and zero coordinator round trips. Failure detection, scheduling, packet restoration and physical convergence time are not measured. Setup and replay are intentionally expensive. Each pair carries a full snapshot and the model hashes the whole journal image.

Use one externally fenced writer, a trusted ingress per flow and an independent, non-rollback witness per domain. The caller retains staged and authoritative journal images separately. The model assumes atomic witness replacement and an intact ingress floor. Its mutable Python objects are not durable storage or authentication. The caller must isolate a failed ingress until it has recovered its floor or installed a new fence. A lost witness and a lost journal together cannot be reconciled here.

The profile assumes a fixed feasible backup for the modeled primary failure. It does not cover simultaneous backup failure, compromised observers, forged permits, variable traffic outside declared bounds, or loss of the external fencing service. Failed operations may stop the writer conservatively. Availability during reconciliation remains open.

## Questions for independent review

1. Which available admission or state synchronization mechanism can supply an authoritative non-rollback reference under writer failover?
2. Under what forwarding assumptions can OLD_QUIESCENT remain valid across retirement and delayed activation?
3. Can a deployment avoid retaining a reservation for a disconnected ingress without independent evidence that its trigger authority has expired?
