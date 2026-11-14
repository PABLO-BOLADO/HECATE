# Traspaso · ronda 95 → ronda 96

> Ticket T86 del prompt 95. **R26**: un ticket sin dueño no existe. **R25**: como máximo quince
> abiertos, con dueño, fecha y criterio de cierre.

## 1 · El estado, en cinco líneas

1. **Versión `v4.3.13`** (parche). 10 crates, Rust + Tokio el plano de control, Python + PyTorch el de
   datos, Protobuf el contrato.
2. **Capacidad `69,27 %`** con los umbrales vigentes; **62,36 %** con los de la `v4.1.0`. Base de R38
   **68,92**, objetivo **70,92**. La ronda subió **+0,75** y emitió **parche**, no minor, porque el
   delta de **sistema** es **−2,38** ([ADR 0216](../adr/0216-release-decision.md)).
3. **El eje de capacidad se midió por fin sobre el banco entero** (140 tareas, **0 generaciones**):
   `0,3750 → 0,5000`. El tejido **empata 11-11** y **pierde en las 7 categorías** (ADR 0213).
4. **Los dos ítems nombrados para el minor tienen la fuente RETIRADA** (ADR 0214): suman 3,8262 de
   margen y **ninguno se cobra**. Por primera vez el **software supera al hardware** en margen
   (3,9836 contra 3,3333, a 0 USD).
5. El **hardware sigue bloqueado al 0 %**: ARM64 nunca se ha compilado, el laboratorio Docker no se
   ejecuta y no hay una segunda máquina física. **Recomendación: no comprar** (ADR 0215).

## 2 · La puerta

**`bash scripts/verify.sh`**, **145 pasos**, local (**140** con `SKIP_RUST=1`, **138** con
`SKIP_PYTHON=1`, **133** con las dos). **114 reglas en verde** (68 literales + 46 por
`regla_con_hueco`). El cuarto número se **deriva** (`145 − 5 − 7 = 133`).

**Desde la ronda 95 el `pre-push` vuelve a correr `verify.sh` entero**: dos pasadas completas por
push (~26 min). Es el precio de R127 y se paga.

## 3 · Lo abierto, con dueño, fecha y criterio de cierre

| # | qué | dueño | fecha | criterio de cierre | precio |
| ---: | --- | --- | --- | --- | ---: |
| 1 | **La rampa de `tareas_compuestas_resueltas`** | el agente | ronda 96 | una fila de 4 de 4 ejecutada; margen **3,9836**, no bloqueada por R10 | por presupuesto |
| 2 | **Re-medir `tokens_por_tarea`** con el juez vigente | el agente | ronda 96 | `fuente_retirada: false` y margen **1,8590** disponible | por presupuesto |
| 3 | **Re-medir `calidad_del_banco`** con los tres componentes | el agente | ronda 96 | `fuente_retirada: false` y margen **1,9672** disponible | por presupuesto |
| 4 | **El hueco de la calibración** | el agente | ronda 96 | la calibración medida y la fórmula efectiva con los tres componentes | cota **0,8** puntos |
| 5 | **La hoja ciega de `creatividad`** (R125) | el titular | ronda 96 | las 20 filas firmadas y el ingestor las acepta | 15 min humanos |
| 6 | **El laboratorio Docker** | el titular | sin fecha | `docker compose up` con dos nodos y `test-failover.sh` en verde | hardware |
| 7 | **ARM64** | el titular | sin fecha | `cargo build --target aarch64-unknown-linux-gnu` en verde | hardware |
| 8 | **La compra de hardware** (condición B) | el titular | sin fecha | decisión explícita; hoy la recomendación es **no comprar** | 360 USD |

**Ocho abiertos de los quince posibles** (R25).

## 4 · Lo que la ronda 95 cerró, y no vuelve a medirse

| qué | cifra | artefacto |
| --- | ---: | --- |
| el eje de capacidad sobre el banco entero | **0,5000** · `p = 1,0` | `examples/eje-capacidad-v95.json` |
| las nueve palancas del formato | **−0,158999** a **−0,274243** | `examples/neto-del-banco-v95.json` |
| el formato F3 sobre las 140 | **−0,219340** | `examples/calidad-banco-v95-analisis.json` |
| la nota del banco | **0,5605** (era 0,5082) | idem |
| el acierto | **0,4786** (era 0,3500) | idem |
| los tokens por tarea | **98,85** (eran 39,44) | idem |
| el p95 de latencia | **30 718,4 ms** (21,5× la meta) | idem, `no_cobrado_por_el_item` |
| el techo | **30,73** · alcanzable **20,4002** | [techo-v95.md](../operations/techo-v95.md) |
| Σ pasos mínimos de los ejes | **0,6727** | [resolucion-ejes-v95.md](../operations/resolucion-ejes-v95.md) |
| el tejido contra la mejor célula | **0 de 7** categorías | `examples/eje-capacidad-v95.json` |
| presupuesto ejecutado | **120 + 140 = 260** de **400** | fases 4 y 5 |

**R14: lo falsado no se re-mide sin reabrir el ADR.** Las tres predicciones de la ronda 95 quedan
falsadas y **no se vuelven a medir**; si se reabre el instrumento, se declara como sistema distinto.

## 5 · Las cifras que la ronda 96 necesita

| qué | valor | fuente |
| --- | ---: | --- |
| capacidad (umbrales vigentes) | **69,27** | `scripts/compute-capacity.py --json` |
| capacidad (umbrales `v4.1.0`) | **62,36** | `scripts/check-capacity-delta.py --json` |
| base de R38 | 68,92 | [ADR 0159](../adr/0159-release-decision.md) |
| objetivo | 70,92 | idem |
| falta para el objetivo | **+1,65** | resta |
| delta de **sistema** | **−2,38** | `check-capacity-delta.py` |
| delta de **definición** | **+6,91** | idem (no cuenta para R38) |
| nota sobre 140 tareas | **0,5605** | `examples/calidad-banco-v95-analisis.json` |
| acierto | **0,4786** | idem |
| tokens por tarea | **98,85** | idem |
| p50 | **1 298,1 ms** | idem |
| p95 | **30 718,4 ms** | idem |
| throughput | **15,7536 tok/s** | idem |
| techo | **30,73** (alcanzable **20,4002**) | [techo-v95.md](../operations/techo-v95.md) |
| Σ pasos mínimos de los ejes | **0,6727** | [resolucion-ejes-v95.md](../operations/resolucion-ejes-v95.md) |
| presupuesto ejecutado | **260** de **400** | fases 4 y 5 |
| presupuesto disponible | **140** | resta |

## 6 · Las tres palancas que la ronda 96 tiene delante

| palanca | margen | bloqueo | comando |
| --- | ---: | --- | --- |
| `tareas_compuestas_resueltas` | **3,9836** | **ninguno de hardware**; exige rampa | `scripts/rampa-minor-v96.py --item tareas_compuestas_resueltas` |
| `capacidad_solo_tejido` | **3,0000** | empata 11-11: exige que el tejido **gane** | hacer que la síntesis bata a su mejor entrada |
| `nodos_fisicos` (hardware) | **3,3333** | dos máquinas, 360 USD | decisión del titular |

**La primera es la única que puede dar sola los 1,65 que faltan y no está bloqueada por nada
externo.** La segunda exige una mejora real del producto. La tercera exige dinero.

## 7 · Las trampas que esta ronda pagó, para no repetirlas

| trampa | qué pasó | cómo se evita |
| --- | --- | --- |
| **Editar documentos con `bash -c "..."`** | los backticks se ejecutaron como comandos | usar la herramienta de edición, nunca bash |
| **`check-fase.py` exige ruta real** | «este documento §5» no vale como artefacto | una fila por ticket, con la ruta en la 2.ª columna de estado |
| **El formateador reescribe tablas durante la puerta** | `\|---\|---\|` → `\| --- \| --- \|` deja el árbol sucio y el push falla | aceptar la normalización y commitear antes del push |
| **`get_terminal_output` sobre un terminal con horas de historial** | devuelve decenas de miles de caracteres y agota el presupuesto | escribir a fichero y leer con `-Tail` |
| **`sed` sobre ficheros Python** | deja líneas de más de 100 columnas y `ruff` solo señala la primera | `ruff format` después de cualquier `sed` |
| **PowerShell corrompe `·` al escribir con `Set-Content`** | los mensajes de commit salen con `┬À` | ASCII puro en los mensajes |

## 8 · La pregunta de siempre, antes de escribir código

> ¿Esto cambia lo que responde el binario, y qué número se mueve?

Si la respuesta es «ninguno», el ticket se cierra **falsando la hipótesis con una medición**, no con
«no aplica» (R51).

## 9 · El comando de arranque de la ronda 96

```bash
git status --porcelain            # vacío
bash scripts/preflight.sh         # < 90 s
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-capacity-delta.py
python scripts/estado-ronda.py
```
