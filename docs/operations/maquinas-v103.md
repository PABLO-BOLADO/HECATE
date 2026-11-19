# The machine item counts machines · round 103

> **R215** ([ADR 0268](../adr/0268-a-figure-is-charged-with-the-current-instrument-or-not-charged.md)) ·
> step 195 of the gate · item `nodos_fisicos`, weight **0,05**.
>
> **Round 103 · 19 November 2026 · base `v4.3.20` (`e0cefc6`).**

## 1 · What the item measures, and what it used to measure

`nodos_fisicos` is `maquinas / 3`. The `3` is the near-term vision's declared node count
(`NODOS_OBJETIVO`); the numerator is how many machines the project can show.

| | before (round 94 → 102) | after (round 103) |
| --- | --- | --- |
| unit counted | **documents** with a `Linux … (aarch64\|x86_64)` line | **machines**, keyed by `(hostname, machine)` |
| same machine in two files | **2** | **1** |
| copying a line into a new file | **+1 node**, with no hardware bought | **0** |
| the published `fuente` | `jetson-formateado.md + laptop-formateado.md` | built from what exists, absent candidates named as absent |

**The second row is the defect, not a detail.** Copying one line into a second document raised the
capacity by 1,6667 points without buying a single board — R10 entering through the back door.

## 2 · Today's number, with its source

```
1 maquina(s) · esta + 0 documentada(s) en 0 documento(s) con uname -a · candidatos ausentes: laptop-formateado.md
```

| field | value |
| --- | ---: |
| machines | **1** |
| documented machines | 0 |
| documents with a valid `uname -a` | 0 |
| state (`1 / 3`) | **0,3333** |
| margin to reach 3/3 | **3,3333 `margen_puntos`** |

The single machine is **this one**, where the gate runs. It needs no document because the gate
itself is the proof that it exists.

**`docs/operations/jetson-formateado.md` exists and contributes zero.** It says in its own words
that the board was not formatted in that session and that the `uname -a` will be added when it
exists. A document that promises the output and does not carry it is worth zero, not one: R15
forbids counting as measured what was not measured.

**`docs/operations/laptop-formateado.md` does not exist.** Until this round the `fuente` named it
anyway, which is how a source stops being evidence and becomes a wish.

## 3 · What a second machine would buy, and what it costs

| | value |
| --- | --- |
| a second machine documented with its real `uname -a` | state `1/3 → 2/3` |
| capacity gained | **+1,6667 `margen_puntos`** |
| a third machine | state `2/3 → 3/3`, another **+1,6667** |
| total available in this item | **3,3333** — the largest software-adjacent margin left |

Both figures are the item's real ceiling, not its margin (R168): the margin of 3,3333 is what a
perfect 3/3 would add, and each real machine is worth exactly a third of it.

**What it needs, concretely:** the Jetson Orin powered on, and the literal output of `uname -a` run
on it, pasted into its operations document. Nothing else. No purchase, no new software, no
measurement of the organism.

**Who does it:** the holder. It is his board, the repository has never seen it, and §11.22 of the
round forbids asking for hardware on loan.

## 4 · What this round does **not** do

- **The item does not move.** It stays at 1/3, and prediction **P4** said so before the code was
  written. A round that fixed a counter and reported a rise would have bought a machine with a
  regex.
- **No document is filled in with an invented output.** R10 and §11.8: `medido: false` is a legal
  state; a fabricated `uname -a` is not. The check itself refuses lines whose hostname is
  `aarch64` or `x86_64`, or that carry template markers — the shape an invented line takes.
- **The word "laptop" does not disappear from the project.** It disappears from the *source*, where
  it was false, and survives as a **declared absent candidate**, which is true and useful: it says
  what the project expects and does not have.

## 5 · How it is checked (step 195)

`python scripts/check-rules.py --solo-maquina-cuenta-maquinas`:

1. writes a document with a real `uname -a` into a **temporary directory** — not the tree, because a
   document claiming hardware that does not exist is exactly what R10 forbids, and because writing
   it in `docs/operations/` would make the check the defect;
2. copies it to a second file and recomputes: `nodos_fisicos()` must **not** rise;
3. requires `nodos_fisicos()` to equal the census's `maquinas` and not its `documentos` — the two
   numbers are published separately precisely so the difference can be measured;
4. requires every file the source names to exist, and every declared-absent candidate to be
   genuinely absent.

**Demonstrated red before it was left green:** making `nodos_fisicos()` return `documentos + 1`
turns the step red, and the step names both the numbers and the copy:

```text
x regla 215: el item de maquinas cuenta documentos
    `nodos_fisicos()` devuelve 3 y el censo dice 2 maquinas (2 documentos)
    copiar un documento con el mismo `uname -a` sube `nodos_fisicos` de 2 a 3
```

> **The first version of this check was green on that defect.** It copied
> `jetson-formateado.md`, which today carries no valid `uname -a`, so copying it changed nothing and
> the rule had nothing to catch. A harness that breaks nothing is indistinguishable from a check
> that checks nothing; the fixture is what made the second one measurable.
