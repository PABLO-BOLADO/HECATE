# ADR 0221 · The neck was the aggregation, and the axis does not move

- **Estado:** Aceptado
- **Fecha:** 2026-11-14
- **Ronda:** 96 · phase 6 (T63–T70)
- **Reglas:** R78 (four axes), R82 (superiority is by construction, no global `artefacto` verdict),
  R103 (two deltas), R106 (only ablation validates composition), R121 (the weight is not
  redistributed), R126 (every axis declares its resolution), R164 (no wiring without positive net),
  R169 (the ablation names the mechanism)
- **Relacionado:** [0211](0211-el-eje-mide-empate.md) (the axis measures a tie),
  [0206](0206-condicion-con-rampa.md) (the condition uses the ramp),
  [0220](0220-dos-condiciones.md) (the two conditions), [0186](0186-rules-must-govern.md)

## 1 · The three rounds that named the neck wrong

| round | what it said the neck was | what it measured |
| --- | --- | --- |
| 94 | **the bank**: eight paired tasks, and with eight only eight of eight gives `p < 0,05` | 8 tasks, 3–5 split |
| 95 | **not the bank**: on 140 tasks the split is 11–11 and `p = 1,0` | 140 tasks, tie |
| **96** | **the aggregation** | five strategies against their ablation, **0 of 5 beat the router** |

Three rounds, three different answers, each one measured. The first two were true statements about
the sample; neither was the cause. **This round measures the mechanism itself**, which is the only
one of the three that can be fixed by writing code.

## 2 · The table, which is the whole finding

| strategy | composes | tissue | router | advantage | `p` | tokens |
| --- | :---: | ---: | ---: | ---: | ---: | ---: |
| `seleccion` (ablation) | no | 11 | 11 | **+0** | 1,0 | 2 366 |
| `consenso_numerico` | yes | 10 | 10 | **+0** | 1,0 | 2 459 |
| `consenso_textual` | yes | 11 | 11 | **+0** | 1,0 | 2 381 |
| `union_corroborada` | yes | 8 | 19 | **−11** | 0,0522 | 1 879 |
| `fusion_conclusion` | yes | 7 | 14 | **−7** | 0,1892 | 7 442 |

**The strategy that composes and the strategy that selects tie; the two that compose for real lose.**
The cause is named — `composicion` — and the verdict is *«sin efecto: componer no bate a elegir»*
(R169). Nothing is wired: there is no positive net to wire (R164).

## 3 · The defect the phase found while doing T67

**The five strategies do not share a denominator.** Their discordant counts run from **20 to 27**,
because each aggregation answers differently and therefore disagrees with the router on different
tasks. Comparing the **raw advantage** between them is invalid, and ordering by it would give the
opposite reading as soon as the denominator moves.

That is round 78's lesson — *a ratio whose denominator is chosen after seeing the numerator gives the
opposite answer* — in its smallest form, and it was found by writing the comparison down rather than
by reading it. What is comparable is **`estado`**, which is a proportion, and the document publishes
both columns **with the warning attached** instead of a table that reads as if the counts were
comparable.

## 4 · The decision

1. **No axis moves, and that is published as the result.** Capacity opens and closes at **69,27**;
   the capacity axis stays at **0,5000**; the other three stay where they were.
2. **The neck is named in the canonical artifact**, with its table, so that the next round does not
   have to guess which of the three candidates to attack.
3. **Σ minimum steps = 0,6727 < 2,00 = R38.** A minimum step in each axis does not pay a minor. The
   capacity axis pays **0,2727** per step and has a ceiling of **3,0000** that requires winning
   **all 22** discordant tasks.
4. **No global `artefacto` verdict** (R82). The theorem is not refuted: what this round measures is
   that **the implementation does not realise it**, which is a different statement with a different
   fix.

## 5 · What this round does not claim

- **It does not claim the tissue cannot win.** It claims that **five specific compositions** do not
  beat selection on this bank, with those figures.
- **It does not claim progress.** `Δ` against the release is **+0,00** and against the base of R38 is
  **+0,35**, and both are published (R103) because one alone flatters.
- **It does not wire anything** (R164).

## 6 · How it is verified

```bash
.venv/Scripts/python.exe scripts/ejes-v96.py            # regenerates both artifacts
.venv/Scripts/python.exe scripts/check-rules.py --solo-ablacion-nombrada   # step 147
.venv/Scripts/python.exe scripts/compute-capacity.py --json                # 69.27
```
