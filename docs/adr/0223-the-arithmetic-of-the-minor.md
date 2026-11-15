# ADR 0223 · The arithmetic of the minor, and the two routes

- **Estado:** Aceptado
- **Fecha:** 2026-11-14
- **Ronda:** 97 · phase 0 (T1–T8)
- **Reglas:** R38, R73, R103, R126, R168, R171, R172, R173, R174
- **Política aplicada:** [ADR 0216](0216-what-a-minor-needs.md) · [ADR 0220](0220-dos-condiciones.md) · [ADR 0222](0222-release-decision.md)

## 1 · What the handover promised

`docs/operations/traspaso-p96.md` §5 says, verbatim:

> *"software projected (the axis at 17 of 22): 71,19"*

It is a **promise on the wrong side of the line**. Round 96 measured the axis at **11 of 22**, found
that no aggregation strategy beats the router, and left the projection in the handover as the thing
that would have paid. The projection is the only number in that handover that points at a minor.

**A projection nobody checks is a projection that gets inherited.** This ADR exists to check it
before the round spends 420 generations trying to reach it.

## 2 · What the arithmetic says

The axis pays, with weight `0.06` over `22` discordants:

$$\Delta = \left(\frac{g}{22} - 0{,}5\right)\times 0{,}06 \times 100 = \left(\frac{g}{22}-0{,}5\right)\times 6$$

| victories `g` | state | **Δ points** | capacity | crosses 70.92? |
| ---: | ---: | ---: | ---: | :---: |
| 11 (today) | 0.5000 | 0.000 | 69.27 | no |
| 14 | 0.6364 | +0.818 | 70.09 | no |
| **17** | 0.7727 | **+1.636** | **70.9064** | **no — short by 0.0136** |
| **18** | 0.8182 | **+1.909** | **71.1791** | **yes** |
| 20 | 0.9091 | +2.455 | 71.73 | yes |
| 22 | 1.0000 | +3.000 | 72.27 | yes |

```bash
$ .venv/Scripts/python.exe -c "print(round(69.27+(17/22-0.5)*6,4), round(69.27+(18/22-0.5)*6,4))"
70.9064 71.1791
```

**The handover's 71.19 belongs to 18 of 22, not 17.** At 17 the round lands at **70.9064** and
**misses by 0.0136** — one part in five thousand, which is exactly the size of error that gets
papered over at the end of a long round by a threshold that "rounds to" the target.

**And the error went in the direction that is not noticed:** it promised *more* about a number that
*almost* arrives. A promise of less would have been caught in the phase that wrote it.

## 3 · What closes, and when

| route | what it needs | real ceiling | closes | verdict if it fails |
| --- | --- | ---: | --- | --- |
| **A · non-destructive composition** | preserve the 58 pool hits **and** convert 7 of the router's 11 | **+0.82 to +1.91** | **round 97** | `falsado` **with a table**; route D enters into force |
| **B · the pool** | one cell with a **different model** | **1.9672** (via the note) | 97–98 | `propuesta_con_ADR` with its download and its cost |
| **C · the human signature** | one person, 20 rows | **+0.2858** | 97 | the gap stays open (R125) |
| **D · the hardware** | 2 nodes, 360 USD | **+3.3333 → 72.6033** | owner's decision | — |

**Route A carries the round's closing criterion: 18 of 22.** Not 17. The criterion is written in
`docs/operations/rutas-v97.md` with its date and its `que_pasa_si_falla`, because **R174** says a
software route without those three fields is not a route but a way of postponing a decision.

**Preserving is not enough, and this is the part that has to be said out loud.** The pool's material
resolves **58 of 140**; the router resolves **58 of 140**. A composition that only *preserves* the 58
**ties** the router. It does not win. To reach 18 of 22, the mechanism must **convert 7 of the 11
tasks that today only the router gets** — and a coin does 7 of 11 **27.44 %** of the time (R73,
`prompt97-baseline.md` §4). **The conversion crosses the number; it does not by itself constitute
evidence.** Those two facts travel separately in this round.

## 4 · What happens if route A fails (R174)

**If phase 2 does not convert at least 7 of the router's 11, route A closes `falsado` with its table
and route D enters into force without being postponed again.**

That sentence is the whole point of R174, and it is written here, **before** the measurement, so that
it cannot be renegotiated after it. The chain is:

1. `examples/preservacion-v97.json` publishes `destruidos`, `creados` and `preserva_los_aciertos` for
   every strategy (R172). A strategy with `destruidos > creados` is `regresiva` and is **not wired**,
   even if it wins in some category.
2. If no strategy converts 7, `rutas-v97.md` marks route A `falsado` with its table (R51), and
   `prompt97-final.md` publishes it as the round's result.
3. **Route D enters into force**: 2 physical nodes, **360 USD**, `nodos_fisicos` 3 of 3,
   **+3.3333 points → 72.6033**, with a **+1.6833 margin over R38**.
4. The decision is elevated to the titular with the two conditions in the same table (R171) and **the
   purchase condition is not lowered** (R171.4): `80.00` and `70.92` live in `check-rules.py`, not in
   the artifact being checked.

**What happens if route A succeeds**: it is wired into `crates/core/hecate-node/src/ingress.rs` — the
bar is in the code, not in the document (the lesson of prompt 62) — and measured again through the
binary. A strategy that wins in a JSON artifact and does not change what the binary answers has not
moved the product, and R164 already says it does not get wired.

## 5 · The two conditions, and who decides

| condition | requires | today | with the purchase | crosses? |
| --- | ---: | ---: | ---: | :---: |
| **release** (R38) | 70.92 | 69.27 | **72.6033** | **yes** |
| **purchase** (ADR 0061 A) | 80.00 | 69.27 | **72.6033** | **no — short by 7.3967** |

**The purchase crosses the release and does not cross the purchase condition.** Both rows are
published together, and **this ADR recommends neither buying nor not buying**: the decision is the
titular's, and what the ADR does is put the two numbers where they can be read side by side.

**What the purchase does not unlock**, so that nobody buys expecting it: `nodos_fisicos` 3 of 3 is
**one** item of the 25. **ARM64 has never been compiled**, the Docker laboratory has never been
executed, and there is no second physical machine. The purchase buys **one lever**, not the five
axes, and it buys them at **72.6033** — above the release line, below the purchase line.

**The ladder this ADR fixes for the rest of round 97:**

1. Route A closes in 97 with 18 of 22 as its bar.
2. If A fails, D is the only route that crosses alone, and it costs 360 USD and a decision.
3. Route B is the structural route and it needs a model that is not on disk; it closes as
   `propuesta_con_ADR` with the download and the cost, not as a promise.
4. Route C waits for a person.
5. **No route is named for round 98 that has already failed without a new criterion** (R174.3).

---

*ADR 0223 · round 97 · 2026-11-14 · `v4.3.14` (`e243854`) · capacity 69.27, target 70.92, criterion
**18 of 22**.*
