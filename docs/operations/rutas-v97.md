# The routes of round 97, each with its date and its criterion

> **T11 and T12 of prompt 97** · **R174** · written in phase 1, **before** the phase that measures the
> route it names. Round 97 · 14 November 2026 · base `v4.3.14` (`e243854`).
>
> **R174.1**: every software route named for the minor carries **four** fields — `criterio` (the figure
> that closes it), `fecha` (the round in which it is evaluated), `que_pasa_si_falla` (the next route,
> with its figure) and `coste`.
>
> **R174.2**: if the route does not meet its criterion on its date, it closes **`falsado` with a
> table** and **the next route enters into force without being postponed again**.
>
> **R174.3**: the same route cannot be named twice in a row without a new criterion.

## 1 · The closing criterion of the round

**18 of 22.** The axis pays `(g / 22 − 0.5) × 6` points over the 22 discordant tasks; 17 gives
**70.9064** and does not cross 70.92, 18 gives **71.1791** and does.

The handover of round 96 projected **71.19 at 17 of 22**; 71.19 belongs to 18. See
[`errata-traspaso-p96.md`](errata-traspaso-p96.md). **The bar is 18 and it is not lowered** — the only
direction the project allows is upward.

## 2 · The four routes

| route | criterio | fecha | que_pasa_si_falla | coste |
| --- | --- | --- | --- | --- |
| **A · the non-destructive composition** | convert **≥ 7 of the 11** tasks that only the router gets, **without losing one** of the 11 that only the tissue gets — i.e. **≥ 18 of 22** | **round 97** | the route closes **`falsado` with its table** (`examples/preservacion-v97.json`) and **route D enters into force** without being postponed again (R174.2) | **280 generations**, 0 USD |
| **B · the pool** | **`modelos_distintos` ≥ 2** and the new cell resolves **≥ 1** of the **71** tasks no cell resolves | **rounds 97–98** | the pool is declared **homogeneous**, the interstice cannot be claimed (R173.3), and the route closes as **`propuesta_con_ADR`** with its download and its cost | **140 generations** + the download |
| **C · the human signature** | **20 rows** of `creatividad` signed by **a person** (R125) | **round 97** | the gap stays open and **pays nothing**; the round publishes the 20 unsigned rows | 0 USD, ~2 h of a person |
| **D · the hardware** | **`nodos_fisicos` 3 of 3**, i.e. **+3.3333 → 72.6033** | **round 97** (elevated to the titular) | — it is the only route that crosses on its own, so there is no next route | **360 USD** |

## 3 · Why route A is the product route, and what it has to do that preserving does not

The pool's material resolves **58 of 140**; the router resolves **58 of 140**. **They tie.**

So a composition that only **preserves** the 58 hits of the pool **ties the router**. It does not win.
Preserving is the *floor*, not the goal, and R172 exists so that a composition cannot fall **below** the
floor while claiming to compose.

To reach **18 of 22** the mechanism has to **convert 7 of the 11** tasks where today only the router is
right, and lose none of its own. **A coin does 7 of 11 27.44 % of the time** (R73,
[`prompt97-baseline.md`](prompt97-baseline.md) §4). **The figure crosses; the evidence does not**, and
that sentence is written here — before the measurement — so it cannot become an excuse afterwards.

## 4 · What route A must not do, whatever it wins

**R172.3**: a strategy that destroys **more hits than it creates** is `regresiva` and **is not wired**,
even if it wins in some category. Round 96 measured exactly that: `union_corroborada` resolves **8**
where the router resolves **19**, and `fusion_conclusion` resolves **7** while spending **+214.5 %** of
tokens. Neither is wired, and neither will be.

**R164**: nothing gets wired that does not change what the binary answers. A strategy that wins in a
JSON artifact and does not move a metric in `crates/core/hecate-node/src/ingress.rs` has not moved the
product — the lesson of prompt 62, which sent four capabilities and moved none.

## 5 · The state of each route at the close of the phase that measures it

Filled in as the round advances. `abierta` is not a state a route can have at the close of the round:
R51 makes it `cerrado`, `falsado` or `propuesta_con_ADR`.

| route | state at the opening | state at the close | table |
| --- | --- | --- | --- |
| **A** | open · criterion 18 of 22 · round 97 | **`falsado`** — converts 9 of 11 and loses 3 → 17 of 22 = +1,6364; **×4,93 tokens** → −0,9094; net **+0,7270** → **69,9970** | `examples/preservacion-v97.json` |
| **B** | open · criterion `modelos_distintos` ≥ 2 | **`propuesta_con_ADR`** — `modelos_distintos` **3** ✔ · **2 of 71** ✘ (`p = 1,0000`) | `examples/pool-v97.json` |
| **C** | open · 20 rows, 0 signed | **open, pays 0,0000** — sheet emitted and sealed (`a1ff3099…`), **0 of 20 signed by a person** | `examples/hoja-ciega-creatividad-v97.json` |
| **D** | waiting for the titular since round 94 | **in force** — **72,6033**, 360 USD, 2 nodes; crosses the release, does not cross the purchase condition | `examples/dos-condiciones-v97.json` |

**Capacity opens and closes at 69,27**: no route crossed, so nothing is charged. The decision is
elevated to the titular in [`../adr/0226-the-decision-with-a-date.md`](../adr/0226-the-decision-with-a-date.md),
which also publishes the figure that had never been computed — the **software ceiling**: if all 71
unresolved tasks were resolved on the tissue's side the axis would pay **+2,2903** → **71,5603**, which
**crosses** 70,92 and is **1,0430 below** the two nodes. **Even perfect software pays less than the
hardware**, and it is not reachable: the best cell resolves **2 of 71**.

## 6 · The one thing that cannot happen again

**Round 98 cannot open with "one more strategy" as its route.** R174.3 forbids naming the same route
two rounds in a row without a new criterion, and five strategies have already returned zero. If route A
fails in 97, the route that enters into force is **D**, with its 360 USD and its two conditions
published together (R171) — not a sixth composition.

**Route D is not a threat and it is not a recommendation.** It crosses R38 at **72.6033** (+1.6833 of
margin) and it does **not** cross the purchase condition (**80.00**, short by **7.3967**). Both rows go
in the same table, and the decision is the titular's.

---

*Routes · round 97 · T11 and T12 · criterion 18 of 22 · R174 with its four fields.*
