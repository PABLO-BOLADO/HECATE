# 0268 · The machine item counts machines, not documents

> **Status:** accepted · **Round:** 103 · **Rule:** [R215](../operations/real-progress.md)
> **Gate step:** 195 · **Generations:** 0
>
> **Supersedes nothing.** It closes a defect in `nodos_fisicos()`, an item that has existed since
> round 90 without anyone measuring what it counted.

## 1 · The defect, with its two commands

```bash
python -c "import pathlib;print(pathlib.Path('docs/operations/laptop-formateado.md').is_file())"
# False

grep -nE '^\s*Linux \S+ \S+ .*(aarch64|x86_64)' docs/operations/jetson-formateado.md
# (no output)
```

The item published **1/3** and its `fuente` read
`docs/operations/jetson-formateado.md + laptop-formateado.md (uname -a real)`.

Two things are wrong in that one line, and they are the same wrong thing:

1. **It names a file that does not exist.** `laptop-formateado.md` has never been in the tree. A
   source naming a missing file is not a small inaccuracy: it is the proof that nobody opened it.
2. **It counts documents, not machines.** The function added one per *document* containing a
   literal `Linux … aarch64|x86_64` line. Copying that line into a second file would have raised
   the state from 1/3 to 2/3 — **+1,6667 `margen_puntos`** — with no second board in existence.
   That is R10 — blocked hardware is documented, not simulated — entering through the back door.

The second defect is the serious one, and it is why this ADR exists rather than a one-line commit.

## 2 · The decision

**A machine is identified by the tuple `(hostname, machine)` parsed from a real `uname -a` line.**
The census publishes **two** numbers, and the formula reads the second:

| field | meaning |
| --- | --- |
| `documentos` | files carrying at least one valid line |
| `maquinas` | distinct `(hostname, machine)` tuples **+ this machine** |
| `ausentes` | declared candidates that are not on disk |
| `fuente` | **built**, never written by hand |

`nodos_fisicos()` returns `maquinas`. Two documents about the same board count one; the same
document copied counts one.

### What makes a line count

1. It starts with `Linux` and carries **hostname** and **release**: a real `uname -a`, not a
   sentence mentioning the kernel.
2. The **hostname cannot be the machine name**. `Linux aarch64 GNU/Linux` is the shape an invented
   `uname -a` takes when someone writes the two fields they remember, and it must be zero.
3. The machine token must be in `MAQUINAS_DE_UN_UNAME` and must come **after** the release, because
   in a real `uname -a` `machine` is the penultimate field, not the second.

Condition 2 is the one that turns «documented» into something distinguishable from «invented». A
check that cannot tell them apart does not protect R10.

## 3 · The source is built, and says what is absent

```
1 maquina(s) · esta + 0 documentada(s) en 0 documento(s) con uname -a · candidatos ausentes: laptop-formateado.md
```

The word *laptop* does not disappear from the project: it is **declared absent**, which is true and
useful. What disappears is the claim that it is a source.

## 4 · What does not change

- **The state stays at 0,3333.** It was 1/3 before and it is 1/3 after. Prediction **P4** said so
  before the code was written, and a round that repaired a counter and reported a rise would have
  bought a machine with a regular expression.
- **The weight does not move** (0,05) and nothing is redistributed (R121).
- **Capacity is unchanged at 70,43.** The item contributed 0,016667 before and after.
- **`NODOS_OBJETIVO` stays at 3.** It is the vision's number, not a measurement, and this ADR does
  not touch it.

## 5 · Verification, and the first version of the check that failed

Step **195**, flag `--solo-maquina-cuenta-maquinas`:

```
python scripts/check-rules.py --solo-maquina-cuenta-maquinas
```

It writes a document with a real `uname -a` into a **temporary directory** — not the tree, because a
document claiming hardware that does not exist is precisely what R10 forbids — copies it, and
requires that `nodos_fisicos()` **not** rise. It also requires `nodos_fisicos()` to equal the
census's `maquinas` rather than its `documentos`, and every filename in the source to exist.

**Demonstrated red:** changing `nodos_fisicos()` to return `documentos + 1` turns the step red with

```
x regla 215: el item de maquinas cuenta documentos
    `nodos_fisicos()` devuelve 3 y el censo dice 2 maquinas (2 documentos)
    copiar un documento con el mismo `uname -a` sube `nodos_fisicos` de 2 a 3
```

> **The first version of this check was green on exactly that defect.** It copied
> `jetson-formateado.md`, which today carries no valid line, so copying it changed nothing and the
> rule had nothing to catch. The lesson is the round's own: *a harness that breaks nothing is
> indistinguishable from a check that checks nothing.* The fixture is what made the second version
> measurable, and the ADR records the first one so the next author does not repeat it.

## 6 · Cost

**0 generations.** Every figure in this ADR comes from artifacts already on disk or from the
formula's own output. The tests (`-k nodos`, `-k maquina`) run against a temporary directory.

## 7 · What this does not buy

The item's **3,3333 `margen_puntos`** are still there, and they are hardware: a second machine with
its real `uname -a`. This round makes the count honest; it does not make a board appear.
[`maquinas-v103.md`](../operations/maquinas-v103.md) states the cost and the owner.
