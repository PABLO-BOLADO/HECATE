# Phase 4 · The decision with a date — closing record

> **Round 97 · PROMPT 97.** T39–T48. Rules R38, R73, R91, R103, R125, R171, R174.
> **Zero generations**: this phase measures nothing new, it publishes what phases 2 and 3 measured.
>
> Verification: `python scripts/check-fase.py 4`

## 1 · What the phase asked, in one line

Put the two conditions in the same table, decide what happens to each of the four routes **with a
date**, and elevate the only decision that is not the round's — without opening a fifth software route.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T39** | cerrado | `examples/dos-condiciones-v97.json` | the two conditions with this round's figure | **70,92 ✔ · 80,00 ✘** with **72,6033** |
| **T40** | cerrado | `examples/dos-condiciones-v97.json` | what the purchase does **not** unlock | the purchase condition itself: short by **7,3967** |
| **T41** | cerrado | `docs/adr/0224-route-a-closes-falsado.md` | route A's state at the close of phase 2 | **`falsado`** · net **+0,7270** → 69,9970 |
| **T42** | cerrado | `docs/adr/0225-the-pool-was-the-ceiling.md` | route B's state | **`propuesta_con_ADR`** · 2 of 71, `p = 1,0000` |
| **T43** | cerrado | `examples/hoja-ciega-creatividad-v97.json` | the blind sheet, emitted and sealed (R125) | seal `a1ff3099…` · **0 of 20 signed** |
| **T44** | cerrado | `examples/dos-condiciones-v97.json` | what the axis would give with the 71 resolved | **71,5603** — crosses, and is **1,0430 below** the nodes |
| **T45** | cerrado | `examples/dos-condiciones-v97.json` | the artifact of R171 | 2 rows · ceiling executed · 4 routes |
| **T46** | cerrado | `docs/adr/0226-the-decision-with-a-date.md` | R174 applied: the elevated decision | elevated to the titular · **2026-11-15** |
| **T47** | cerrado | `docs/adr/0224-route-a-closes-falsado.md` | the software route closes or extends, with a date | closed **`falsado`** in phase 2; §10 records why |
| **T48** | cerrado | `docs/operations/backlog.md` | the backlog in ≤ 15 with owner, date and criterion | **11 of 15** · `V97-1`, `V97-2` |

## 3 · T39 and T40 · the two conditions, and what the purchase does not unlock

| condition | requires | today | with the purchase |
| --- | ---: | ---: | ---: |
| **release** (R38) | **70,92** | 69,27 | **72,6033** ✔ |
| **purchase** (ADR 0061 A) | **80,00** | 69,27 | **72,6033** ✘ |

`72,6033 >= 70,92` (margin **+1,6833**) and `72,6033 < 80,00` (short by **7,3967**). **The exact
sentence travels in the artifact**, not only in the prose.

**What it does not unlock** is the purchase condition, and saying it plainly matters: the nodes do not
authorise the next purchase and do not close the hardware debt. **They unlock the release and only the
release.**

## 4 · T41 and T42 · two routes closed by measuring, not by opinion

**Route A · `falsado`.** It converts (**9 of 11**, P3 met with a two-tailed bound of **6,54 %**) and it
pays for it: **×4,93 tokens** in the same formula, worth **−0,9094** points, so the net **+0,7270**
leaves capacity at **69,9970** — short by **0,9226**. Preserving ties; converting pays; converting by
dragging three cells charges itself. Nothing is wired (R164: no net with the right sign).

**Route B · `propuesta_con_ADR`.** `modelos_distintos` = **3** satisfies the first half of the
criterion and the second half fails: the candidate resolves **2 of the 71** where its own base rate
predicts **23,8** (`p = 1,0000`, minimum detectable **31**). The proposal names a **family absent from
the pool**, not another size — which is what R174.3 requires of a route revisited.

## 5 · T43 · the blind sheet, emitted and sealed, and **not filled**

The sheet carries the 20 `creatividad` rows with their three empty fields. The seal is **recomputed
before writing** and must equal the one published in round 95 — `a1ff3099…` — because **the rows are
the same**: resealing after seeing a result would not be blind (R72).

**0 of 20 rows are signed by a person, and that is the state.** R125's whole point is that the system
does not put the label; filling it here would turn a measurement into the agent's opinion and would
charge a route that has paid nothing.

## 6 · T44 · the software ceiling, computed for the first time

If the **71** tasks nobody resolves were resolved on the tissue's side, the axis would go from **11 of
22** to **82 of 93**:

| | today | with the 71 |
| --- | ---: | ---: |
| tissue-only wins | 11 | **82** |
| discordant | 22 | **93** |
| axis state | 0,5000 | **0,8817** |
| points | +0,0000 | **+2,2903** |
| capacity | 69,2700 | **71,5603** |

**The perfect software crosses** — by **+0,6403** — and **nobody had computed it**. It also settles the
elevation with a third figure nobody had put next to the other two: **71,5603 < 72,6033**. Even a
mechanism that invented what six cells do not know pays **1,0430 less** than two physical nodes.

**And it is not reachable**: the best cell resolves **2 of the 71**.

### The ceiling is now executed, not trusted

The figure was published by hand in earlier rounds and nothing recomputed it. `_revisa_el_techo()` in
`scripts/check-rules.py` (inside step 149) now derives `delta_puntos = (82/93 − 0,5) × 6` from the
artifact's own numbers, checks `capacidad = capacidad_hoy + delta`, and checks that the *"pays less than
the purchase"* sentence is arithmetically true. **Three reds** demonstrate it, each failing for its own
reason:

| red | message |
| --- | --- |
| `delta_puntos` typed by hand as 3,5 | `el techo publica delta 3.5 y su formula da 2.2903 sobre 82 de 93` |
| the ceiling saying it pays **more** | `dice pagar 1.043 menos que la compra y son -1.043` |
| no `quien_decide` | `no declara quien decide: la ronda no puede tomar la decision (R171.3)` |
| purchase lowered to 72,60 | `la condicion de compra vale 72.6 y son 80.0: no se rebaja` |

## 7 · T46 and T47 · the elevation, and the ADR the prompt moved

**The decision is elevated to the titular, dated 2026-11-15**, in
[`0226`](../../adr/0226-the-decision-with-a-date.md). The round **does not recommend buying** and does
not recommend not buying: it publishes the two conditions and the four routes.

**T47 closes citing `docs/adr/0224-route-a-closes-falsado.md`, which exists since phase 2.** The prompt
assigns that ADR to phase 4; the tree wrote it in phase 2 because route A's figure appeared there and
an ADR written before its own phase is not a defect — a date that arrives early is the opposite of the
one that never arrives. **Nothing is renumbered** (R123: one concept, one figure), and phase 4's own
content goes to **0226**.

## 8 · T48 · the backlog, from 9 to 11 of 15

Two debts enter with owner, date and closure criterion, and **neither is the same route twice**
(R174.3):

| id | what | closes when | deadline |
| --- | --- | --- | --- |
| `V97-1` | a model of a **family absent from the pool** (7B Mistral or Phi) | resolves **≥ 1 of 71** with `p < 0,05` | round 99 |
| `V97-2` | the composition that **already converts** takes **×4,93 tokens** | converts ≥ 7 of 11 with **≤ +15 %** of tokens | round 98 |

**A third round of "one more aggregation strategy" is not opened.** Five have returned zero, and R174.3
exists because a route named twice without a new criterion is a way of never closing anything.

## 9 · What the phase leaves

**One live route, one route that needs a person, and two closed with their tables.** Capacity **opens
and closes at 69,27**: no route crossed, so **nothing is charged**.

The figure that makes the elevation honest is new and uncomfortable: **even perfect software pays less
than the hardware** (71,5603 vs 72,6033), and the hardware does **not** buy the next decision either
(short of 80,00 by 7,3967). Both conditions, both ceilings, and the titular's name — that is the whole
of this phase.

---

*Round 97 · phase 4 · 10 tickets · ADR 0224 (phase 2) and ADR 0226 · capacity 69,27, unchanged.*
