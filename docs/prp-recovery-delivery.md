# Bounded recovery-record collection

This experiment connects the version 1 authenticated record codec to an
in-memory, single-writer collector. It does not define a transport.

## State and invariant

A collector holds one authoritative journal reference, flow generation,
primary and target path, barrier, and selected outcome. It caches one RETIRE
request plus at most three incoming authenticated records. The record-size
bound is 4096 octets, so these four cached frame bodies and tags cannot exceed
16,384 octets (excluding language and object overhead). Under the current
grammar the exact maximum record length is 2446 octets: 72 header octets,
four 65-octet identifiers, two paths of 1041 octets each, and 32 tag octets.
A valid record can therefore exceed a 1500-octet MTU. The transport would need
to support complete record delivery at the selected size. This is not an
assumption of single-datagram transport.

The request budget is a local explicit count rather than a wall-clock timer.
A retransmission uses exactly the original authenticated bytes. Receipt loss
can cause a repeated retirement, which only advances or retains a generation
floor and removes the trigger. Each authenticated source contributes at
most one matching record. Duplicates are ignored, wrong-context records are
rejected, and there is no replacement of accepted evidence by a different
record.

An independent assurance service must establish a valid cut after retirement.
This cut can begin before the writer receives the receipt. The wire collector
does not establish the cut or extend it through retransmission. In particular,
a positive barrier value authenticates an identifier, not the existence of a
valid observation. The external allocator must never reuse a barrier for a
different cut within the same authoritative reference. The model relies on
that allocator; a production implementation must specify its durability
and observer invalidation mechanism. On an unrelated journal mutation, loss
of the cut, or a writer change, abandon the batch and reconcile.

**Safety argument.** At initialization both reservations have already been
charged. Every request, duplicate request, receipt or observation modifies
at most the ingress slot or the volatile collector. Neither object can
subtract a charge. A retirement only disables future local repair, while
the previous forwarding path can still carry traffic. The sole operation
that changes charges is successful completion, which revalidates the
authoritative reference, all three required messages, and invokes the
existing release contract under the assumed stable independent cut. If
publication has started and the result is uncertain, the collector is
closed and recovery uses the journal and witness. Consequently loss,
duplication, reordering, and budget exhaustion cannot by themselves
authorize capacity reuse. This argument assumes serialized events, truthful
observers, protected floors and an authoritative non-rollback witness.

## Reproducible experiment

From the repository root:

```sh
python3 -m benchmarks.prp_recovery_delivery
python3 -m unittest tests.test_prp_recovery_delivery -v
```

Each case starts with a 60-unit flow on two charged paths, a potentially
competing 50-unit flow, and shared target capacity of 100 units. The 192
cases combine two outcomes (move or keep primary), 16 subsets of losses
in the first round (request, receipt, two observations) and all six orders
of the three responses. The following rounds deliver all attempted records.
The fixture's external oracle supplies observations only after retirement
and under a modeled stable forwarding state. It uses no physical traffic.
The collector receives identical duplicates of each delivered response.

| Result | Count |
| --- | ---: |
| Completed in first round | 12 |
| Completed in second round | 180 |
| Completed in third round | 0 |
| Attempted records, including lost records | 1128 |
| Attempted record octets, excluding injected duplicates and transport overhead | 157644 |
| Duplicate deliveries checked | 648 |
| Violations of the modeled capacity bound | 0 |

The example RETIRE is 140 octets and its three response records total
419 octets. Permanent loss of any required item, loss of the observation
interval, stale barriers, corruption, unrelated journal mutation and writer
recovery have separate regressions. Missing observations prevent completion
even after the retry budget is exhausted. An exact retry returns the same
receipt, and completion is one-shot.

## Local repair work

In the model installation computes the primary directed-edge set and stores
the target path. A trigger performs a liveness check, one expected constant
time hash-set membership test and clears the slot while returning the
already computed tuple by reference. No journal check, graph expansion,
sorting or authenticated message is required on the trigger path. Tests with
2, 4, 8 and 15 primary hops make calls to path expansion and journal checks
fail if invoked during the trigger. Storage and preparation increase with
path length. This is a model-level operation-count result; failure detection,
packet processing, forwarding-table update, concurrency, worst-case hashing
and actual wall-clock convergence are outside the result.

## Remaining work

A bounded collector is not reliable transport. The profile still lacks a
transport binding, peer setup, key rotation, observer request/retry protocol,
distributed durable barrier allocation, production flow control and
denial-of-service limits. The finite grid does not guarantee liveness in
the presence of arbitrary loss. It checks safety under the stated assumptions
and progress only under the stated transient-loss schedule.
