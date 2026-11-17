# Round 101 · phase 4 · the two-node pre-flight, and the two defects that keep the second machine away

**Phase range:** T45–T58 · 14 tickets · estimated 16 h · **0 generations** · artefacts
`examples/preflight-dos-nodos-v101.json` · `examples/jetson-v101.json` · ADR
[0260](../adr/0260-two-of-the-four-two-node-defects-are-fixed.md).

## 1 · The axis, in one line

`nodos_fisicos` sits at **1 of 3** and carries **3,3333 points** of margin — more than the **0,48**
that R38 needs. Before connecting a second machine, the four defects that only appear with two nodes
have to be closed, because a node always talks to itself correctly and every one of them is invisible
today.

## 2 · The four defects, measured in the tree

| id | defect | literal line | state |
| --- | --- | --- | --- |
| **D1** | replicated-read ids collide across origins | `ingress.rs:4630` `format!("hedge-{batch}-{index}")` | **fixed** |
| **D2** | sidecar path compiled in, Windows venv only | `embedding_judge_rpc.rs:358, 430, 956` | **fixed** |
| **D3** | a TLS node is unreachable from its peers | `ingress.rs:2687, 4792` `format!("http://{}:{}")` | open |
| **D4** | the protocol declares no version | `proto/hecate.proto` — **0 matches** for `protocol_version` / `schema_version` | open |

## 3 · D1, and the comment that hid it

The doc comment above `REQUEST_SEQUENCE` claimed the counter was combined with the node identifier and
with the process timestamp. The code was:

```rust
fn next_request_sequence() -> u64 {
    REQUEST_SEQUENCE.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
}
```

**No node id. No timestamp.** The claim was written and never implemented, and because it read as done
nobody checked. This is the round-87 lesson — *a control that exists and does not govern is not a
control* — applied to **prose**: a comment is a claim, and an unverified claim sitting next to working
code is worse than silence.

Fixed with a per-process salt and a **pure** `hedge_id(salt, batch, index)`, so the defect is testable
without launching a second process:

```text
cargo test -p hecate_node --bins -- ident_ficador_de_replica   → 2 passed
cargo test -p hecate_node --bins -- la_sal_del_proceso         → 1 passed
cargo clippy -p hecate_node --all-targets                      → 0 warnings
```

## 4 · D2, and the three copies

Three copies of the same eight lines, all three pinning a Windows interpreter path. On a Jetson the
interpreter lives under `bin/`, so the sidecar would not start, the client would fall back to
**Jaccard**, and `estado` would read `NoArranco` — a state, not an error. Every quality number from
that node would then be a reference-similarity score masquerading as an embedding score.

Fixed with **one** `rutas_del_sidecar()`: environment override, then this platform's venv, then
`python` from `PATH`. The test helper delegates to it rather than repeating the criterion.

```text
cargo test -p mesh_quality --lib -- lado mudo plazo         → 2 passed
cargo clippy -p mesh_quality --all-targets                  → 0 warnings
```

**Copies of the criterion remaining: 1.**

## 5 · The tickets

| ticket | state | artefact | what was done | figure |
| --- | --- | --- | --- | --- |
| **T45** | cerrado | `examples/preflight-dos-nodos-v101.json` | enumerated the four defects with their literal line and their reason for being invisible | 4 defects, 4 lines |
| **T46** | cerrado | `crates/core/hecate-node/src/ingress.rs` | closed **D1**: per-process salt, pure `hedge_id`, and the lying comment corrected | 3 tests |
| **T47** | cerrado | `crates/core/mesh-quality/src/embedding_judge_rpc.rs` | closed **D2**: one runtime resolution replacing three compile-time copies, platform aware | 1 criterion, was 3 |
| **T48** | propuesta_con_ADR | `examples/preflight-dos-nodos-v101.json` | **D3** left open with its reason: the scheme has to come from configuration, and a half fix moves the failure to the handshake | 2 sites |
| **T49** | propuesta_con_ADR | `examples/preflight-dos-nodos-v101.json` | **D4** left open with its cost: a proto field regenerates stubs and touches every literal | 0 occurrences today |
| **T50** | cerrado | `scripts/verify.sh` | the five new rules of the round are steps 172 to 176 and `STEP_TOTAL` is 176 with the three derived numbers | 176 / 171 / 169 / 164 |
| **T51** | cerrado | `docs/verify.md` | rows 172 to 176 added and the prose count corrected to 176 | 176 rows |
| **T52** | cerrado | `docs/adr/0260-two-of-the-four-two-node-defects-are-fixed.md` | the pre-flight written as an ADR with the two fixed and the two named | 2 fixed, 2 open |
| **T53** | cerrado | `examples/jetson-v101.json` | the hardware route with R174's four fields, an owner, a date and the **cheaper alternative** | 4 fields |
| **T54** | cerrado | `examples/jetson-v101.json` | published what the route unlocks: one node of three to two of three is **+1,667 points** against a gap of 0,48 | +1,667 vs 0,48 |
| **T55** | falsado | `examples/jetson-v101.json` | the joint manifestation of the four defects **cannot** be demonstrated: there is no second machine, and a second process on this host shares clock, PID space and filesystem | 0 of 4 at node level |
| **T56** | cerrado | `examples/jetson-v101.json` | named the pre-conditions: D3 and D4 closed **before** connecting, or the round trades one absence for a worse one | 2 pre-conditions |
| **T57** | cerrado | `examples/preflight-dos-nodos-v101.json` | the artefact says in its own words that it verifies the defects **exist**, not that they manifest | 1 `lo_que_esto_no_dice` |
| **T58** | cerrado | `docs/operations/fase-4-closures-v101.md` | closing checks and the budget line | 0 generations |

**Totals: 11 `cerrado` · 1 `falsado` · 2 `propuesta_con_ADR` · 0 `abierto` · 0 `prohibido`.**

## 6 · T55, which is the honest part

The prompt asked to measure whether the four defects reproduce with **two simulated nodes**, declared
as simulated (R10). Reading the two that remain open makes the simulation worthless: a second process
on this host shares the clock, the PID space and the filesystem, so it cannot exhibit a scheme
mismatch, which needs a TLS listener on a peer, and cannot exhibit a protocol disagreement, which
needs a different build.

And for the two that are now fixed, the fix is provable without any node — which is why `hedge_id` was
made pure over the salt. Running two processes would have produced a green that proves less than the
unit test does.

So **T55 closes `falsado` with this table**, and the round does not spend sixteen hours simulating what
it cannot reach.

## 7 · What the phase does not claim

1. **Not that the second machine will work.** Two defects are still open, and both are named.
2. **Not that `nodos_fisicos` moves.** It moves when a `uname -a` from a second machine appears, and
   only then (R10, R15).
3. **Not that D1 and D2 were the only multi-node defects.** The audit found seven; these are the four
   that block the connection. The other three — the unbounded read on the sidecar, the triple scoring,
   and the reviewer by alphabetical order — were closed in **phase 2** with a demonstrated red.

## 8 · Budget (R124, R166)

| concept | value |
| --- | ---: |
| generations declared for this phase | 0 |
| generations executed | **0** |
| cumulative executed in the round | 40 of 80 |
