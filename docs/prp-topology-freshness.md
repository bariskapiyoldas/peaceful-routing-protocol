# Bounded topology and metric freshness

> This model studies the age of measurements. Its scope differs from the [two-path study](prp-architecture.md), which holds delays and loss fixed.

The [reference model](../src/prp_freshness.py) is a new experimental profile,
separate from the historical synchronous HELLO and link-state simulations.
It specifies two independent time mechanisms. Neither changes the reservation
ledger or grants a forwarding transition.

## Local adjacency

Assume one configured direct circuit per peer and externally authenticated
circuit-bound delivery. Each router uses a local monotonic counter, not the
shared time used for metric timestamps. A challenge contains the domain,
requester, intended peer, externally fenced positive requester incarnation,
and positive non-wrapping serial. The recipient echoes the entire challenge
on the configured authenticated association only after checking the requester,
domain and intended recipient. This does not authenticate a packet by itself.

The requester permits one outstanding challenge per peer. It records the
deadline as local issue time plus the configured hold interval. It retransmits
the same challenge before expiry without changing the deadline. A valid echo
from the intended peer consumes the challenge and establishes local usability
only until the original deadline. An expired or duplicate echo cannot extend
liveness. An external link-down indication clears both the outstanding
challenge and usability. A fresh probe and echo are needed to restore it.
The requester must obtain a new externally fenced incarnation after restart
and before serial exhaustion. No old challenge identifiers may be reused.

This proves a recent round trip under authenticated direct delivery, not the
instantaneous status of the circuit. A one-way failure prevents further
successful round trips. A failure immediately after a successful round trip
may remain undetected until the deadline. Each endpoint independently tests
its own association. A full adjacency database synchronization FSM, circuit
multiplexing, cryptographic peer authentication and on-wire encoding are
outside this profile.

## Origin timestamp, measured-time and loss of clock assurance

A full snapshot contains the domain, origin, incarnation, sequence,
issuance timestamp and complete set of directed outgoing links with their
metrics and original measurement timestamps. The model supports configured
members only and at most one link in each direction between two members.
All topology fields must be authenticated as originating at that member.
A receiving neighbor's identity alone is not sufficient origin provenance
for relayed records. An empty list withdraws all links from that origin.
A higher (incarnation, sequence) replaces the previous snapshot. Links are sorted by ascending target identity. Use positive unsigned 64-bit incarnations, positive sequence values through 2147483647 and unsigned 64-bit timestamps. Versions
never wrap. A same-version conflict removes the origin from consideration
until a higher fenced incarnation is received. A newer but expired snapshot
invalidates its predecessor without becoming usable.

Use a configured common time scale and tick unit (the experiments use
abstract integer ticks). Assume independently established absolute clock error
of at most E ticks for both the timestamping clock and the consuming clock.
Let S be the original timestamp, R the receiver's current time, and L the
maximum allowable age. The true elapsed age is at most R - S + 2E. Therefore
the eligibility rule is

```
-2E <= R - S  and  R - S + 2E < L
```

The lower bound rejects impossible future timestamps. The strict upper
bound ensures the true age is strictly less than L if the stated absolute
error guarantee holds. It is the least restrictive universal upper-bound
test based only on these two times and the common error bound. With no
additional time information, there is a possible execution at the upper
bound. A timestamp at the boundary must be rejected. The worst-case
underestimate and overestimate of true age are each 2E. Even a newly
issued record can be rejected if L is too small relative to E.
For guaranteed acceptance at a given nonnegative actual age A independent
of clock offsets, A + 4E < L is sufficient.

Apply this calculation to issuance and to each original metric measurement
independently. Origin refresh or relay must never replace the timestamp of
an old measurement with a newer time. Exclude links with expired metrics,
even if their enclosing snapshot is current. A local origin includes only
links with an available adjacency and current original measurement, omitting
stale measurements so withdrawals are not blocked. A receiver uses only
reciprocal eligible advertisements; its own outgoing and incoming links
must also have current local round-trip evidence and its current incarnation.
Route selection uses the existing multi-metric selector on that filtered graph.
No route can be selected if local clock assurance is unavailable.

The caller advances both logical clocks to their current values before using
the model. A detected clock rollback or loss of the trusted error bound
invalidates usable snapshots. Retain the highest seen version and require
newer evidence after synchronization returns. The version floor, any conflict
state and local incarnation must be retained across restarts or independently
reestablished under trusted synchronization. The receiver does not actually
implement durable floors. An authenticated timestamp alone does not establish
an accurate clock. The profile does not implement clock synchronization,
leap handling, timestamp encoding or an origin authentication algorithm.

## Reproducible finite experiment

```sh
python3 -m benchmarks.prp_freshness
python3 -m unittest tests.test_prp_freshness -v
```

Use lifetime 12 ticks and enumerate error bounds 0, 1, and 2, every integer
pair of actual clock offsets in each bound, and first-delivery delays 0
through 24 ticks. This produces 875 cases. Every accepted case must have
true age less than 12.

| Result | Count |
| --- | ---: |
| Truly fresh at first delivery | 420 |
| Truly expired at first delivery | 455 |
| Fresh records accepted by the bounded rule | 302 |
| Fresh records conservatively refused | 118 |
| Expired records accepted by the bounded rule | 0 |
| Expired records accepted by naive timestamp difference | 24 |
| Expired records accepted by a first-reception-age control | 455 |

The last two rows describe deliberately simplified controls, not OSPF or
IS-IS. The experiment is a deterministic integer grid, not a probability
estimate or a router timing measurement. Other regressions cover lost
echoes, one-way loss, wrong peer/domain/incarnation, link-down, duplicate
and delayed first delivery, withdrawals, equal-version conflict, loss of
clock assurance, stale measurements inside a newer record, and rejection
of local topology from a previous incarnation. Expiring topology must not
release capacity. The admission regression checks that a 50-unit rival
cannot use a 100-unit target that still has a 60-unit reservation.

## Prior art and remaining gaps

[OSPFv2, RFC 2328 Sections 12.1.1 and 14](https://www.rfc-editor.org/rfc/rfc2328.html#section-14)
ages LSAs both in storage and during flooding, and excludes MaxAge from
routing. The comparison here is only against the repository's simpler
historical reception-age model. [RFC 5303](https://www.rfc-editor.org/rfc/rfc5303.html)
addresses three-way IS-IS adjacency confirmation. The PRP challenge is a
bounded recent-round-trip model, not a claim of a novel handshake.
[Network Time Security, RFC 8915 Section 8.6](https://www.rfc-editor.org/rfc/rfc8915.html#section-8.6)
discusses asymmetric timing attacks. Authentication does not guarantee a
clock error bound, and synchronized-clock failure is an explicit operating
condition. These dependencies require independent technical review.
The recovery profile continues to hold capacity across topology expiry,
unreachable peers and lost clock assurance. The time-based routing filter
does not establish physical drain, forwarding truth, path-loop freedom or
safe switching between differing topology views.
