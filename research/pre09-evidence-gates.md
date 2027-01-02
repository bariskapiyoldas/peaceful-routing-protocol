# PRP-09 evidence gates and reviewer answer register

This document distinguishes **answered in writing**, **demonstrated by simulation**, **measured on live routing stacks**, and **independently reproduced**. Passing a document review is not evidence of operational performance.

| Reviewer concern | Existing answer | Missing decisive evidence | Gate |
|---|---|---|---|
| Application and utility | Single indivisible flow across two paths, with changing background load | Compare against fixed IGP and ingress policy with identical traffic and installation delay | OPEN |
| New protocol vs evolution | No exclusive requirement for a new wire protocol identified | Live OSPF+BGP and IS-IS+BGP with identical allowed exits and failure schedule | OPEN |
| Claimed convergence benefit | PRP simulation has counterexamples and mixed results | Paired live measurements with detection and FIB times, censoring, and uncertainty | OPEN |
| Loop mitigation | Ordered FIB simulation exists | Compare with RFC 6976 ordering and deployed loop-mitigation options | OPEN |
| Security/policy | Architectural discussion and experimental implementation | Forbidden-export probes, trust/key distribution, replay/restart and fail-closed behavior | OPEN |
| Interoperability | Go test-vector verification | Independent peer exchanging actual messages with error-path tests | OPEN |
| Deployment practicality | Lab scope, no production proposal | Shadow mode, rollback, resource and topology scale evidence | OPEN |

## Falsifiable decision

If a conventional stack plus an ingress controller matches PRP within measurement uncertainty, the result supports the *policy*, not a new distributed protocol. A new wire protocol requires a measurable, independently reproducible benefit unavailable through existing mechanisms, with no policy regression. Do not use subjective composite scores to hide loss, loops or forbidden exports.

## Execution order

1. Run the isolated namespace smoke test from `research/pre09_trial_runner.py` on a disposable Linux host. This checks only namespace isolation and packet probe plumbing.
2. Implement and verify actual FRR configurations and session state; capture exact versions and routing tables.
3. Implement matched fault injector, probe collection and policy-export assertions.
4. Populate evidence records with raw logs and run the validator. Publish failures and censored observations.
5. Perform independent peer and topology-scale trials; review all gates before editing -09.

## Reviewer correspondence rule

Do not claim the reviewer accepted or endorsed PRP. The final response should state that existing protocols may suffice, identify the unresolved architectural advantage and include reproducible negative results. No Datatracker upload or completion email until evidence review.
