# PRP -07 segmentation experiment

This branch keeps packet version 2 as the default for draft -06. To exercise version 3, set `"packet_version": 3` at the top level of every participating router configuration. The two versions cannot form an adjacency. No negotiation is defined. The experiment uses IPv4.

## Packet format

For LSP and ROUTES bodies larger than 1100 octets, split the complete encoded body into successive 1100-octet pieces except for the final piece, which may be shorter. Sign the entire LSP before splitting. Use the ordinary PRPc envelope with version 3, type 6, a fresh packet number and a link authentication tag for every segment. A segment body has these fields in network byte order.

| Field | Octets |
|---|---:|
| Original type (2 LSP, 4 ROUTES) | 1 |
| Total original body length | 4 |
| Zero-based piece index | 2 |
| SHA-256 digest of complete original body | 32 |
| Piece | 1 to 1100 |

Maximum UDP payload is 1179 octets. Smaller messages retain their normal type. Send only to peers using the same version.

## Receiver and recovery

Check the link tag, packet number, FULL adjacency, peer identity, domain and interface role before buffering. Group by interface, original type, length and digest. Allow eight incomplete bodies per interface, each up to 524288 bytes. Expire them two seconds after the first piece or immediately on adjacency loss. Identical duplicate pieces do not extend this deadline. Discard conflicting assemblies.

Check the digest before parsing and retain normal signature, prefix authorization and policy checks. Decrease LSP lifetime by whole seconds spent in assembly. Only a complete valid message follows the normal acknowledgment and installation procedure. Missing packets cause a whole-message retry after 100 ms. Each retry uses fresh packet numbers. The strict packet-number floor can discard reordered packets. A changed LSP lifetime produces a new digest.

## Limits

The existing per-neighbor import limit defaults to 1000. Configure it explicitly for larger experiments. The sender still omits excess prefixes above the logical body ceiling and increments its truncation counter. No selective retransmission, pacing, IPv6 or production-scale claim is included. Verify burst behavior on real links before deployment.

Run `python3 -m unittest discover -s tests -p 'test_prpd_segments.py'` to exercise signed flooding, packet loss and retries, snapshot replacement, withdrawal, version separation and resource limits.
