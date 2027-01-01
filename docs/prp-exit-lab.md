# Failure recovery: PRP compared with FRR

How long is traffic interrupted when a link fails? This tests hypothesis H4 of the [published PRP-09 draft](../draft/draft-kapiyoldas-prp-09.txt): that routing within and between domains in one implementation shortens recovery after exit loss.

**H4 is not supported.** PRP recovered faster than FRR as distributed, but most of that difference came from two internal waits in FRR.

## Method

The [harness](../benchmarks/exit_lab.py) builds five Linux network namespaces. Routers 1, 2 and 3 form one domain. Router 2 reaches the destination through a peer, router 3 through a provider. Router 1 sends a UDP probe every 5 ms. Each trial starts after the arm has converged. PRP is compared with FRR 8.4.4 running OSPF or IS-IS with BGP.

| Event | What happens |
| --- | --- |
| exit-link | Router 2 loses carrier on its exit |
| silent-exit | The same link drops all packets with carrier up. PRP uses its 200 ms dead interval, BGP uses BFD at 50 ms times 4 |
| internal-link | Router 1 loses carrier on the link to router 2. The trial waits 35 s first, so that IGP rate limits have expired |

ADD-PATH ([RFC 7911](https://www.rfc-editor.org/rfc/rfc7911.html)) is an existing mechanism that lets router 2 hold the other exit in advance.

For diagnosis FRR was also built from source with a [small patch](../benchmarks/frr-8.4.4-lab.patch) that makes the BGP process queue hold configurable. It is fixed at 50 ms in FRR 8.4.4. The zebra work queue hold, 10 ms by default, is an ordinary configuration command.

## Results

Median time in milliseconds to continuous delivery. Exit-link data: [distribution packages](../results/prp-exit-lab.csv), [waits varied](../results/prp-exit-timers.csv). Other events: [data](../results/prp-exit-events.csv).

### exit-link, ten trials (source build with 50 ms: five)

| FRR setting | OSPF | IS-IS | OSPF, ADD-PATH | IS-IS, ADD-PATH |
| --- | ---: | ---: | ---: | ---: |
| Distribution package | 177 | 177 | 126 | 127 |
| Source build, 50 ms | 177 | 178 | 127 | 126 |
| BGP wait 0 | 27 | 27 | 28 | 27 |
| BGP and zebra waits 0 | 7 | 6 | 7 | 7 |

PRP: 12.

### silent-exit, five trials

| | OSPF, ADD-PATH | IS-IS, ADD-PATH |
| --- | ---: | ---: |
| Distribution package | 297 | 300 |
| BGP and zebra waits 0 | 184 | 182 |

PRP: 175.

### internal-link, three trials

| | OSPF, ADD-PATH | IS-IS, ADD-PATH |
| --- | ---: | ---: |
| Distribution package | 74 | 189 |
| BGP and zebra waits 0 | 4 | 124 |

PRP: 4. Probes lost were at most one for PRP and OSPF without the waits.

## Measurement audit

The [summary](../results/prp-exit-summary.csv) reports 200 original trials in 28 groups, including a separate PRP control in the timer series. Recompute with `python3 -m benchmarks.exit_summary`. The source-build row above uses medians from the archived rows rounded to the nearest millisecond. The 126–127 ms carrier-loss comparison uses packaged FRR with ADD-PATH enabled. The two corresponding diagnostic medians are 7.019 and 6.551 ms. Across all four diagnostic configurations they span 5.8095–7.019 ms.

Recovery starts immediately before issuing the failure command. Its endpoint is the send timestamp of the first probe in the final uninterrupted sequence observed on the expected interface. The last attempt is excluded to avoid a shutdown race. For internal-link loss the final ingress to router 4 remains unchanged. A probe can still arrive on that interface before the command has completed. Thus a 4 ms observation does not establish a 4 ms control-plane response. Silent loss uses several sequential filter changes. The 5 ms nominal spacing, injection time and run-to-run variation matter when comparing small differences.

The historical lost column includes any failed local send attempts. The updated harness records errno in each sender trace and reports local_send_errors separately as a subset of missing attempts. The original files remain unchanged. Subtracting this subset still cannot distinguish a network drop from a receiver-side drop.

### Separate replication with sender diagnostics

The [Linux run](https://github.com/bariskapiyoldas/peaceful-routing-protocol/actions/runs/53181048455) used FRR 8.4.4-1.1ubuntu6.8 and three repetitions per mode. These [15 additional trials](../results/prp-exit-probes.csv) cover carrier loss only. They are excluded from the 200-trial summary.

| Mode | Median recovery (ms) | Missing attempts, total | Local send errors within missing attempts |
| --- | ---: | ---: | ---: |
| PRP | 5.247 | 0 | 0 |
| OSPF + BGP | 175.177 | 101 | 29 |
| IS-IS + BGP | 174.514 | 99 | 30 |
| OSPF + BGP with ADD-PATH | 126.143 | 72 | 0 |
| IS-IS + BGP with ADD-PATH | 124.342 | 71 | 0 |

In the six trials without ADD-PATH, 59 of the 200 missing attempts failed locally at the sender. This distinction cannot be recovered from the older summary rows. In the PRP trials every observed probe arrived. The recovery metric still records time until continuous delivery via the alternate interface. The median differs from the earlier 12 ms observation. The host and measurement conditions differ, and the sampling interval is of similar magnitude to the new median. No protocol speedup follows from this comparison.

## Route withdrawal

The preferred exit stops announcing the prefix while its links and BGP session stay up. It was run alone, 75 ms after an internal link failure, and 75 ms before one. Times are counted from the first of the two actions. [Data](../results/prp-exit-withdrawal.csv): median recovery in milliseconds, FRR as distributed, with ADD-PATH.

| Events | Trials | PRP | OSPF | IS-IS |
| --- | --- | ---: | ---: | ---: |
| Withdrawal alone | 5 (PRP 4) | 10 | 242 | 239 |
| Internal failure, then withdrawal | 3 | 83 | 312 | 313 |
| Withdrawal, then internal failure | 3 | 12 | 240 | 265 |

With both FRR waits removed, three trials of withdrawal alone took a median of 129 ms with OSPF and with IS-IS. Most of the difference therefore remains, and its cause has not been investigated.

These figures do not compare like with like, and no protocol advantage should be read from them.

- The triggers differ. FRR is changed through vtysh, which took about 28 ms inside the measured interval. PRP is changed through a laboratory hook (`benchmarks/exit_withdrawal.py`) that sends the new table at once, without a configuration path.
- FRR applies an outbound route map and a soft reconfiguration. The hook only filters one prefix from the export.
- Where an internal link also failed, most missing probes were local send errors at the sender.
- The withdrawal-alone run stopped at a time limit after 14 of 15 trials.

The first attempt at the two combined cases waited only 3 s after startup, and failed or took about 900 ms because OSPF and IS-IS were still limiting their own updates. The harness now waits 35 s, as it does for the internal-link event; those attempts are not in the data.

## Reading

The earlier observation that PRP recovered in 12 ms against 126 ms was real for the packaged software and says little about protocol design. With the waits removed, separate protocols were faster after carrier loss and close behind PRP after silent loss. ADD-PATH mattered with the waits in place and made no difference without them.

The remaining IS-IS delay after an internal failure has not been investigated. PRP was not tuned, and its code has not been examined for comparable waits.

## Limits

One five router topology, one destination prefix, no load. Restart, update bursts and combined silent failures are not covered. Probes and routers share a two core host. The patched build disables a wait that exists to batch work; nothing here measures the cost of removing it with many routes, so it is not a recommendation for operation.

## Reproduction

Run as root on a disposable Linux host with FRR installed.

```sh
mkdir traces traces2 && python3 -m benchmarks.exit_lab traces 10
LAB_EVENT=silent-exit python3 -m benchmarks.exit_lab traces2 5 prp,ospfd-addpath,isisd-addpath
mkdir traces3 && LAB_EVENT=withdraw python3 -m benchmarks.exit_lab traces3 5 prp,ospfd-addpath,isisd-addpath
```

The other withdrawal events are `internal-first` and `withdraw-first`. For the patched build set `FRR_DIR` to its daemon directory, `LAB_BGP_HOLD_MS=0` and `LAB_ZEBRA_WQ_MS=0`. Each output directory has to exist and be empty.
