# The formula's clock · round 103

> Base `v4.3.20` (`e0cefc6`). Capacity before: **70,44**. Capacity after: **70,44** (Δ **0,00**).
> The round did not move the figure; it moved the clock the figure ages against.

## 1 · The defect

`scripts/compute-capacity.py` carried `RONDA_ACTUAL = 94` written by hand while the tree was at
`v4.3.20`, **round 103**. That one constant answered two different questions:

1. **which artifact to read** — `calidad-banco-v94-analisis.json`, `throughput-v94.json`;
2. **how old an item is** — `max(0, RONDA_ACTUAL − ronda_de_medicion)`.

Question 1 is legitimately pinned at 94: those artifacts describe the round-94 contract, and R123
says a superseded artifact is marked, not deleted. Question 2 must follow the tree. One constant
cannot do both, so when the tree moved to 103 and the constant stayed at 94, **every item measured
in round 94 published `antiguedad: 0` — nine rounds short.**

## 2 · The fix

Two constants where there was one:

- `RONDA_DE_LA_MEDICION = 94` — the round the contract artifacts come from. Pinned; it moves only
  when a new measurement lands (R159).
- `RONDA_VIGENTE` — **derived** from `examples/ronda-vigente.json` (written by
  `scripts/ronda-vigente.py` from `Cargo.toml` and the release-decision ADR). `None` when it cannot
  be derived, and then `antiguedad` is `0` with `antiguedad_conocida: false`: it does **not** fall
  back to a stale number.

`R211` forbids the literal `RONDA_ACTUAL = <number>` from this round on.

## 3 · The age of every item, before and after

The **before** column is `examples/capacidad-v103-apertura.json`; the **after** column is
`python scripts/compute-capacity.py --json` on the same tree after the fix.

| item | age after | age before | stale | state |
| --- | ---: | ---: | :--: | ---: |
| `latencia_p50` | 52 | 43 | yes | 1.0 |
| `estabilidad_de_la_politica` | 32 | 23 | yes | 0.90375 |
| `acierto_del_banco` | 31 | 22 | yes | 0.35 |
| `calibracion` | 31 | 22 | yes | 0.6701 |
| `cobertura_de_categorias` | 31 | 22 | yes | 0.8571 |
| `robustez_en_dificil` | 31 | 22 | yes | 0.5255 |
| `supervivencia_al_fallo` | 31 | 22 | yes | 0.833333 |
| `e2e_100` | 26 | 17 | yes | 1.0 |
| `e2e_500` | 26 | 17 | yes | 1.0 |
| `overhead_hecate` | 26 | 17 | yes | 1.0 |
| `streaming_first` | 26 | 17 | yes | 0.884369 |
| `throughput` | 26 | 17 | yes | 1.0 |
| `ttft_p50` | 26 | 17 | yes | 0.928587 |
| `tareas_compuestas_resueltas` | 25 | 16 | yes | 0.004098 |
| `capacidad_solo_tejido` | 16 | 7 | yes | 0.5 |
| `coherencia` | 16 | 7 | yes | 0.0 |
| `versatilidad` | 16 | 7 | yes | 0.0 |
| `cero_huerfanos` | 13 | 4 | yes | 1.0 |
| `cobertura_coste` | 13 | 4 | yes | 0.0 |
| `falsaciones_con_artefacto` | 13 | 4 | yes | 1.0 |
| `interfaces_de_primera` | 13 | 4 | yes | 1.0 |
| `nodos_fisicos` | 13 | 4 | yes | 0.333333 |
| `tests_en_verde` | 13 | 4 | yes | 1.0 |
| **`calidad_del_banco`** | **9** | **0** | yes | 0.5082 |
| `tokens_por_tarea` | 9 | 0 | yes | 0.380325 |

Every item gained exactly **nine rounds** of age, which is the nine rounds the constant was behind.

## 4 · What did not move, and how it is known

Comparing the 25 items against the frozen opening artifact on `estado`, `aporta`, `margen` and
`fuente`: **0 of 25 changed.** Capacity is **70,44** on both sides and the weight sum is **1,00**.

`antiguedad` and `stale` do not enter the capacity sum — they only feed `margen_por_antiguedad` in
the JSON — which is exactly why the constant could be wrong for nine rounds without any figure
looking wrong. That is the lesson: a number that no total depends on is a number nobody checks.

## 5 · What `stale` now says

`ANTIGUEDAD_STALE = 3`. With the clock at 103, **all 25 items are `stale`**: the freshest are the
two measured in round 94, now nine rounds old. The previous reading — where eight items looked
fresh — was an artifact of the stopped clock, not a statement about the measurements.

That is a finding, not a regression: the round publishes it rather than softening the threshold to
make something look fresh (R11).
