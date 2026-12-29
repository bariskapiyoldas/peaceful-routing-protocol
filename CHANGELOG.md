# Peaceful Routing Protocol history

The original laboratory working name was UTSR. The repository uses Peaceful Routing Protocol (PRP) throughout. Earlier results refer to the same experiments. The topology has 21 directed links, correcting the count of 18 in early notes.

## 0.5

Wire version 5 includes ordered moves, restorations and outstanding flows in the proposal digest. PARTIAL_MATCH distinguishes agreement on incomplete recovery. The offline verifier independently checks optimal recovered demand and minimum move count within the lab model. No forwarding operations are issued.

## 0.4

Added per-transit contingency plans, constrained backtracking, reduced-membership comparison and an exhaustive reference check. Wire version 4 adds generation identifiers to STATE. All lab processes must use the same version.

## 0.3

Added separate router processes, neighbor liveness, flooded state and plan comparison. Recorded a delay change, loss of R6 and recovery. MATCH records observed agreement only.

## 0.2

Added a conservative transition capacity check. Tested all 16 subsets of four ingress routers per feasible scenario and exercised READY over local UDP sockets.

## 0.1

Compared six routing policies using synthetic load, latency, jitter, loss and MTU constraints. Timing and traffic inputs are laboratory models.
