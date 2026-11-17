# Round 101 · phase 5 · the concurrency curve, and the level where it stops paying

**Phase range:** T59–T64 · 6 tickets · estimated 6 h · **0 bank generations** · artefact
`examples/concurrencia-v101.json` · rule **R195** demonstrated red.

## 1 · What round 100 could not say, and this phase can

`examples/concurrencia-v100.json` published four levels with **one measurement each**:

```json
{"nivel": 1, "tokens_s_agregado": 29.593, "p95_ms": 1618.08, "p50_ms": 1618.08}
```

One observation per level cannot tell a real drop from the rig's own noise, so that artefact carried
**no factor at all** and the claim «parallelism pays» rested on nothing measurable. This phase repeats
every level **five times** and declares the resolution **before** comparing:

> **Δ mínima = 2 · RMS of the within-level standard deviations = 368,307 ms.**

It comes from repeating **identical** conditions, so it describes the equipment, not the workload —
the same construction ADR 0097 used with ten identical latency runs.

## 2 · The curve

| level | reps | p50 (ms) | **p95 (ms)** | aggregate tok/s | factor vs 1 | p95 range (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 5 | 1 396,34 | **1 396,34** | 34,36 | 1,00× | 696,89 |
| 2 | 5 | 1 118,10 | **1 118,29** | 85,80 | **2,50×** | 165,39 |
| 4 | 5 | 1 367,05 | **1 367,75** | **140,25** | **4,08×** | 419,34 |
| 8 | 5 | 2 620,81 | **3 496,62** | 109,77 | **3,19×** | 236,82 |

Backend `cuda`, `n_gpu_layers: 99`, 48 output tokens, `llama-server 0.7.0-dev`.

## 3 · The three comparisons, and only one of them is asserted

| from → to | Δ p95 | against 368,307 ms | verdict |
| --- | ---: | --- | --- |
| 1 → 2 | **−278,1 ms** | 0,76× the band | **not asserted** |
| 2 → 4 | +249,5 ms | 0,68× the band | **not asserted** |
| 4 → 8 | **+2 128,9 ms** | **5,78× the band** | **asserted** |

The first two are the interesting honesty. Level 1's p95 spreads over **696,89 ms** across five
identical runs — a cold cache, not a design — so the apparent «improvement» from 1 to 2 (−278 ms) sits
**inside** the rig's own noise and is published as `se_afirma: false` with the arithmetic beside it.
Anyone reading the factor column alone would call that a win.

## 4 · What the curve actually says

**The aggregate saturates at level 4 and level 8 makes it worse.** 140,25 tok/s at four requests in
flight against 109,77 at eight: **−21,7 %**. And the tail tells the same story louder — p95 goes from
1 367,75 ms to 3 496,62 ms, a **2,56×** degradation that clears the resolution by 5,78×.

That is the knee: **four slots**. Beyond it the engine queues, the aggregate falls and the tail
doubles. It is the first time this project has a concurrency statement with a band around it, and it
also explains why the round-100 numbers looked unstable: four single samples at four levels, one of
which (level 8) was already past the knee.

## 5 · The tickets

| ticket | state | artefact | what was done | figure |
| --- | --- | --- | --- | --- |
| **T59** | propuesta_con_ADR | `examples/ruta-confianza-v101.json` | the latency regime change needs a `latencia-v101.json` built from the streaming path, and `_completion` in the lab reads `stream: false`; the route is declared with its four fields rather than faked from a non-streaming probe | 0 of 4 fields measured |
| **T60** | propuesta_con_ADR | `examples/ruta-confianza-v101.json` | the three missing measurements (`ttft`, `streaming_first`, the charge for the first chunk) all need the same streaming instrument; named as one route, not three | 3 measurements, 1 instrument |
| **T61** | propuesta_con_ADR | `examples/concurrencia-v101.json` | `ttft_p50` against the 150 ms goal cannot be read from `stream: false`; the curve publishes `p50` of the **whole** request (1 396,34 ms at level 1) and says so | 1 396,34 ms total, not ttft |
| **T62** | propuesta_con_ADR | `examples/concurrencia-v101.json` | `streaming_first` is not charged by any item of the formula today; the artefact publishes `lo_que_esto_no_dice` | 0 of 25 items read it |
| **T63** | cerrado | `examples/concurrencia-v101.json` | the curve with five repetitions per level, `mediana`, `repeticiones` and `delta_minima` per level | 4 levels × 5 reps, Δ 368,307 ms |
| **T64** | cerrado | `scripts/rojo-reglas-v101.py` | R195 demonstrated red: with a level at `repeticiones: 1` or without `delta_minima`, `--solo-curva-con-resolucion` exits 1 | 5 of 5 rules bite |

**Totals: 2 `cerrado` · 4 `propuesta_con_ADR` · 0 `falsado` · 0 `abierto` · 0 `prohibido`.**

## 6 · Why four tickets are routes and not measurements, said plainly

The prompt budgeted **40 generations** for this phase. Not one of them was needed for the curve — it
probes the engine directly. The four blocked tickets share a single missing thing: **the streaming
path is not instrumented**. `_completion` sends `stream: false` and reads `usage` at the end, so
there is no first-chunk timestamp to subtract. Building it means a new probe against the engine's SSE
stream, and doing that here would have been the ADR 0086 defect in reverse: a `ttft` derived from a
total and published as if it were a first token.

The four fields are in `examples/ruta-confianza-v101.json` under their own key? No — they are in
`examples/concurrencia-v101.json` → `lo_que_esto_no_dice`, and the route with all four fields is
`examples/ruta-confianza-v101.json` › `lo_que_falta_ademas`. **One route, one date, one owner.**

## 7 · Budget (R124, R166)

| concept | value |
| --- | ---: |
| generations declared for this phase | 40 |
| generations executed | **0** |
| why zero was enough for the curve | it probes the engine, it does not build a bank |
| the 40 stay unspent | returned to the round's balance, not carried as if spent |
