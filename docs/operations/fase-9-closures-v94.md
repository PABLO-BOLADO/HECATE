# Cierre de la fase 9 · ronda 94 · release, traspaso y cierre

- **Ronda:** 94 · **Fase:** 9 · **Tickets:** T77–T84
- **Presupuesto:** **0 generaciones**. La fase recuenta, decide y publica.
- **Reglas:** R28, R38, R11, R25, R26, R109, R110 · **ADR:**
  [0207](../adr/0207-release-decision.md) (nuevo)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T77** | cerrado | [prompt94-final.md](prompt94-final.md) | la cascada en el orden exacto, con el árbol limpio |
| **T78** | cerrado | [0207](../adr/0207-release-decision.md) | **`v4.3.12`** (parche): 68,52 < 70,92 · **P4 cumplida** |
| **T79** | cerrado | [0207](../adr/0207-release-decision.md) | las **siete predicciones**, una por fila |
| **T80** | cerrado | [prompt94-final.md](prompt94-final.md) | **P1 y P3 falsadas**, cada una con su tabla |
| **T81** | cerrado | [prompt94-final.md](prompt94-final.md) | qué se hizo, qué se falsó, qué quedó abierto |
| **T82** | cerrado | [fase-9-closures-v94.md](fase-9-closures-v94.md) | `check-fase.py 9` en verde |
| **T83** | cerrado | `scripts/verify.sh` | la puerta desde el worktree, sobre el commit |
| **T84** | cerrado | [traspaso-p94.md](traspaso-p94.md) | **8 abiertos** con dueño, fecha y criterio |

## 2 · La cascada, en el orden exacto (T77)

```bash
git add -A
bash scripts/count-tests.sh            # examples/metrics.json
.venv/Scripts/python.exe scripts/build-corpus-split.py
.venv/Scripts/python.exe scripts/sync_metrics.py
.venv/Scripts/python.exe scripts/check_metrics.py
```

| cifra | valor |
| --- | ---: |
| `rust_tests_run` | 1414 |
| `python_tests` | 937 |
| `verify_steps` | **141** |
| `verify_steps_no_rust` | **136** |
| `docs_count` | 864+ |
| `adr_count` | **196** |
| `control_plane_crates` | 10 |
| `quality_bench_tasks` | 140 |

**`check_metrics.py` va el último y el árbol limpio después.** El orden no es estético: `count-tests.sh`
lee los documentos para contarlos, y `sync_metrics.py` propaga lo que `count-tests.sh` calculó. Al
revés, la cifra que se propaga es la de antes.

## 3 · La decisión de release (T78)

| condición | valor | ¿se cumple? |
| --- | ---: | :---: |
| capacidad ≥ **70,92** | **68,52** | **no** |
| Δ ≥ **+2,00** sobre 68,92 | **−0,40** | **no** |

**`v4.3.12`**, parche. **No hay minor**, y el número importa: la ronda **corrige instrumentos**, no
capacidad. Un minor aquí diría que el sistema puede más, y lo que se ha averiguado es que **se estaba
contando más de lo que podía**.

| Δ | valor |
| --- | ---: |
| frente al release anterior (`v4.3.11` = 69,07) | **−0,55** |
| frente a la base de R38 (68,92) | **−0,40** |
| para el objetivo (70,92) | **+2,40** |

## 4 · Las siete predicciones (T79)

| id | veredicto | cifra |
| --- | :---: | --- |
| P1 | **✗ falsada** | **0,5082** < 0,55 |
| P2 | ✔ | **6 de 7 = 0,8571** |
| P3 | **✗ falsada** | **−0,3834**, fuera de [+1,00, +2,20] |
| P4 | ✔ | **68,52** < 70,92 |
| P5 | ✔ | **17,2919 = 17,2919** |
| P6 | ✔ | **+0,1563** ≥ +0,07 |
| P7 | ✔ | **8 abiertos**, todos con dueño |

**5 cumplidas, 2 falsadas, 0 sin contrastar.** Las dos falsadas lo son **por el signo o por el
banco**, y las dos enseñan lo mismo: **el contrato nuevo compra longitud, no calidad**.

## 5 · Las falsadas, publicadas con su tabla (T80)

### P1 · el subconjunto mentía

| medición | n | nota |
| --- | ---: | ---: |
| ronda 93 (subconjunto) | 35 | 0,6758 |
| **ronda 94 (las 140 canónicas)** | **140** | **0,5082** |
| media de `codigo` + `matematicas` | 40 | 0,6794 |

**El `0,6758` era un artefacto del subconjunto**: 35 tareas de las dos categorías donde el modelo
rinde mejor. **El contrato no cambió** —mismo `sha256_conjunto`, comprobado por huella—, así que la
diferencia es **del banco y solo del banco**.

### P3 · el signo, del derecho y del revés

| ítem | peso | cobraba | mide | Δ puntos |
| --- | ---: | ---: | ---: | ---: |
| `calidad_del_banco` | 0,04 | 0,504900 | 0,508200 | **+0,0132** |
| `acierto_del_banco` | 0,02 | 0,350000 | 0,350000 | 0,0000 |
| `cobertura_de_categorias` | 0,02 | 0,857100 | 0,857100 | 0,0000 |
| `tokens_por_tarea` | 0,03 | 0,524476 | 0,380325 | **−0,4325** |
| `latencia_p50` | 0,06 | 1,000000 | 1,000000 | 0,0000 |
| `throughput` | 0,02 | 0,395681 | 0,413622 | +0,0359 |
| **total** | | | | **−0,3834** |

**El presupuesto esperaba +1,8356 y el recableado resta 0,3834.** El mecanismo es una sola cifra:
**39,44 tokens por tarea** donde el v92 escribía **28,60**.

## 6 · El traspaso (T84)

**8 abiertos, ≤ 15 (R25)**, todos con dueño y criterio de cierre. **Dos sin fecha a propósito** —ARM64
y el laboratorio Docker— porque R10 dice que lo bloqueado se documenta, no se simula.

| # | qué | precio |
| ---: | --- | ---: |
| 1 | hoja ciega de `creatividad` (R125) | 15 min humanos |
| 2 | el eje de capacidad sobre 140 tareas | **140 generaciones** |
| 3 | `calidad_del_banco` como palanca del minor | por presupuesto |
| 4 | `tokens_por_tarea` (0,3803 contra meta 15) | por presupuesto |
| 5 | test del neto negativo del formato | 0 |
| 6 | `check-constancia.py` sobre la ronda | 0 |
| 7 | el laboratorio Docker | hardware |
| 8 | ARM64 | hardware |

## 7 · La puerta (T83)

| cifra | valor |
| --- | ---: |
| pasos | **141** |
| `STEP_TOTAL` | **141** |
| reglas en verde | **112** (70 + 42) |
| con `SKIP_RUST=1` | **136** |
| con `SKIP_PYTHON=1` | **134** |
| con las dos | **129** |
| último paso | `[141/141]` |

**`EXIT=0` solo cuenta con el último paso en verde (R110):** el log tiene que acabar en `[141/141]`.

## 8 · El comando

```bash
bash scripts/preflight.sh
python scripts/check-fase.py 9
bash scripts/gate-worktree.sh --push
```
