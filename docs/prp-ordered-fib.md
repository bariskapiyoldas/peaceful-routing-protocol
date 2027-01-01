# Ordered forwarding updates compared with the local delay

Can an existing method do better than what PRP does today against transient loops? [RFC 6976](https://www.rfc-editor.org/rfc/rfc6976.html) describes ordering forwarding table updates so that routers farthest from a failed link change first. PRP only delays the update next to the failure, following [RFC 8333](https://www.rfc-editor.org/rfc/rfc8333.html).

## Method

The [benchmark](../benchmarks/prp_ordered_fib.py) repeats the [microloop trial](../benchmarks/prpd_microloops.py): twelve random topologies of 20 routers, eight link losses each, and a fixed 0 to 100 ms forwarding programming time per router. Every 5 ms the observer follows all ordered source and destination pairs through the installed balanced-class tables. It follows the first usable next hop after failure and the first listed next hop during maintenance. Other equal-cost branches can behave differently. One unit is one pair observed looping or unreachable in one sample.

The ordered arm holds a router's new table for its rank times 110 ms. The rank is the height of the router's subtree in the forwarding trees that use the failed link.

- **failure:** the link stops forwarding at once. PRP's precomputed alternates act immediately.
- **maintenance:** the routers withdraw the link while it keeps forwarding until they have all updated.

## Results

Totals over all twelve topologies ([data](../results/prp-ordered-fib.csv)). The largest rank seen was 4.

| Scenario | Method | Looping samples | Unreachable samples | Last disturbed sample |
| --- | --- | ---: | ---: | ---: |
| failure | none | 2003 | 2120 | 105 ms |
| failure | local delay 300 ms | 994 | 2120 | 105 ms |
| failure | ordered | 0 | 10098 | 515 ms |
| failure | ordered and delay | 0 | 10266 | 515 ms |
| maintenance | none | 2003 | 21 | 105 ms |
| maintenance | local delay 300 ms | 994 | 21 | 105 ms |
| maintenance | ordered | 0 | 0 | 0 ms |
| maintenance | ordered and delay | 0 | 0 | 0 ms |

## Reading

For planned changes, ordering removed every sampled loop and loss, which the local delay did not. For sudden failures it removed the loops and lengthened the outage for pairs that no alternate protects. RFC 6976 is meant for use with a repair that covers the failure for as long as the ordering takes; the alternates here cover only some destinations.

The local delay did better on reachability after sudden failure and worse on loop exposure. Neither method dominated both measures. A new ordering scheme is not justified until it is shown to improve on oFIB, or on loop-avoidance used with segment routing, on the same cases.

## Limits

This models the ordering rule only. Ranks are computed from a global view, there are no completion messages or timer agreement, and only the loss of a single link is covered. Restoring the link is not measured. The simulator sends no data packets, and the programming lag is synthetic.

## Reproduction

```sh
python3 -m benchmarks.prp_ordered_fib > /tmp/prp-ordered-fib.csv
diff -u results/prp-ordered-fib.csv /tmp/prp-ordered-fib.csv
python3 -m unittest discover -s tests -t . -p test_prp_ordered_fib.py
```
