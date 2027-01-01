# Failure recovery: PRP compared with FRR

How long is traffic interrupted when a link fails? This tests hypothesis H4 of the [PRP-09 candidate](../draft/draft-kapiyoldas-prp-09.txt): that routing within and between domains in one implementation shortens recovery after exit loss.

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
| Source build, 50 ms | 178 | 177 | 128 | 127 |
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

## Reading

The earlier observation that PRP recovered in 12 ms against 126 ms was real for the packaged software and says little about protocol design. With the waits removed, separate protocols were faster after carrier loss and close behind PRP after silent loss. ADD-PATH mattered with the waits in place and made no difference without them.

The remaining IS-IS delay after an internal failure has not been investigated. PRP was not tuned, and its code has not been examined for comparable waits.

## Limits

One five router topology, one destination prefix, no load. Route withdrawal, restart and combined failures are not covered. Probes and routers share a two core host. The patched build disables a wait that exists to batch work; nothing here measures the cost of removing it with many routes, so it is not a recommendation for operation.

## Reproduction

Run as root on a disposable Linux host with FRR installed.

```sh
mkdir traces && python3 -m benchmarks.exit_lab traces 10
LAB_EVENT=silent-exit python3 -m benchmarks.exit_lab traces2 5 prp,ospfd-addpath,isisd-addpath
```

For the patched build set `FRR_DIR` to its daemon directory, `LAB_BGP_HOLD_MS=0` and `LAB_ZEBRA_WQ_MS=0`. Each output directory has to exist and be empty.
