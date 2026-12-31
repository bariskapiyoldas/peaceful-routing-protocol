# PRP and existing PCEP mechanisms: design gap analysis

**Status:** preliminary engineering analysis, not a claim of new IETF protocol functionality or consensus. No IANA codepoints requested.

| Concern | Existing standards / capabilities | What PRP still needs to establish |
|---|---|---|
| Stateful path synchronization | RFC 8231: stateful PCE/PCC LSP state synchronization, delegation, reporting and updates | Whether outstanding *old-path capacity claims* and operation-specific drain evidence can be represented without a new object or protocol |
| PCE-initiated setup | RFC 8281 (not RFC 8232): PCE-initiated LSP setup in a stateful PCEP session | Whether creation acknowledgement or subsequent reporting proves old-path drain (do not assume it does) |
| PCEP session security | RFC 8253: TLS for PCEP | How authorization, replay prevention, coordinator ownership and evidence-source trust would be bound to sessions |
| RSVP-TE signaling | RFC 3209: RSVP-TE extensions for LSP tunnels | Which resource accounting guarantees exist across make-before-break and coordinator failover, and which require operational evidence |
| Stateful PCE protocol | RFC 8231 uses PCRpt, PCUpd and state synchronization | Whether PRP's PREPARE/PROMISE/COMMIT concepts map to existing messages and state or require extensions |

## Architectural decision gate

1. Specify a minimal reproducible counterexample with two coordinators, a pending update, an outstanding old-path claim, and a dependent admission.
2. Show why an existing PCEP LSP report, delegation state, and RSVP-TE signaling alone cannot establish the required evidence under the stated assumptions.
3. If a gap remains, specify only the smallest extension necessary; do not introduce a competing routing protocol by default.
4. Before any IANA request, document compatibility, unknown-object handling, errors, and downgrade behavior.
5. Request technical review from PCE/TEAS participants, with emphasis on evidence semantics and existing PCEP mechanisms.

**Correction:** RFC 8232 is not the PCE-initiated LSP setup specification; RFC 8281 is. Earlier repository notes conflated these references and must be interpreted accordingly.
