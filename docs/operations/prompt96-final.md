# Round 96 · closing · «the tissue wins, or it is said that it cannot»

> **Prompt 96.** Base `v4.3.13` · capacity at open **69,27** · R38 objective **70,92**.
> **86 tickets in 9 phases** (the prompt declares 88 and 10; the tree wins — `desacuerdo-p96.md` §4).
> **0 generations executed of the 460 declared**, and they are returned (R166).

## 1 · The closing block

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ROUND 96 · CLOSING                                                               │
├──────────────────────────────────────────────────────────────────────────────────┤
│ version emitted            : v4.3.14 (patch)                                     │
│ capacity at open           : 69,27                                              │
│ capacity at close          : 69,27                                              │
│ Δ against the previous release (v4.3.13) : +0,00                                │
│ Δ against the base of R38 (68,92)        : +0,35                                │
│ Δ of SYSTEM vs v4.1.0 (the one that counts) : −2,38                             │
│ objective 70,92            : MISSING 1,65                                       │
│ is a minor emitted?        : NO (R38)                                           │
├──────────────────────────────────────────────────────────────────────────────────┤
│ H1 margin in state, not in points : CLOSED (real 0,0492 vs published 3,9836)    │
│ H2 the tissue ties                : CLOSED (11 / 22 · cause: composicion)       │
│ H3 software does not arrive       : CLOSED (0,335 available vs 1,65 missing)    │
├──────────────────────────────────────────────────────────────────────────────────┤
│ P1 real margin 0,0492          : ✔ 0,04918                                       │
│ P2 the tissue wins ≥ 17/22     : ✗ falsified (11 of 22)                          │
│ P3 tokens ≤ +15 %              : ✗ falsified (+214,5 %)                          │
│ P4 the ablation names the cause: ✗ falsified (`composicion`, negative sign)      │
│ P5 one source keeps ≥ 1,0      : ✔ 1,9672 and 1,8590                             │
│ P6 closes < 70,92              : ✔ 69,27                                         │
│ P7 the census has a figure     : ✔ 902 of 920 docs · 6 lotes (not 40)            │
├──────────────────────────────────────────────────────────────────────────────────┤
│ tissue vs router           : 11 / 22 discordant · p 1,0 · cause `composicion`    │
│ mechanism wired            : NO (net of the bank: −11 and −7)                    │
│ calibration measured       : NO · bound 0,8 points                               │
│ translation                : 902 docs before / 902 after · checks 48 → 50        │
│ the two conditions         : release 72,6033 (crosses yes) · purchase 80,00 (no) │
│ gate steps                 : 149/149 · 149 / 144 / 142 / 137                     │
│ Rust / Python tests        : 1420 / 949                                          │
│ generations                : declared 460 · executed 0  (R166)                   │
│ ADRs new                   : 0217 · 0218 · 0219 · 0220 · 0221 · 0222             │
├──────────────────────────────────────────────────────────────────────────────────┤
│ TRIGGER MET: yes, by the second route — the table of «it cannot» is published    │
│ did it move towards the objective? no · deviation: 0,00 points                   │
│ DECISION THE ROUND LEAVES TO THE OWNER: the purchase crosses R38 (72,6033) and   │
│   does not cross condition A (80,00). His decision (ADR 0061 B). Not taken here. │
│ FIRST SENTENCE OF PROMPT 97: «The tissue does not win; the neck is the           │
│   aggregation and it is named: five strategies, 0 of 5. The question for 97 is   │
│   whether a sixth exists, and what it costs to find out.»                        │
└──────────────────────────────────────────────────────────────────────────────────┘
```

## 2 · What the round changes, and it is not the figure

**The figure does not move: 69,27 → 69,27.** That is the news and it is on the first line of the
block. What the round changes are four things, and all four have their ADR:

| # | what | figure | ADR |
| ---: | --- | --- | --- |
| 1 | **the neck was the aggregation**, not the bank nor statistical power | **0 of 5** strategies beat the router | [0221](../adr/0221-el-cuello-era-la-agregacion.md) |
| 2 | **the margin has a unit**: points, not state | **0,0492**, not 3,9836 | [0217](../adr/0217-el-margen-con-unidad.md) |
| 3 | **the two conditions, in one table** | **72,6033** crosses the release and not the purchase | [0220](../adr/0220-dos-condiciones.md) |
| 4 | **the translation has a price** | **469,0 h** measured, 1 document done | [0219](../adr/0219-publishing-in-english.md) |

## 3 · The three hypotheses, one by one

### H1 · The margin was in state, not in points — **closed**

`tareas_compuestas_resueltas` published **3,9836** and its real ceiling is **0,0656 points**. The
margin is **0,0492**, and the executed ramp gives the four rows: 0,0164 → 0,0328 → 0,0492 → 0,0656.

**The price of the error:** five rounds naming that item «the lever of the minor». It was not a lever
worth 3,98; it was one worth 0,05, and the item **cannot pay a minor even if it is perfect**.

### H2 · The tissue ties — **closed, and with the cause named**

It is not a tie without a diagnosis. It ties **because the aggregation selects instead of composing**,
and that is measured: **140 of 140** tissue answers are literally **one single cell's**; **0
syntheses**. When composition is forced for real (`union_corroborada`, `fusion_conclusion`), the tissue
**loses** (−11 and −7) and costs up to **+214,5 %** of tokens.

### H3 · Software does not arrive and hardware does — **closed, and elevated**

| route | available | crosses |
| --- | ---: | --- |
| software measured with a valid instrument | **0,335** | **no** (1,65 missing) |
| hardware (two nodes, 360 USD) | **3,3333** → **72,6033** | **crosses R38, not condition A** |

**The condition that blocked the purchase was not the release's.** They are published together and
the decision is elevated to the owner (R171.3).

## 4 · The three falsified predictions, with their table (R108)

| strategy | composes | tissue | router | advantage | `p` | tokens |
| --- | :---: | ---: | ---: | ---: | ---: | ---: |
| `seleccion` (ablation) | no | 11 | 11 | **+0** | 1,0 | 2 366 |
| `consenso_numerico` | yes | 10 | 10 | **+0** | 1,0 | 2 459 (+3,9 %) |
| `consenso_textual` | yes | 11 | 11 | **+0** | 1,0 | 2 381 (+0,6 %) |
| `union_corroborada` | yes | 8 | 19 | **−11** | 0,0522 | 1 879 (−20,6 %) |
| `fusion_conclusion` | yes | 7 | 14 | **−7** | 0,1892 | 7 442 (**+214,5 %**) |

**None is wired.** There is no positive net to wire (R164), and the one that gains the most in a single
category loses the bank.

## 5 · The budget, declared and returned (R166)

| phase | declared | executed | returned |
| --- | ---: | ---: | ---: |
| 2 · the tissue against the router | 280 | **0** | 280 |
| 3 · the two sources | 140 | **0** | 140 |
| margin | 40 | **0** | 40 |
| **total** | **460** | **0** | **460** |

**Zero, and not by accident.** The data was already on disk: `emergence-raw-v2.json` carried the 840
rows and `calidad-banco-v94.json` the 140 tasks. Spending 420 generations to re-measure what has
already been measured would have been buying the same answer twice.

## 6 · What round 97 inherits, with its figure

1. **A sixth aggregation strategy** that wins **17 of 22** discordant with `p < 0,05` and ≤ +15 % of
   tokens. Price: **280 generations**. It is the only software route left.
2. **The five translation lotes**: **854 documents**, **419,1 h** measured.
3. **The blind sheet of `creatividad`**: 20 rows waiting for a person (R125). 15 minutes.
4. **The hardware decision**, in the owner's hands: 360 USD, 108 USD/point.

**None of the four can be closed with «not applicable».** Each has an owner, a date and a criterion in
`docs/operations/backlog.md` (**9 of 15**).
