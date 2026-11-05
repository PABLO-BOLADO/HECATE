# Prompt 74 · estado de partida, medido antes de tocar nada

> Fase 0 es bloqueante. Estos números se fijan antes de abrir ninguna fase, y cada uno sale de un
> comando que está aquí. Si un requisito del prompt no coincide con lo medido, se dice en la columna
> de discrepancia en vez de repetirlo.

## 1 · El árbol y las puertas

| comprobación | comando | medido |
| --- | --- | --- |
| `HEAD` | `git log --oneline -1` | `6ca7ba0` |
| `origin/main` | `git log -1 --format=%H` | `6ca7ba0` |
| árbol | `git status --porcelain` | vacío |
| `pre-push` instalado | el hook existe y el último push lo ejecutó | sí |

### La primera discrepancia: **`v4.1.0` no existe**

| comprobación | comando | medido |
| --- | --- | --- |
| etiqueta | `git describe --tags` | **`v4.0.3-7-g6ca7ba0`** |
| etiquetas remotas | `git ls-remote --tags origin` | `v4.0.0`, `v4.0.1`, `v4.0.2`, `v4.0.3` |
| versión declarada | `grep '^version = ' Cargo.toml` | **`4.0.3`** |

**El enunciado dice «tag `v4.1.0` sobre ese commit» y ese tag no existe.** Lo que existe es la
**decisión** del [ADR 0065](../adr/0065-r38-met-v410.md) de emitir `v4.1.0`, con la capacidad
medida y la R38 cumplida, pero **el release nunca se ejecutó**: ni el bump de versión, ni el tag, ni
el `CHANGELOG`.

Es el mismo patrón que el proyecto lleva documentando desde el ADR 0060: **una decisión escrita no es
un release**. Se corrige en T49 de esta ronda, que sí ejecuta el bump y crea el tag.

## 2 · Las cinco puertas y la suite

| gate | comando | medido |
| --- | --- | --- |
| `ruff check` | `.venv/Scripts/python.exe -m ruff check .` | `All checks passed!` |
| `ruff format` | `... -m ruff format --check .` | `506 files already formatted` |
| `mypy` | `... -m mypy` | verde (53 ficheros de `python/hecate`) |
| `clippy::pedantic` | `cargo clippy -- -D warnings` | verde |
| `verify.sh` | `bash scripts/verify.sh` | **30/30** |

## 3 · Las cifras del proyecto

| métrica | valor | fuente |
| --- | ---: | --- |
| tests de Rust | **1 333** | `examples/metrics.json` |
| tests de Python | **799** | `python_tests` |
| documentos bajo `docs/` | **321** | `docs_count` |
| ADRs | **63** | `adr_count` |
| pasos de `verify.sh` | **30** (25 sin Rust) | `verify_steps` |
| crates del plano de control | 10 | `control_plane_crates` |
| tareas del banco de calidad | 140 | `quality_bench_tasks` |

**Discrepancia con el enunciado, sin efecto:** el prompt dice «1310 tests Rust + 795 Python» y «58+
ADR». Lo medido es **1 333 / 799 / 63**. El enunciado cita las cifras de **principios** del prompt 73;
la ronda añadió 23 tests de Rust, 4 de Python, 2 documentos y 5 ADR (0061–0065).

## 4 · La capacidad, dimensión por dimensión

**CAPACIDAD: 64,74**

| dimensión | peso | estado | aporta |
| --- | ---: | ---: | ---: |
| Cobertura | 0,12 | 0,4216 | 0,0506 |
| Robustez | 0,12 | 0,9271 | 0,1113 |
| Disponibilidad | 0,12 | 0,3733 | 0,0448 |
| Eficiencia | 0,12 | 0,6214 | 0,0746 |
| Velocidad | 0,20 | 0,5716 | 0,1143 |
| Inteligencia | 0,20 | 0,6692 | 0,1338 |
| Diagnóstico | 0,12 | 1,0000 | 0,1200 |

### Los cuatro ítems con más margen recuperable

| ítem | peso | estado | aporta | si llegara a 1,00 |
| --- | ---: | ---: | ---: | ---: |
| `interfaces_de_primera` | 0,07 | 0,400 | 0,0280 | **+0,0420** |
| `tareas_resueltas` | 0,06 | 0,279 | 0,0167 | +0,0433 |
| `robustez_en_dificil` | 0,04 | 0,525 | 0,0210 | +0,0190 |
| `throughput` | 0,02 | 0,263 | 0,0053 | +0,0147 |

**`interfaces_de_primera` es el objetivo de la Fase 1 y no por casualidad:** es el de mayor peso de
los cuatro (0,07) y el único que **depende solo de escribir software**. De 0,40 a 0,60 son **+1,40
puntos**; de 0,40 a 1,00 serían +4,20, pero exigiría los tres transportes de radio que el ADR 0061
tiene diferidos.

## 5 · El estado de los 25 no cerrados del prompt 73

De los 85 tickets del prompt 73, **60 tienen evidencia ejecutable** y **25 no**:

| grupo | cuántos | estado | qué los cierra |
| --- | ---: | --- | --- |
| bloqueados por hardware | 12 | ADR 0061 vigente | nada mientras el ADR siga; no cuentan como deuda (R50) |
| no empezados | 13 | `⬜` con motivo | Fase 5 de esta ronda (T36–T43) |
| **deuda real** | **13** | | |

**R50 mide sobre 78, no sobre 85:** 60 cerrados + 13 no empezados + 5 falsaciones a renegociar.
**60 / 78 = 76,9 %**, por debajo del 85 % que la regla exige. Por eso esta ronda **no abre features
nuevas**: los 48 tickets son renegociación, `E1`, `ttft`, cascada, fiabilidad y cierre.

## 6 · Las cinco falsaciones estructurales, con su cifra

| umbral | exigido | medido | cociente | rondas fallando |
| --- | ---: | ---: | ---: | ---: |
| cascada ≤ 15 tokens con nota 0,599 | 15 / 0,599 | **20,01 tokens** para 0,599 | **1,33×** | 2 |
| `RTO` < 2 000 ms | 2 000 ms | **2 288,4 ms** | 1,14× | 2 |
| `e2e_100` < 800 ms | 800 ms | **9 534,5 ms** | 11,92× | 2 |
| `I(2) − I(1)` > 0,05 | 0,05 | **0,0213** | 2,35× | 2 |
| `I(3) − I(2)` > 0,03 | 0,03 | **0,0034** | 8,82× | 2 |

## 7 · Los umbrales que **sí** funcionan

| umbral | exigido | medido | margen |
| --- | ---: | ---: | ---: |
| `overhead` ≤ 50 ms | 50 ms | **45,7 ms** | ✅ 4,3 ms |
| `ttft` < 150 ms | 150 ms | **211,7 ms** | ❌ faltan 61,7 ms |
| `streaming_first` ≤ 200 ms | 200 ms | 211,7 ms | ❌ faltan 11,7 ms |

**`ttft` es el objetivo de la Fase 2** porque es el único de los tres que está a menos de un 50 % de
su umbral. `overhead` ya cumple; `streaming_first` está a 11,7 ms y baja con el mismo trabajo que
`ttft`, porque en SSE el primer trozo **es** el primer token.

## 8 · Procedencia

| dato | fichero | comando |
| --- | --- | --- |
| capacidad | `docs/operations/real-progress.md` | `python scripts/compute-capacity.py` |
| latencia | `examples/api-latency.json` | `python scripts/measure-api-latency.py` |
| motor | `examples/motor-levers.json` | `python scripts/measure-motor-levers.py` |
| red | `examples/net-levers.json` | `python scripts/measure-net-levers.py` |
| cascada | `metrica_29_frontera_de_la_cascada` | `cargo test -p hecate_node --test four_metrics metrica_29` |
| fiabilidad | `examples/route-d-failover.json` | `python scripts/measure-failover.py` |
| inteligencia | `examples/intelligence-scaling.json` | `python scripts/measure-intelligence.py` |
