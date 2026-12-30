# A packet check on the sliding-window example

How much of the distinction between 430 and 431 microseconds survives packetization? In this trace, both schedules round to the same peak packet count. Receiver timing introduces larger differences than the one-microsecond distinction in the fluid example.

## Method

The [replay](../research/window_replay.py) expands one millisecond to 100 ms. A 100-megabit window becomes 1,000 UDP payloads of 1,000 bytes (80 Mbit/s averaged over 100 ms). This is a reference budget, not a link shaper. IP and UDP headers are excluded. A nominal 431 microsecond guard becomes 43.1 ms. Subtracting 2.5 ms for the assumed early arrival starts the new envelope at 40.6 ms. The first packet is scheduled at the midpoint of the first packet period, 40.725 ms.

One Linux x86-64 host with Python 3.12.16 ran six rounds in fixed guard order. Each run sends 1,710 background packets from -100 to +200 ms, 610 old packets starting at -100 ms and 200 new packets. Old traffic is scheduled at 380 packets per window, leaving 230 at time zero. New traffic starts with 20 packets over 5 ms followed by 180 over 90 ms. The test uses one connected IPv4 loopback socket pair with three logical traffic labels. After each send, the same process receives and checks the exact payload before sending the next packet. Late sends keep their original deadlines, allowing catch-up bursts.

## Results

| Nominal guard in original microseconds | Scheduled peak | Observed peak range | Runs above 1,000 |
| ---: | ---: | ---: | ---: |
| 356 | 1,015 | 1,015–1,017 | 6/6 |
| 430 | 1,000 | 1,000–1,002 | 5/6 |
| 431 | 1,000 | 1,000–1,005 | 5/6 |
| 460 | 994 | 995–1,000 | 0/6 |

For example, the first 431 run contains 573 background, 382 old and 50 new packets in the first maximum-count window. Its first and last receipts were at -39,438,984 and +60,439,871 ns. The background and old counts both exceed the assumed full-window limits. Even one extra payload matters when the headroom is smaller than a packet. In the sixth 431 run, 237 old packets were read at or after zero despite only 230 being scheduled there. A scheduled counter is an unsafe proxy for an observation at the resource.

The clock is sampled immediately after recv in user space. The trace includes application scheduling, socket buffering and processing. It does not measure hardware queue depth, line rate, packet loss probability or PCEP behavior. There is no physical bottleneck. The 460 observation does not establish a safe timer. A deployment would need defensible bounds on actual arrivals, including bursts and timing error, before applying the calculation.

## Reproduce

From the repository root run the following commands. The last command generates a separate trace and requires an unused filename. It busy-waits on one CPU for about eight seconds.

```sh
python3 -m research.window_replay
python3 -m unittest tests.test_window_replay
python3 -m research.window_replay --record /tmp/new-window-replay.csv
```

The [archived CSV](../results/window-replay.csv) has no header. Each row contains the round, nominal guard and 2,520 monotonic receive offsets in nanoseconds relative to the scheduled observation. Packet order and labels follow schedule(guard). Each count uses a half-open window. The [tests](../tests/test_window_replay.py) cross-check maxima using an independent scan. New runs depend on host scheduling and need not reproduce these exact counts.
