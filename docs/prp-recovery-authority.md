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

## Cost and boundaries

The trigger performs one lookup in a prebuilt set of primary directed edges, clears the slot and returns an existing tuple. Expected lookup work is constant for bounded-size node identifiers under ordinary hashing. It performs zero graph searches, zero witness accesses and zero coordinator round trips. Failure detection, scheduling, packet restoration and physical convergence time are not measured. Setup and replay are intentionally expensive. Each pair carries a full snapshot and the model hashes the whole journal image.

Use one externally fenced writer, a trusted ingress per flow and an independent, non-rollback witness per domain. The caller retains staged and authoritative journal images separately. The model assumes atomic witness replacement and an intact ingress floor. Its mutable Python objects are not durable storage or authentication. The caller must isolate a failed ingress until it has recovered its floor or installed a new fence. A lost witness and a lost journal together cannot be reconciled here.

The profile assumes a fixed feasible backup for the modeled primary failure. It does not cover simultaneous backup failure, compromised observers, forged permits, variable traffic outside declared bounds, or loss of the external fencing service. Failed operations may stop the writer conservatively. Availability during reconciliation remains open.

## Questions for independent review

1. Which available admission or state synchronization mechanism can supply an authoritative non-rollback reference under writer failover?
2. Under what forwarding assumptions can OLD_QUIESCENT remain valid across retirement and delayed activation?
3. Can a deployment avoid retaining a reservation for a disconnected ingress without independent evidence that its trigger authority has expired?
