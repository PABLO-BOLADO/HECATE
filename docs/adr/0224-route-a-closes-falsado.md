# ADR 0224 · Route A closes `falsado`: the composition converts, and paying for it in tokens cancels the gain

- **Estado:** Aceptado
- **Fecha:** 2026-11-15
- **Ronda:** 97 · phase 2 (T17–T28)
- **Reglas:** R97, R106, R143, R164, R167, R169, R172, R174
- **Política aplicada:** [ADR 0223](0223-the-arithmetic-of-the-minor.md) · [ADR 0218](0218-la-etiqueta-era-la-que-mentia.md)

## 1 · The route, and the bar it was given

[ADR 0223](0223-the-arithmetic-of-the-minor.md) §3 named route A and fixed its closing criterion
**before anything was measured**:

> **A · non-destructive composition** — preserve the pool's hits **and convert ≥ 7 of the 11** that
> only the router gets, i.e. **≥ 18 of 22**. **Round 97.** If it fails, route D enters into force.

**R174.2 says a route that does not meet its criterion on its date closes `falsado` with a table.**
This is that table.

## 2 · The defect the phase set out to fix, with its mechanism

`union_corroborada` requires **two** cells to say a fragment before it enters the answer. Measured on
the 22 discordant tasks of round 96:

| what | figure |
| --- | ---: |
| converts from the router | **0** of 11 |
| loses from its own | **4** of 11 |

**The mechanism is a discard rule**, not a fragment problem. A correct answer stated by one cell and
not by the other two does not enter, and the answer of the cell that had it is thrown away. That is
why the round's hypothesis was *code*, not *another strategy*: the filter has to stop filtering.

## 3 · The strategy that was built

**`preservacion_sin_descarte`**, in `python/hecate/runtime/agregacion.py`:

1. The answer of the **most confident cell enters entire** — so no discard rule can remove the
   conclusion the judge reads.
2. From the others, **only the sentence the base does not already say** enters — so what they know
   and the base does not still arrives.
3. Nothing is repeated, so the token cost is the minimum that (1) and (2) allow.

**The property is tested, not asserted.** `TestPreservacionSinDescarte` in
`tests/python/test_agregacion.py` asserts, over three different inputs, that **the base cell's text
appears as a substring of the output** (R172.1). Twelve tests, all green.

## 4 · The measurement, on the intersection

**Counted on the same 22 tasks of round 96** (R167). A new strategy produces its own discordant set —
36, not 22 — and dividing by 36 to compare against an 11/22 picks the denominator after seeing the
numerator.

| estrategia | convierte | pierde | estado/22 | Δ eje | tok × | Δ tokens | **neto** | capacity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `seleccion` (ablation) | 0 | 0 | 0.5000 | +0.0000 | 1.00 | — | — | 69.27 |
| `consenso_numerico` | 1 | 1 | 0.5000 | +0.0000 | 1.04 | −0.0477 | −0.0477 | 69.22 |
| `consenso_textual` | 0 | 0 | 0.5000 | +0.0000 | 1.00 | −0.0000 | −0.0000 | 69.27 |
| `union_corroborada` | 0 | 4 | 0.3182 | −1.0909 | 0.59 | +0.2890 | −0.2890 | 68.98 |
| `fusion_conclusion` | 5 | 7 | 0.4091 | −0.5455 | 4.89 | −1.4532 | −1.4532 | 67.82 |
| **`preservacion_sin_descarte`** | **9** | **3** | **0.7727** | **+1.6364** | **4.93** | **−0.9094** | **+0.7270** | **69.9970** |

`examples/preservacion-v97.json`, `0` generations of the **280** declared and **280 returned** (R166).

## 5 · What was met, and what was not

| # | criterion | measured | veredicto |
| --- | --- | ---: | --- |
| **P2** | preserves ≥ 90 % of its own hits | **72.7 %** (3 of 11 lost) | **falsada** |
| **P3** | converts ≥ 7 of the router's 11 | **9** | **cumplida** |
| **P4** | tokens ≤ +15 % | **+393 %** (×4.93) | **falsada** |

**P3 is the one that pays and it was met.** Nine conversions out of eleven is above the bar of seven,
and the power says so before anybody interprets it: a coin does 9 of 11 **6.54 %** of the time
(two tails), and 7 of 11 **27.44 %**. The conversion is not a coincidence.

**And it still does not pay.** The item `tokens_por_tarea` has state `15 / tok`. Multiplying the
tokens by **4.93** moves that state from **0.3803** to **0.0772**, which is **−0.9094 points**. The
axis adds **+1.6364**; the token item takes **−0.9094**; the net is **+0.7270**, and the capacity
lands at **69.9970** — below 70.92.

**Preserving ties; converting pays; and converting by carrying three cells' content pays for itself
out of the same formula.** That is the finding.

## 6 · Why it is not wired

**R164**: a lever measured on a subset is not wired without the net of the whole bank and its sign.
**R143**: verbosity is a lever **with a control**. Here the net is **positive but insufficient**, and
the control is the token item, which is exactly the one that cancels it.

**Wiring it would also require R83 and the lesson of prompt 62**: a strategy that wins in a JSON
artifact and does not change what the binary answers has moved nothing. The composition is in
`agregacion.py` — the module the node already imports — **but it is not on the request path**, and
this ADR does not put it there.

**The honest statement is:** the mechanism works and it is not worth its cost. Both halves travel
together, and publishing only the first would be round 95's defect with a different subject.

## 7 · The defect of method this phase caught in its own numbers

The first run divided by the strategy's **own** discordant count (36) instead of 22, and that gave
**`estado 0.8889`** and **"it crosses: 71.60"**. It looked exactly like the round finding its minor.

**It had not.** The axis compares **the same 22 tasks** or it is not the same axis (R167). Published
with the wrong denominator, the round would have declared a minor on a denominator chosen after
seeing the numerator — the error of round 78, which cost a full round and the rewrite of the coverage
rule.

**The defence, now built into the artifact:** `denominador_declarado_antes_de_medir`, a field R172
requires and whose absence turns step **151** red.

## 8 · What enters into force

**Route A closes `falsado`.** Per [ADR 0223](0223-the-arithmetic-of-the-minor.md) §4 and R174.2:

**Route D — the hardware — enters into force without being postponed again.** Two physical nodes,
**360 USD**, `nodos_fisicos` 3 of 3, **+3.3333 points → 72.6033**, with **+1.6833 of margin over
R38**. It crosses the release and **does not** cross the purchase condition (**80.00**, short by
**7.3967**); both rows go in the same table (R171) and the decision is the titular's.

**Round 98 cannot open with "one more strategy".** R174.3 forbids naming the same route twice in a
row without a new criterion, and this round measured the mechanism to the end. A sixth composition
would need a **new criterion**, not a new name.

## 9 · The debt this ADR leaves, with its price

| what | state | price |
| --- | --- | --- |
| `preservacion_sin_descarte` | implemented, tested, **not wired** | wiring it would need a cheaper output format: **×1.15 tokens**, i.e. **−0.66 points** of reduction |
| the token item | the real constraint on any composition | **1.8590 points** of margin, and every conversion spends it |
| the pool | 71 of 140 tasks no cell resolves | route B, `propuesta_con_ADR` |

**The composition is not a failure of the tissue; it is a measurement of its price.** The theorem —
sum + interstice — is untouched (R82): what this round measured is **how much of the interstice
manifests today**, and the answer is *a lot of behaviour and too many tokens*.

---

*ADR 0224 · round 97 · 2026-11-15 · route A `falsado` with its table · route D enters into force ·
capacity 69.27 → 69.9970 by the mechanism alone, which is not enough.*
