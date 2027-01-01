# Exit loss: PRP compared with FRR

How long is traffic interrupted when the link to the preferred exit fails? This is a first measurement for hypothesis H4 of the [PRP-09 candidate](../draft/draft-kapiyoldas-prp-09.txt).

## Method

The [harness](../benchmarks/exit_lab.py) builds five Linux network namespaces. Routers 1, 2 and 3 form one domain. Router 2 reaches the destination through a peer, router 3 through a provider. Router 1 sends a UDP probe every 5 ms. The link from router 2 to its exit is set down, so all arms detect the loss from the interface. Each trial starts after the arm has converged, and router 2's BGP paths are checked first. Ten trials per arm, in rotating order.

| Arm | Routing |
| --- | --- |
| prp | PRP inside and between domains |
| ospfd, isisd | FRR OSPF or IS-IS with BGP |
| ospfd-addpath, isisd-addpath | The same, with iBGP ADD-PATH ([RFC 7911](https://www.rfc-editor.org/rfc/rfc7911.html)) so router 2 holds the other exit in advance |

## Results

Medians of ten trials, with the range of the recovery time ([data](../results/prp-exit-lab.csv)). "Route change" is when the kernel route at routers 1, 2 and 3 first changed after the command that set the link down began.

| Arm | Recovery (range), ms | Probes lost | Route change at 1 / 2 / 3, ms |
| --- | ---: | ---: | ---: |
| prp | 12.2 (10.6 to 14.0) | 1 | 7.6 / 7.3 / 8.5 |
| ospfd | 177.3 (175.4 to 178.4) | 33 | 124 / 175 / 124 |
| isisd | 177.0 (174.0 to 178.7) | 33 | 124 / 174 / 124 |
| ospfd-addpath | 125.8 (124.3 to 129.1) | 23.5 | 124 / 74 / 124 |
| isisd-addpath | 126.6 (124.1 to 129.2) | 23 | 124 / 74 / 124 |

## Reading

ADD-PATH, an existing mechanism, removed about 50 ms. The rest remains. Router 2 holds the alternative, but traffic is not delivered until router 3 has also changed its route, at about 124 ms.

This does not show that PRP's design is better. The two are different implementations with different internal scheduling, and FRR ran with its defaults apart from a one second BGP connect timer used to shorten startup. BGP PIC-style repair and tunnelling from router 2 to the other exit were not configured. The measurement to make next is where FRR spends the 74 and 124 ms, and whether configuration can remove it.

## Limits

One topology, one event, one destination prefix, no load and no packet loss. Carrier loss only; silent failures, withdrawals and internal failures are not covered. Probes and routers share one host. Figures are from Linux 6.18, iproute2 6.1.0 and FRR 8.4.4.

## Reproduction

Run as root on a disposable Linux host with FRR installed.

```sh
mkdir traces && python3 -m benchmarks.exit_lab traces 10
```
