# ADR 0251 · The audit publishes the census of what is written and not wired

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 100 (phase 2)
- **Rules:** R193, R159, R7

## 1 · The decision

**The audit publishes `modulos_huerfanos` with, for each, the path, the public symbol, the calls made
outside its module and a verdict (`cablear`, `retirar_con_ADR`, `declarar_API`). The number is
published even when it is zero.**

## 2 · The defect it closes

Round 92 gained **+4,77 points** by wiring a line that already existed. Nobody asked afterwards how
many other modules were in the same state. `kv_cache::quantize` exists with tests and **zero calls**.
`npu_tops` has a writer and **no probe**. `host_guard` has thresholds and **imposes no limits** — its
own docstring says so.

**Written and not wired is a capability the project already paid for and does not have.**

## 3 · Three classes, not one

The first version of the census counted «zero calls outside the defining file» and reported **210
orphans**. That is not what an orphan is: `MAX_BODY_BYTES` is used three times *inside* `ingress.rs`
and is alive. The classes are:

| class | meaning | verdict |
| --- | --- | --- |
| `huerfano` | zero uses anywhere, not even in its own file | `retirar_con_ADR` |
| `solo_local` | used only where it is declared | `cablear` or `declarar_API` |
| `cableado` | used outside its module | not debt, not listed |

The first version also could not see `pub async fn`, which is most of the tree. Both defects were
found by reading the census output and not by a check.

## 4 · Verification

`python scripts/auditoria-v100.py --huerfanos` publishes the census and its `lo_que_este_censo_no_ve`;
`python scripts/check-rules.py --solo-modulos-huerfanos` fails when the artefact drops it. The check
was demonstrated red by removing the census from the artefact.

## 5 · The measured result

**52 dead symbols and 375 local-only public symbols** over 180 files. `quantize` appears **12 times**:
the round opened expecting an orphan there and the census says it is wired — which is a result, and
it is published as one.
