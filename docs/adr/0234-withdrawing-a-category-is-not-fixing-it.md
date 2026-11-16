# ADR 0234 · Withdrawing a category is not fixing it

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 98 (phase 5, T47–T54)
- **Rules:** R95, R123, R125, R145, R168, R179
- **Supersedes:** the round-97 handover's proposal *«if there is no signature, `creatividad` is
  withdrawn with its ADR»*. Withdrawing is not forbidden; **withdrawing so that the number goes up
  is**, and the proposal did not say which of the two it was.

## 1 · The defect

The round-97 handover proposed, if the human signature never arrives, **withdrawing `creatividad`**
with its ADR. Six categories covered out of seven gives `cobertura_de_categorias = 0,8571`. Withdraw
the failing one and the denominator becomes six: **`6/6 = 1,0000`**.

$$\Delta = (1{,}0000 - 0{,}8571) \times 0{,}02 \times 100 = \mathbf{+0{,}2858} \text{ points}$$

**Withdrawing the category that fails would have raised the figure without the system knowing
anything new.** It is the round-78 defect — the denominator chosen after seeing the numerator — in
its cheapest form: it costs one ADR and no work at all.

## 2 · What is measured

Zero generations. `examples/cobertura-denominador-v98.json`, built from
`examples/cobertura-v94.json` (the instrument) and `examples/hoja-ciega-creatividad-v97.json` (the
blind sheet). The denominator is **7**, the number of categories the bank declares.

| category | state | score | instrument ceiling | in the denominator | coverage |
| --- | --- | ---: | ---: | --- | ---: |
| codigo | covered | 0,6465 | 0,8333 | yes | 1,0 |
| conocimiento | covered | 0,4475 | 0,7500 | yes | 1,0 |
| **creatividad** | **not covered** | **0,2190** | **0,6000** | **yes** | **0,0** |
| depuracion | covered | 0,6415 | 0,6000 | yes | 1,0 |
| matematicas | covered | 0,7122 | 0,7500 | yes | 1,0 |
| razonamiento | covered | 0,4546 | 0,7500 | yes | 1,0 |
| uso_herramientas | covered | 0,4359 | 0,7500 | yes | 1,0 |

**Coverage: 0,8571.** If the failing category were withdrawn: **1,0000 → +0,2858 apparent points**,
and the artifact publishes both numbers side by side so the temptation is visible rather than
available.

## 3 · Why withdrawing would not fix anything

The decisive figure is not the score. It is the **instrument ceiling**:

| `creatividad` | value |
| --- | ---: |
| score with the six methods | **0,2190** |
| ceiling of the instrument | **0,6000** |
| threshold for "correct" | **0,7000** |
| `legible` | **false** |
| correct out of 20 | **0** |

**The ceiling is below the threshold, so no answer can be correct — not even the reference answer
itself.** A category that cannot pass is not fixed by removing it from the denominator; it is fixed
by fixing the instrument, and that is another round's work. Withdrawing would leave the 0,6000
ceiling exactly where it is and only change the divisor.

## 4 · The decision

**The category is not withdrawn.** It stays `no_cubierta`, the coverage stays **0,8571**, and the
item **does not move**. The effect on the figure is **0,0000 in all three cases**: left as it is,
withdrawn, or signed.

| case | points |
| --- | ---: |
| left as it is | 0,0000 |
| withdrawn (counted as not covered) | 0,0000 |
| signed by a person | 0,0000 until the sheet is signed |

**What undoes the zero is named, not promised**: a human signature on the 20 rows. With the labels
in place the category could be covered and the item would be worth **+0,2858**. Without a signature
it is worth zero, and that is published.

## 5 · The blind sheet, fourth round without a signature

`examples/hoja-ciega-creatividad-v97.json`, read today:

| field | value |
| --- | --- |
| `estado` | **`emitida y sin firmar`** |
| `filas_selladas` | 20 |
| `filas_etiquetadas_por_una_persona` | **0** |
| `filas_firmadas` | **0** |
| `sello_verificado` | `true` |

**R125 does not allow resolving it any other way.** The sheet is emitted, sealed and waits for a
person; the gap stays declared instead of being filled with a heuristic.

And the ingestor does refuse, demonstrated rather than asserted (T48, on copies in `%TEMP%`; the
repository is not touched):

| injected defect | ingestor's answer |
| --- | --- |
| labels written with the old seal | `el sello no reproduce: la hoja dice a1ff3099… y da cd6fb106…` |
| valid labels, no `persona` | `20 fila(s) sin persona … la etiqueta humana no la pone el sistema (R125)` |

Both exit with `rc=1`. **The first run of this demonstration was a false positive**: it went red
because the copied script had a `SyntaxError`, not because the ingestor refused. Catching that is
the difference between a demonstration and a decoration.

## 6 · R179, and what it enforces

`--solo-cobertura-denominador`, **step 157** of the gate:

1. **The denominator is the one the bank declares**, not the number of survivors. A withdrawn
   category **counts as not covered** and stays in the denominator.
2. **Every withdrawal carries its ADR** and its **three figures**: the category's score, the
   instrument's ceiling, and the coverage **before and after** — which have to be **the same**.
3. **The published coverage reconciles with `covered / total`**, counting withdrawals as not
   covered.
4. **Nobody withdraws a category in the same round they measure its coverage.**
5. **The blind sheet is not filled in by the system**: the artifact publishes how many rows a person
   labelled, and if it is zero it says so.

**Seven reds demonstrated** in `scripts/rojo-reglas-v98.py`, each restored byte for byte: lowering
the denominator, withdrawing without an ADR, withdrawing without the three figures, a withdrawal that
raises the coverage, withdrawing in the measurement round, a coverage that does not reconcile, and a
blind sheet filled in by the system.

## 7 · What this ADR does not say

- **It does not say the category must stay forever.** It says that withdrawing it **does not pay**,
  so withdrawing it is a decision about scope, not about capacity — and if a future round withdraws
  it, the coverage will still read **0,8571**.
- **It does not say the category is well measured.** It says the opposite: the ceiling is 0,6000
  against a threshold of 0,7000, so the instrument cannot certify it either way.
- **It does not close the gap.** The gap is closed by a person with fifteen minutes and a pen, and
  the repository can only emit the sheet and refuse to accept anything else.

**Step 157.** The four numbers travel together: **157 / 152 / 150 / 145**.
