---
id: 0260
title: Two of the four two-node defects are fixed, and the other two are what blocks the second machine
status: accepted
date: 2026-11-18
round: 101
rules: [R10, R15, R51, R174]
supersedes: null
superseded_by: null
---

# 0260 · Two of the four two-node defects are fixed, and the other two are what blocks the second machine

## The mechanism, in the title (R169)

**A comment promised a per-node salt that the code never computed, so every process emitted
`hedge-1-0`; and the judge's sidecar path was compiled in as a Windows venv, so on any Linux node the
good judge would have silently fallen back to Jaccard.** Both are fixed with a test. The other two — a
hardcoded `http://` against a TLS peer, and a protocol with no version — stay open and are **named as
the pre-condition for connecting a second machine**.

## What makes these defects invisible with one node

The project has run on a single machine for its whole life, and these four have one property in common:
**a node always talks to itself correctly.**

| defect | why one node never sees it |
| --- | --- |
| **D1** replicated-read ids from a counter starting at one **per process** | one process never repeats a batch |
| **D2** sidecar path pinned by `env!("CARGO_MANIFEST_DIR")` plus a Windows venv | the build machine *is* the run machine |
| **D3** `format!("http://{}:{}")` while the server serves https | there is no peer to forward to |
| **D4** no `protocol_version` anywhere in `proto/hecate.proto` | a node always agrees with its own build |

## D1 · a comment that described a fix nobody wrote

The doc comment above `REQUEST_SEQUENCE` said the counter was combined with the node identifier and
with the process timestamp so that a collision would be improbable. And the function under it:

```rust
fn next_request_sequence() -> u64 {
    REQUEST_SEQUENCE.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
}
```

**No node identifier. No process timestamp.** The comment described a fix that was never written, and
because it read as done, nobody looked. This is the round-87 family — *a control that exists and does
not govern is not a control* — applied to prose: **a comment is a claim, and an unverified claim next to
working code is more dangerous than no claim at all.**

The fix keeps the shape and makes it honest:

```rust
fn hedge_id(salt: u64, batch: u64, index: usize) -> String {
    format!("hedge-{salt:016x}-{batch}-{index}")
}
```

with `salt` from `process_salt()` — the pid rotated and XORed with the start-up clock — computed **once**
per process. It does not need to be globally unique; it needs to differ between processes that can
reach each other. Making `hedge_id` **pure over the salt** is what lets the defect be tested without
launching a second process, and that is why the test exists at all.

**Three tests:** two nodes with the same batch and different salts produce different ids; the id has
three hyphens, so a regression to the old form goes red; the salt is stable inside a process and is
neither zero nor one, because a salt of one would reproduce the old identifier exactly.

## D2 · three copies of one criterion, and all three wrong for Linux

`embedding_judge_rpc.rs` resolved the interpreter in **three** places, each with the same eight lines and
each hardcoding a Windows path. On a Jetson the interpreter lives under `bin/`, so the sidecar would not
start, the client would fall to `ReferenceEvaluator`, and — this is the part that matters — **it would
say nothing wrong**. `estado` would read `NoArranco`, the scores would look plausible, and every quality
number from that node would be a Jaccard score masquerading as an embedding score.

The fix is one function, resolved at **run time**:

1. the environment overrides, if set, because a deployment should not depend on where it was compiled;
2. the tree's venv, with **this** platform's layout;
3. `python` from `PATH`.

The test helper now delegates to it instead of repeating the criterion. **Three copies of one criterion
diverge at the first correction**, which is the same lesson the round-87 closure wrote about
`PROCEDENCIA` and `fuente`.

Verified: `cargo test -p mesh_quality --lib -- lado mudo plazo` gives 2 passed, and
`cargo clippy -p mesh_quality --all-targets` gives 0 warnings.

## D3 and D4 · open, and named as the pre-condition

**D3**: the `http` scheme is written literally in two places while the server demands https. Fixing it
properly needs the scheme to come from the node's configuration, which touches `IngressConfig` and both
sites plus a test that starts a TLS peer. A half fix is worse than the defect: it moves the failure to
the handshake, where it reads as a network problem.

**D4**: `protocol_version` and `schema_version` return **zero matches in the whole tree**. Two nodes from
different builds have no way to discover that they disagree. Adding a field regenerates the stubs and
touches every struct literal — a round, not a phase ticket.

**Both are why the second machine is not connected in this round.** Swapping "there is no second
machine" for "there are two and they cannot talk" is not progress; it is a worse metric with a bigger
bill.

## What this ADR does not claim

1. **It does not claim the four defects manifest together.** They are verified to exist in the code, with
   their line, and two are closed with tests. The joint manifestation needs the second machine.
2. **It does not claim a second node is required for D3 and D4.** They are real today; they simply cannot
   hurt until there are two peers.
3. **It does not promise a date for the hardware.** `examples/jetson-v101.json` carries R174's four fields
   with owner and criterion, and it also names the cheaper alternative — a second x86 machine — which
   unlocks `nodos_fisicos` for free but not ARM64.
4. **It does not fake a `uname -a`** (R10, R15). The line comes from the machine, pasted by its owner.
