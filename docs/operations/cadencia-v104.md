# Push cadence · round 104 · the tissue through the binary, and the holder's vision

> **R127** ([ADR 0158](../adr/0158-push-cadence.md)). Round 104 · 19 and 20 November 2026 · base
> `v4.3.21`. The ledger is [`rounds/v104/ledger.json`](../../rounds/v104/ledger.json).

## 1 · How this round pushed

This round was not run from a ticketed prompt. The holder asked for the project to be re-centred on
its objective ([ADR 0273](../adr/0273-the-project-is-measured-by-what-the-binary-does.md)) and the
work was pushed in blocks, each when it was finished: one push per block, and every push ran the
product gate (`scripts/gate.sh`: formatting, the pedantic lints and every test of both planes). The
documentary gate (`scripts/verify.sh`) was run before the release tag.

**R127 · `HECATE_FAST` prohibido.** `verify.sh` refuses to run with `VERIFY_HOOK=1` and
`HECATE_FAST=1` at the same time, so the shortcut cannot slip into the gate. That did not change.

## 2 · One row per phase

The phases are the blocks of work as they were pushed. The hours are the time between the closing
commit of a phase and that of the one before it; nothing was estimated beforehand, and the ledger
says so.

| phase | what it closed | closing commit | hours | checked with |
| --- | --- | --- | --- | --- |
| **Fase 0** | The method: the push runs the product gate, R41 and R38 retired | `96e79f8` | 1.33 h | `bash scripts/gate.sh` |
| **Fase 1** | The front door: the standard chat API on every node, ask and tissue | `0a10b43` | 0.02 h | `cargo test -p hecate_node --test chat_door` |
| **Fase 2** | The tissue: roles, composition, reserve, competence learnt from checked answers | `3648c86` | 8.48 h | `cargo test -p hecate_node --test tissue_composes` |
| **Fase 3** | One command starts a cell, and one says beforehand what would stop it | `8b7c090` | 3.87 h | `cargo test -p hecate_node --test check_command` |
| **Fase 4** | Cells that are not text models, and a remote API as a cell | `7ff50f9` | 0.02 h | `cargo test -p hecate_node --test handler_cell` |
| **Fase 5** | Network and load: token, seeds, kept connections, streaming, a silent cell | `f3d2a4c` | 2.59 h | `cargo test -p hecate_node --test kept_connections` |
| **Fase 6** | A cell that is less sure than it usually is gets a second opinion | `3399570` | 1.58 h | `python scripts/measure-doubt.py --self-test` |
| **Fase 7** | The holder's vision in sixteen points, and R82 restored | `1dc3c1b` | 7.76 h | `SKIP_RUST=1 SKIP_PYTHON=1 bash scripts/verify.sh` |
| **Fase 8** | Only what a question needs is activated; a cell decodes speculatively | `b324f26` | 2.59 h | `cargo test -p hecate_node --test tissue_composes` |

## 3 · What the cadence cost

A push through the product gate took about thirty minutes on this machine. Two pushes were lost to
test binaries left half-linked by an interrupted session, which the gate reported as a crash before
any test ran; the package was cleaned and the suite run again before pushing.
