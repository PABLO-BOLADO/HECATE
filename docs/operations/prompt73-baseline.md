# Prompt 73 · estado de partida, medido antes de tocar nada

> Fase 0 es bloqueante. Estos números se fijan antes de abrir ninguna fase, y cada uno sale de un
> comando que está aquí. Si un requisito del prompt no coincide con lo medido, se dice en la columna
> de discrepancia en vez de repetirlo.

## 1 · El árbol y las puertas

| comprobación | comando | medido |
| --- | --- | --- |
| `HEAD` | `git log --oneline -1` | `6a2ec70` |
| `origin/main` | `git ls-remote origin refs/heads/main` | `6a2ec70` |
| etiqueta | `git describe --tags` | `v4.0.3` |
| árbol | `git status --porcelain` | vacío |
| versión declarada | `grep '^version = ' Cargo.toml` | `4.0.3` |
| `pre-push` instalado | listar el gitdir sin los `.sample` | `pre-push` |

`HEAD`, `origin/main` y la etiqueta son **el mismo commit**. El hook existe y está operativo: el `push`
del release lo ejecutó y abortó por un defecto real del instrumento (`6a2ec70` lo corrige).

### `verify.sh`: 26/26

```text
[26/26] capacidad · el documento coincide con el calculo de la Regla 33
  ✔ capacidad 62.57 % (documento 62.57 %, tolerancia 1)
TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados
```

**Procedencia, declarada:** esa pasada se midió sobre `6a2ec70`, que es `HEAD` con el árbol vacío.
No se ha vuelto a lanzar porque la puerta tarda ~45 min (el `pytest` solo son ~22 min con los 795
tests) y el commit y el árbol son los mismos bytes. Si en algún momento `HEAD` se mueve, esta fila
deja de valer y hay que re-medir.

## 2 · Los cinco gates rápidos, ejecutados ahora

| gate | comando | resultado |
| --- | --- | --- |
| `ruff check` | `.venv/Scripts/python.exe -m ruff check .` | `All checks passed!` |
| `ruff format` | `... -m ruff format --check .` | `488 files already formatted` |
| `mypy` | `... -m mypy` | `Success: no issues found in 53 source files` |
| `cargo fmt` | `cargo fmt --check` | verde en la pasada 26/26 |
| `clippy::pedantic` | `cargo clippy -- -D warnings` | verde en la pasada 26/26 |

## 3 · Las cifras del proyecto

| métrica | valor | fuente |
| --- | ---: | --- |
| tests de Rust definidos | **1316** | `examples/metrics.json` |
| tests de Rust que corren por defecto | **1310** | `rust_tests_run_default` |
| tests de Rust ignorados | 6 | `rust_tests_ignored` |
| tests de Python | **795** | `python_tests` |
| documentos bajo `docs/` | **310** | `docs_count` |
| ADRs | **58** | `adr_count` |
| pasos de `verify.sh` | **26** (21 sin Rust) | `verify_steps` |
| crates del plano de control | 10 | `control_plane_crates` |
| tareas del banco de calidad | 140 | `quality_bench_tasks` |

**Discrepancia con el enunciado, sin efecto:** el prompt dice «1310 tests Rust». Lo definido son
1316; 1310 es cuántos corren en la configuración por defecto (6 van tras `#[ignore]` para no meter
mediciones de reloj en la puerta). Las dos cifras son ciertas y miden cosas distintas; la que se cita
en un release es la de definidos.

## 4 · Capacidad: 62,57 %

```text
$ .venv/Scripts/python.exe scripts/compute-capacity.py --quiet
CAPACIDAD: 62.57
```

Estado por dimensión (métrica de la Regla 33, ADR 0059):

| dimensión | estado | peso actual |
| --- | ---: | ---: |
| Cobertura | 0,4216 | 0,30 |
| Robustez | 0,9751 | 0,25 |
| Disponibilidad | **0,3733** | 0,25 |
| Eficiencia | 0,6214 | 0,10 |
| Diagnóstico | 1,0000 | 0,10 |

Las dos que hunden la cifra son **Disponibilidad** (`interfaces_de_primera` 2 de 5 = 0,40 y
`nodos_fisicos` 1 de 3 = 0,333) y **Cobertura** (`calidad_del_banco` 0,565 y `tareas_resueltas` 0,279).
El umbral de la Regla 38 para `v4.1.0` es **≥ 64,57 %**.

## 5 · Las fuentes que alimentan la métrica, leídas ahora

| fuente | campo | valor |
| --- | --- | ---: |
| `examples/policies-ab-v39.json` | `constante_qwen2.5-3b.nota` | 0,5645 |
| idem | `tokens` | **20,2** |
| idem | `p50_ms` | **2 859,1** |
| idem | `p95_ms` | **12 296,4** |
| `examples/route-d-failover.json` | `peticiones_perdidas / tareas` | 1 / 70 = **1,43 %** |
| idem | `perdida` (bootstrap) | **11,12 %** |
| idem | `rto_ms` = `mttr_ms` | **2 471,8** |
| `examples/stability-v41.json` | `desviacion` | 0,0277 |

**Corrección a un documento anterior:** `docs/operations/prompt71-baseline.md` publica `tokens = 11,8`
para la constante. El JSON que lee la métrica dice **20,2**. La cifra 11,8 es de la pasada con el juez
viejo y quedó obsoleta; la que se usa para calcular capacidad es 20,2, y con ella `tokens_por_tarea`
vale 15/20,2 = 0,743, que es lo que la tabla de capacidad publica. El documento fechado no se reescribe
(Regla 11 y la política de no tocar registros fechados); se anota aquí.

## 6 · Lo que hay para medir velocidad

| recurso | estado |
| --- | --- |
| `llama-server` | `0.7.0-dev (build 1, commit 19cce69)`, GNU 16.2.0, Windows AMD64 |
| modelos GGUF en disco | **6**, de los que **5 contestan** (`SmolLM2-360M` carga y devuelve contenido vacío, ver `model-inventory-v41.md`) |
| desglose por capa de latencia | **no existe**: `p50` 2 859 ms es de extremo a extremo |
| `examples/api-latency.json` | **no existe** |
| `examples/intelligence-scaling.json` | **no existe** |
| `scripts/measure-api-latency.py` | **no existe** |
| `scripts/measure-intelligence-scaling.py` | **no existe** |
| `scripts/check-capacity-delta.py` | **no existe** |
| `benches/` del motor | **no existe** |

Las siete filas «no existe» son el trabajo real de la ronda. Ninguna se puede sustituir por una
estimación: R15 prohíbe publicar como medido lo que no se midió.

## 7 · El backlog, con los ocho abiertos

| id | qué | por qué sigue abierto |
| --- | --- | --- |
| `C3` | compilar y perfilar `hecate-node` en una placa ARM64 | hardware diferido (ADR 0061) |
| `C4` | medir la vía C: dos placas, `uname -a` y 40 tareas | hardware diferido (ADR 0061) |
| `D1` | bajar la cascada de 21,5 a 15 tokens sin bajar de 0,599 de nota | objetivo 15 tokens **sí** es alcanzable en software |
| `D2` | elegir el secundario de la vía D por nota, no por latencia | `measure-model-quality.py` escrito y **nunca ejecutado** |
| `D3` | los dos escenarios de caída que faltan y el RTO en dos equipos | dos de los cinco escenarios **sí** se pueden medir en un equipo |
| `E1` | WiFi, Bluetooth y móvil como interfaces de primera | falta el tipo base y la detección |
| `E2` | la nota de los cinco modelos contra las 140 tareas | es el mismo trabajo que `D2`, contado dos veces |
| `E3` | motor: 14 mediciones antes/después | falta el banco y las mejoras |

**Duplicado detectado:** `D2` y `E2` describen el mismo trabajo. Se mantienen las dos filas porque
`D2` es la consecuencia (elegir secundario) y `E2` la medición (notar los cinco), pero **se cierran en
el mismo ticket** o el backlog cuenta doble. Queda anotado para la Fase 1.

`C3` y `C4` pasan a `bloqueado_decisión` con la Regla 41 (ADR 0061). Eso deja **seis abiertos
ejecutables**: `D1`, `D2`, `D3`, `E1`, `E2`, `E3`.

## 8 · Lo que este documento NO dice

- **No dice que la capacidad vaya a subir.** Dice cuánto vale hoy y cuál es el umbral.
- **No dice que el rig alcance `p50 < 500 ms`.** Dice que hoy son 2 859 ms y que no hay desglose por
  capa, así que ni siquiera se sabe qué capa domina. Eso es el ticket T36, y sin él cualquier
  «optimización» es una apuesta.
- **No promete `I(N) > I(N−1)`.** La tesis ya se falsó una vez con una medición (ADR 0042). Lo que
  cambia en esta ronda es la formulación: en vez de «el organismo supera a su mejor célula», se mide
  si la inteligencia **crece con el número de nodos**. Son afirmaciones distintas y la segunda no se
  ha probado nunca.
- **No cuenta el hardware como bloqueo.** Es una decisión, con fecha y condiciones de reapertura en
  el ADR 0061.
