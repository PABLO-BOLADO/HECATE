# 0269 · The document a new agent reads is checked against the tree

> **Status:** accepted · **Round:** 103 · **Rule:** R216 · **Gate step:** 196 · **Generations:** 0
>
> It closes the last figure in the repository that had **no gate at all**.

## 1 · The defect, with its command

```bash
grep -nE '4\.3\.|68,92|R179|171' .github/copilot-instructions.md | head
```

Before this round the file declared version **`4.3.6`**, capacity **`68,92 %`**, rules up to
**R179** and «165 + 6 = 171». The tree was at `4.3.20` with capacity **70,43** and rules up to
R215. Three rounds of drift, and nothing looked at it.

**Why that is the worst place to have untested figures:** this file is the only thing injected whole
into every new session. A new agent reads it *instead of* the tree. When it is wrong, the agent does
not merely lack information — it starts from wrong information and cannot tell.

## 2 · The decision

The document declares its figures in a block a check can read, and the check compares each one
**against the tree**:

```text
<!-- estado
version = 4.3.20
capacidad = 70.43
puerta = 196/191/189/184
ultima_regla = R216
ejes_retirados = cobertura_coste, coherencia, versatilidad
-->
```

| declared | compared against |
| --- | --- |
| `version` | `examples/metrics.json` → `version` |
| `capacidad` | `docs/operations/real-progress.md` → the `CAPACIDAD:` line |
| `puerta` | `scripts/verify.sh` → `STEP_TOTAL`, `STEPS_DE_RUST`, `STEPS_DE_PYTHON`, derived |
| `ultima_regla` | `scripts/check-rules.py` → the highest `regla N` |
| `ejes_retirados` | the axis artifacts' `entra_en_la_formula` |

**Comparing against the tree, not against another document, is the whole point.** A check that
compares two documents agrees with whichever one is wrong; a check that reads `metrics.json` and
`verify.sh` cannot drift with the prose.

## 3 · The three failures it produces, demonstrated

Injecting `capacidad = 70.45` and `ultima_regla = R215` turns the step red with **two distinct
failures naming both figures**, plus the document's own internal contradiction:

```text
x regla 216: el documento del agente describe otro arbol
    el documento dice capacidad `70.45` y `real-progress.md` dice `70.43` (R216.2)
    el documento declara `R215` como ultima regla y el registro llega a `R216` (R216.2)
    la ultima regla listada es `R216` y el bloque `estado` declara `R215` (R216.3)
```

Green on restore. **A document check that has never been seen failing cannot be distinguished from a
check that does not read the document.**

## 4 · The shape, and why it is enforced

The step also enforces **≤ 14 KiB** on the file as committed (LF-normalised). The document is
injected whole into every session; a memory document that grows without bound stops being read. The
cap is what forced a real editorial decision this round, and it is worth recording how it was
resolved:

- The file was **15 749 bytes** and had to lose **~1 900**.
- Listing all **176** rules one per line — which §7 T30 of the round asked for — costs about
  **14 KiB** on its own. **The cap and a complete listing are arithmetically incompatible.**
- Resolution: the document lists the rules that govern, and **R180–R210 are read from the register**
  with the sentence the round's own §4 uses — *a paraphrased rule is an invented rule*. The register
  remains authoritative and is one command away.

This is published rather than hidden because it is exactly the class of thing this round exists to
catch: **a document claiming completeness it does not have.**

## 5 · What does not change

- **Capacity is unchanged at 70,43.** No formula logic is touched.
- **No axis moves.** The four verdicts are published as they are.
- **The seal of 103-bis is untouched**, and the open items are **inherited, not consumed**: the round
  distributes them and the next one is 104.

## 6 · Cost

**0 generations.** The check reads five files that already exist and runs in about 200 ms.

## 7 · The general rule this leaves behind

**A figure that is published without a gate expires in three rounds.** The repository already knew
this for `docs/verify.md` (round 98) and for the formula itself (rounds 87, 94, 103). R216 moves the
same lesson onto the one document that had been exempt from it, on the grounds that it was «only
instructions».
