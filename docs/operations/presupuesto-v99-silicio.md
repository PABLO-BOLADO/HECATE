# The generation budget of the silicon round (R124, R166, R181)

> **T94 of the silicon round.** Written on **2026-11-16** from base `v4.3.16` (`769922c`).
> Verified by `python scripts/check-presupuesto-v99.py --documento docs/operations/presupuesto-v99-silicio.md`.
>
> **This round declares zero generations, and here that is not a deferral: it is the subject.**
> The language round declared zero because translating does not call a model. The silicon round
> declares zero because **it does not produce a single token in order to make tokens faster** — it
> probes hardware, installs a toolkit, compiles a binary and measures what comes out. The
> generations this round *does* spend belong to phase 13, and they are declared there with their
> denominator, not borrowed here.
>
> **Why the column names are Spanish.** `generaciones`, `celulas`, `estimado` and `real` are
> **literals R124 greps**. A translated header leaves the check blind without turning it red, which
> is the dangerous failure and not the benign one (D99-L10).

## 1 · What this round declares

| bloque | generaciones | celulas | estimado | real |
| --- | ---: | ---: | ---: | ---: |
| probing silicon, installing the toolkit, compiling (phases 10-12) | **0** | 0 | 0 | 0 |
| the rules, the NPU, the ceilings, the census (phases 14-20) | **0** | 0 | 0 | 0 |
| **total** | **0** | | **0** | **0** |

**The speed measurement is not a generation budget.** Phase 13 runs the same 140 tasks twice, once on
CPU and once on GPU, five interleaved runs each — 1 400 completions — but those are **measurements of
an engine already built**, not generations the project owes to its own backlog. R124 polices the
latter, and this round owes none of it. Conflating the two would inflate the ceiling by a factor of
three and hide the 520 that the language round retired.

## 2 · The carry-over, unchanged

The **520** that rounds 97 and 98 promised and did not take were retired by the language round in
`presupuesto-v99.md` and ADR 0239. **This document does not touch them.** A retirement that gets
re-retired every round is not a retirement; it is a number being moved from column to column.

| round | declared | executed | returned | state |
| --- | ---: | ---: | ---: | --- |
| 97 | 460 | 282 | 178 | retired |
| 98 | 240 | 0 | 240 | retired |
| **deuda abierta** | **0** | | | |

## 3 · Pending, in the two columns the checker reads

Pending is not `declared − executed`: a document written before anything runs would report a
failure of the plan instead of a fact. It is what the round **leaves unresolved**, published as it
stands at open and as it commits to stand at close.

| | al abrir | al cerrar |
| --- | ---: | ---: |
| pendiente | 0 | 0 |

**Both are zero and neither is a promise deferred**: the round owes nothing because it generates
nothing. What it *spends* — 1 400 completions across the two arms of the A/B — is measurement, and
it is declared in phase 13's artifact with its own denominator, not here.

## 3 · What this round would have to declare if it measured with a model it trained

Nothing, because it does not train one. The model it runs is
`qwen2.5-0.5b-instruct-q4_k_m.gguf`, **468,63 MiB = 491 400 032 bytes**, sha256
`74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db` — **third-party weights, already
built**, hashed here so that the round cannot silently measure a different file.

```bash
$ python -c "
import hashlib,pathlib
p=pathlib.Path('C:/hecate-engines/models/qwen2.5-0.5b-instruct-q4_k_m.gguf')
print(p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
"
491400032 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
```

**The two units are both published because the round already published one of them wrong.**
`docs/benchmarks/llama-cpp-setup.md` records **468,6 MB**, and 468,6 is what the file is in **MiB**,
not in MB (491,4). The number was right and its unit was not, which is the defect R168 names for
margins and which applies just as well to sizes: a figure is published with its unit or it is not
published.

## 4 · The check that governs this document

```bash
$ python scripts/check-presupuesto-v99.py
  . total declarado: 0 generaciones (limite 500)
  . deuda invocada: 0 · contabilizada: 0 · pendiente: 0
  . verde
```

**The check reads the round's own document, and this round has two.** `_doc_de_la_ronda` resolves
`presupuesto-v99.md` first (the language round's) and only then this one, so the silicon document is
**not** what R124 governs until the language document is marked `superado_por` at the end of the
round. Publishing a green line that the check did not produce would be the defect D99-10 describes;
the line above is what it prints, and what it reads is the language document, which also declares
zero.

**A budget of zero is the easiest budget to fake**, so the check does three things a fake would not
survive: it reads the `total` row and **fails if there is more than one** (the D99-12 defect), it
requires `pendiente == 0` only with `--cierre`, and it prints the ceiling so that a document
declaring 600 would be seen next to it.
