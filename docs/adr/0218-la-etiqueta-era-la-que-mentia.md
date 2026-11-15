# ADR 0218 · The two sources were not retired: the label was the one lying

- **Status:** Accepted
- **Date:** 2026-11-14
- **Round:** 96 · phase 3 (T29–T40)
- **Rules:** R84 (three-component judge), R96, R123 (one concept, one figure), R126 (declared
  resolution), R136 (no item is fed by a retired instrument), R138 (instrument and system are
  separated), R145 (the rule runs in the round that debuts it), R165 (the effective formula travels
  with the figure), R169 (new)
- **Related:** [0174](0174-no-retired-instrument.md) (the seven declared items),
  [0190](0190-retired-instruments-charged.md) (the two that were charged),
  [0113](0113-multi-component-judge.md) (the three-component judge),
  [0217](0217-el-margen-en-estado.md) (the round that put the bar in the code),
  [0206](0206-condicion-con-rampa.md) (the condition is derived from the ramp)

## 1 · What was asked

Phase 3 asked to re-measure `calidad_del_banco` and `tokens_por_tarea` with the three-component judge
**including the calibration**, and to publish them with `fuente_retirada: false` or with the drop.

The prediction written before measuring (P5) was:

> the two re-measured sources give `fuente_retirada: false` and **at least one** keeps **≥ 1,0** of
> margin.

## 2 · What came out: nothing had been retired

The formula published, for both items:

| item | `instrumento_de_la_fuente` published | `fuente` published |
| --- | --- | --- |
| `calidad_del_banco` | *1-component judge (all-MiniLM-L6-v2, cosine, cut 0,7)* | `calidad-banco-v94-analisis.json` |
| `tokens_por_tarea` | *original generation of v3.6.0, NOT repeated* | `calidad-banco-v94-analisis.json` |

And the artifact the formula names in `fuente` is produced by `scripts/analiza-banco-v94.py`, where
exactly two lines decide:

```python
juez = TaskJudge()  # linea 190: el juez del ADR 0113, el vigente
veredicto = juez.puntuar_una(...)  # linea 63: sin `calibracion=`
```

**The one-component cosine judge does not appear anywhere on the path that produces the 0.5082.** And
neither does the "original generation of v3.6.0": the 39.44 tok comes from the 140 tasks with the v94
contract declared.

The two texts are not out of date: **they were never compared against `fuente`**. They come from
`PROCEDENCIA`, a table written by hand in `compute-capacity.py` that describes **where the item was
born** (rounds 57 and 51). `fuente` says where it reads today. The two fields travel in the same JSON
and nobody compares them.

It is the pattern of ADR 0186 —*a control that exists and does not govern*— with a label instead of a
number. And it weighs more than a number, because `fuente_retirada` is **exactly** what R136 looks at:
a false label here makes the rule watch an exception that no longer exists and stop watching the one
that does.

## 3 · The missing component, and its measure

The calibration **cannot be added to that artifact**: it is per-batch and it requires confidences
declared per task. The item's dump (`calidad-banco-v94.json`, 280 generations) **does not carry
`confianza`**, and the product does not declare it in the response.

What can be measured is what the component is worth, on the only dump with confidences and **over the
same number of tasks**:

| combination | score | Δ |
| --- | ---: | ---: |
| without calibration (2 of 3, like the item) | 0,487012 | — |
| with calibration (3 of 3) | 0,526539 | **+0,039527** |

Source: `examples/emergence-raw-v2.json`, cell `qwen2.5-3b`, 140 tasks; published in
`examples/calidad-v90.json`.

**The sign is published: the item is under-declared.** A conservative item is not an inflated item,
and telling them apart is half the work.

**And it is not charged.** Charging it means changing the dump, and that changes the policy and the
generation contract at the same time: another system (R14, R123). The honest route is a contract in
which the product declares confidence; that is `propuesta_con_ADR`, not an estimated number (R124).

## 4 · The decision

> **The two `PROCEDENCIA` labels are corrected. `calidad_del_banco` and `tokens_por_tarea` become
> `fuente_retirada: false`, with the measurement round their `fuente` declares (94) and the
> instrument their producer actually executes.**

| item | round before | round now | instrument now | value | margin (points) |
| --- | ---: | ---: | --- | ---: | ---: |
| `calidad_del_banco` | 57 | **94** | TaskJudge, 2 of 3 (calibration shared out) | 0,5082 | 1,9672 |
| `tokens_por_tarea` | 51 | **94** | v94 contract with declared `sha256`, 140 tasks | 0,380325 | 1,859025 |

**No value moves.** Capacity stays at **69,27** and the delta is **+0,00**. Correcting a provenance is
not earning a point, and reading it as one would be R123 under another name.

## 5 · What the correction uncovers, and it is the important part

Once available, the two items enter the board by their `margen_puntos`, and the board says something
none of the five previous rounds said:

| available item | margin (points) | condition |
| --- | ---: | --- |
| `nodos_fisicos` | 3,3333 | **buy hardware** (condition B of ADR 0061, 360 USD) |
| `capacidad_solo_tejido` | 3,0000 | the tissue must win 17 of the 22 discordant ones (today 11) |
| **`calidad_del_banco`** | **1,9672** | **none** |
| **`tokens_por_tarea`** | **1,8590** | **none** |
| `tareas_compuestas_resueltas` | 0,0492 | ceiling 0,0656: it cannot pay a minor even by being perfect |

What is missing for R38 is **1,65** points. **Two margins with no condition beat that on their own**,
and they had spent three rounds off the board because a hand-written label said their instrument was
retired.

**The conclusion that is reopened (R158):** rounds 88–94 named `tareas_compuestas_resueltas` as "the
item for the minor". It had 0,0492 points of margin. Meanwhile the board was hiding 1,9672 and 1,8590
with no condition. **The named item was not the smallest because it was the only one: it was the only
one still visible.** This conclusion is published with its price —no figure of the round goes up— and
declared superseded.

## 6 · What is NOT done

1. **No value is moved.** Neither the 0,5082, nor the 0,380325, nor `META_TOKENS` (15,0), nor the
   "solved" cut (0,70).
2. **The calibration is not estimated.** There are no confidences in the item's dump and none are
   invented.
3. **The available margin is not charged as progress.** That the margin exists is not that it has
   been earned; the board says so in its own reading, now **derived** and not written by hand.
4. **No threshold is lowered** to make the correction look like an improvement (R169.4).

## 7 · A defect found along the way, fixed in the same ADR

The sentence the board published as `lectura` was fixed text with two computed numbers inside:

> «…el unico que los supera solo es `nodos_fisicos`, y exige comprar hardware.»

When the two labels were corrected that sentence **kept saying the same thing** while the artifact
itself listed three more items above 1,65. A statement the board contradicts three rows above would
have travelled as the board's reading.

It is round 95's defect —*a number that moves and a sentence that does not*— with prose instead of a
figure. Now `lectura` is **built** from the rows: how many available there are, which ones beat on
their own what is missing, and which ones require a condition. A sentence that is not recomputed
cannot be told apart from one written by hand.

## 8 · R169, the rule this phase debuts

`scripts/check-rules.py --solo-ablacion-nombrada`, step **147** of `verify.sh` (the four numbers move
to **147 / 142 / 140 / 135**). It requires four things:

1. Five strategies, one of them the ablation, **in the same session** (R3).
2. **The seven categories** in every strategy, with `n`, `tejido` and `router`: a half-built table is
   read whichever way is convenient.
3. If the tissue does **not** win, `causa_nombrada` is mandatory and **"not applicable" does not
   count** (R169.3).
4. **`umbral_de_resuelta = 0,70`**: if anyone lowers it so that a strategy passes, the step turns red.
   It is the only way for R169.4 to govern instead of being a sentence.

The red is demonstrated: emptying `causa_nombrada` and lowering the threshold to 0,60 takes the step
down, and it is restored.

## 9 · What remains open, with a name

- **A contract in which the product declares confidence per task**, which is the only thing that
  would allow charging the 20 % of calibration into the item. Without that contract, the item is
  measured with two of three and that is said.
- **The ceiling of `calidad_del_banco` is not 1,0 in practice**: no system gets all 140 right. Its
  1,9672 margin is the theoretical maximum, and publishing it as reachable would be round 95's error
  the other way round. It is published as a margin, not as a promise.

## 10 · How it is checked

```bash
python scripts/formula-v96.py                            # the judgement, with 0 generations
python scripts/margenes-v96.py                           # the board, with the derived reading
python scripts/compute-capacity.py --json | grep fuente_retirada
python scripts/check-rules.py --solo-ablacion-nombrada   # R169
python scripts/check-rules.py --solo-margen-con-unidad   # R168, still green
```
