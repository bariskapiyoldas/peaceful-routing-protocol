# Capacity reuse after coordinator handover

**Internet Engineering Task Force** (IETF) · [Datatracker, revision 02](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/02/) · [RFCXML](../draft/draft-kapiyoldas-teas-recovery-capacity-02.xml) · [Reservation experiment](../draft/README.md#recovery-capacity-review)

**Author of the individual Internet-Draft** — Barış Kapıyoldaş  
**Intended category in the document** — Informational

This page records implementation experiments conducted after revision 02. The experiments ask what a successor needs to know before it can reduce a capacity claim. The test messages are private to the lab. The draft defines no new wire protocol.

## What can change between two reports?

Suppose a predecessor can still install one allocation at East. West has already promised to accept commands only from the successor. The successor has 2,500,000 bytes available per sliding millisecond. Either the pending allocation or a new request needs 1,500,000 bytes. Counting both would exceed the budget by 500,000 bytes.

The [model and UDP lab](../verification/teas_cut.py) use four events. West and East each accept the successor generation and return their local state. An old install arrives at East. The successor makes one decision. Each promise and its report form one event, so report transport delay is outside this enumeration. The [tests](../tests/test_teas_cut.py) exercise all 24 permutations in the model and again with two fresh processes and two private SQLite files per permutation.

| Rule | Orders with overcommit | Interpretation |
| --- | ---: | --- |
| Wait for both promises and account for pending work | 0 of 24 | Five admissions and 19 deferrals in both the model and UDP runs |
| Treat missing reports as zero | 8 of 24 | Model control. An old command can still take effect at an unreported ingress. |
| Wait for both reports but ignore accepted work | 3 of 24 | Model control. Fencing cannot cancel a previously accepted installation. |

These are counts of event orders, with no probability distribution. Overcommit means both allocations can take effect under the test assumptions. No link throughput was measured.

**Counterexample.** West promises first. The successor tries to admit before receiving East's report. East then accepts the old installation and finally promises the new generation. Treating silence as a zero claim permits both allocations. Waiting for East exposes the pending installation.

## Delayed and missing reports

A local promise can take effect before the successor learns about it. The [second model](../verification/teas_delay.py) separates each promise from its report delivery. Six events have 720 permutations. Requiring each delivery to follow its own promise leaves 180 orders. Each loss experiment suppresses the designated delivery at its original position. Several orders can therefore produce the same observations.

| Suppressed reports | Admissions with both checks | Overcommit with both checks | Overcommit if silence counts as zero | Overcommit if pending work is ignored |
| --- | ---: | ---: | ---: | ---: |
| None | 26 | 0 | 45 | 10 |
| West | 0 | 0 | 45 | 0 |
| East | 0 | 0 | 60 | 0 |
| Both | 0 | 0 | 60 | 0 |

For example, West promises and its report arrives. East accepts the old command and then promises. Its report arrives after the decision. Both promises are already effective, but the successor cannot see the accepted work at East. Acting on West’s report alone would exceed the budget.

The [tests](../tests/test_teas_delay.py) compare each decision with the order of the events. In this workload the successor can admit only after receiving both reports and only if East fenced the old command before it arrived. Losing either report prevents all admissions at the single decision point. The model has no retry, timeout or second decision. These counts describe a safety and availability trade-off within this model. They do not estimate loss probabilities or recovery times. The six-event experiment runs in memory, separately from the four-event UDP experiment.

## Can the successor admit after a report goes missing?

The [bounded retry experiment](../verification/teas_retry.py) extends the six-event model. The successor considers one demand for up to three rounds. After a timeout or missing reply, it discards the partial set and asks both ingresses again. It never combines a West report from one round with an East report from another. A conflicting report stops the attempt for reconciliation. A complete set showing insufficient capacity ends the attempt with a deferral.

The first round follows the event order above. Later rounds begin after all six events, including any late installation. A repeat promise returns the stored state for the same writer and generation. Each round has four delivery patterns, covering neither, either or both reports lost. The 180 orders and 64 patterns per order give 11,520 combinations.

| First decision to admit | Combinations | Overcommit |
| --- | ---: | ---: |
| Round 1 | 416 | 0 |
| Round 2 | 1,816 | 0 |
| Round 3 | 1,362 | 0 |
| Still deferred | 7,926 | 0 |

The 416 first-round admissions are the 26 original admissions repeated across 16 possible continuations. Retries allowed 3,178 additional admissions. Of the 7,926 deferrals, 3,840 had a prior installation and 4,086 lacked a complete timely report set despite sufficient capacity. The enumeration includes unused continuations after a terminal decision. Counts describe event combinations and cannot predict operational success rates.

The [loopback tests](../tests/test_teas_retry.py) isolate East from the successor for one round. After connectivity returns, the successor admits on the second round if East accepted no old installation. If the predecessor installed during isolation, the successor defers. A separate experiment restarts East after losing its reply. The persisted state leads to the same two outcomes. Late replies with older request identifiers are discarded within the original socket deadline.

These results assume fixed membership, one decision, one outstanding request per socket, and a stable writer throughout the decision. A visible change of writer requires reconciliation. A change after the last report still requires fencing at commit time. The experiment makes no reservation on a live router and specifies no production retry timer or protocol extension.

## Faults outside the enumeration

- **Selective loss.** East discards successor datagrams while continuing to handle the prior writer. The successor times out and defers. When communication resumes, East reports the accepted command and rejects later commands from the predecessor.
- **Rival coordinators.** The two ingresses promise the same generation to different writers. The test requires reconciliation. No election or automatic partition recovery is assumed.
- **Restart.** The client discards an installation reply. The test kills and restarts the ingress process. Its next report retains the pending installation. A separate test checks that a generation promise survives a restart.
- **Conflicting reports.** Repeated identical reports cannot replace an absent member. Contradictory, incomplete or mismatched reports cannot authorize a reduction.

All traffic uses IPv4 loopback on one host. Writers are test clients with fixed identities. Fault injection drops messages in the receiving application. These checks do not demonstrate distributed consensus, secure identity, hardware persistence or multi-host availability.

## What if an ingress is wrong?

The draft states that it does not protect against a compromised ingress. [This model](../verification/teas_false_report.py) measures how far a check at the shared resource helps. It adds to the two-ingress case a faulty East and an event in which an accepted installation starts to carry traffic. It enumerates 60 event orders. The budget is again 2,500,000 bytes and each allocation 1,500,000.

| East | Trust both reports | Also watch traffic at the resource | Assume one report may be wrong |
| --- | ---: | ---: | ---: |
| Correct | 0 of 9 admissions overcommit | 0 of 9 | no admissions |
| Reports no pending work | 11 of 20 | 3 of 12 | no admissions |
| Accepts the old command after its promise | 9 of 9 | 5 of 5 | no admissions |

The observer is idealized: it sees any traffic already being carried, without delay. In every case it misses, the installation had been accepted but carried nothing when the successor decided. Observing the resource therefore cannot replace an ingress that fences and reports correctly.

Planning for one wrong report means charging that ingress its largest possible allocation, which assumes an enforced per-ingress limit. Here that leaves too little room for the new request, so the successor never admits. Tolerating the fault costs that much reserved capacity. The [tests](../tests/test_teas_false_report.py) check the counts. They are event orders, not probabilities, and no router was tested.

## What does a packet count establish?

The [socket experiment](../verification/teas_queue.py) uses old and new UDP sockets. The sender offers old traffic first. The application reads the new packet, peeks at the old socket without consuming its first datagram, then reads the old socket. Each expected old sequence accounts for 1,000 payload bytes.

| Input | Old reads after new delivery | Unique old sequences | Unconfirmed bytes |
| --- | ---: | ---: | ---: |
| All 16 sequences | 16 | 16 | 0 |
| Withhold sequence 3 | 15 | 15 | 1,000 |
| Withhold 3 and repeat 4 | 16 | 15 | 1,000 |

The last run deliberately violates the no-duplication assumption. It illustrates how equal counts can conceal a missing sequence. Unconfirmed bytes may have been lost. These are receive socket observations, not evidence about a physical output queue or a bound on future arrivals.

## Telemetry and scope

The [offline reader](../verification/teas_telemetry.py) accepts a narrow subset of [NETCONF](https://www.rfc-editor.org/rfc/rfc6241.html) replies with [ietf-interfaces](https://www.rfc-editor.org/rfc/rfc8343.html) counters. The [fixtures](../tests/test_teas_telemetry.py) use synthetic replies with UTC timestamps at whole-second precision. A changed discontinuity time invalidates the delta even if the counter increased. The collector must establish the device identity, ordering and absence of hidden wraps. A zero delta alone never releases a reservation.

## Reproduce

Run from the repository root with Python 3.12 on Linux. These experiments use the standard library, temporary files and unprivileged loopback sockets.

```sh
python3 -m unittest discover -s tests -p 'test_teas*.py' -v
python3 -m verification.teas_cut
python3 -m verification.teas_delay
python3 -m verification.teas_retry
python3 -m verification.teas_false_report
python3 -m verification.teas_queue
python3 draft/check_examples.py
```

## TEAS review request

On 31 December 2026, Barış Kapıyoldaş sent a request for technical feedback on revision -02 to the TEAS mailing list. The request asked whether existing PCEP, NETCONF or YANG mechanisms can support the proposed evidence requirements, which failure cases are missing, and whether TEAS is an appropriate venue for an Informational RFC. The author did not request working group adoption.

[TEAS list archive](https://mailarchive.ietf.org/arch/browse/teas/) · [Draft history](https://datatracker.ietf.org/doc/draft-kapiyoldas-teas-recovery-capacity/history/)

## Questions for reviewers

1. Can an implementation identify an installation accepted before a generation change but still pending in hardware? Which report fields distinguish it from a completed operation?
2. Can an operator identify the same traffic at injection and at the protected entrance across classifier changes, encapsulation and counter discontinuities?
3. Which assumptions fail when the resource of interest is the output scheduler instead of the queue entrance? What service or residence-time bound would make a release defensible?

A useful independent report would include the draft section, device and software versions, membership, command order, observation point, accounting units, uncertainty, observed decision and any counterexample. Redact credentials and operational identifiers. No independent validation is claimed here.
