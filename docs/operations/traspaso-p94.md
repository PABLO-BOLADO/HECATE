# Traspaso · ronda 94 → ronda 95

> Ticket T84 del prompt 94. **R26**: un ticket sin dueño no existe. **R25**: como máximo quince
> abiertos, con dueño, fecha y criterio de cierre.

## 1 · El estado, en cinco líneas

1. **Versión `v4.3.12`** (parche). 10 crates, Rust + Tokio el plano de control, Python + PyTorch el
   de datos, Protobuf el contrato.
2. **Capacidad `68,52 %`**, base de R38 **68,92**, objetivo **70,92**. La ronda **bajó 0,55** y emitió
   parche, no minor ([ADR 0207](../adr/0207-release-decision.md)). **P4 cumplida.**
3. **Las tres bajadas son instrumentos, no sistema:** `−0,0718` (la función de `throughput` no miraba
   sus argumentos) `−0,3834` (la fórmula cobraba un contrato que el producto ya no ejecutaba)
   `−0,0948` (el ítem de composición estaba sobrevalorado 7 veces).
4. **El ítem que se nombraba como palanca del minor no sirve:** su techo absoluto son **0,0656
   puntos** de los +2,00 que R38 pide, y su condición se reescribió con la rampa
   (`0,004098 → 0,016393`, [ADR 0206](../adr/0206-condicion-con-rampa.md)).
5. El **hardware sigue bloqueado al 0 %**: ARM64 nunca se ha compilado, el laboratorio Docker no se
   ejecuta y no hay una segunda máquina física. **Recomendación: no comprar** (108,00 USD/punto,
   condición A en 3 de 4).

## 2 · La puerta

**`bash scripts/verify.sh`**, **141 pasos**, local (**136** con `SKIP_RUST=1`, **134** con
`SKIP_PYTHON=1`, **129** con las dos). **112 reglas en verde** (70 literales + 42 por
`regla_con_hueco`). El cuarto número se **deriva** (`141 − 5 − 7 = 129`).

## 3 · Lo abierto, con dueño, fecha y criterio de cierre

| # | qué | dueño | fecha | criterio de cierre | precio |
| ---: | --- | --- | --- | --- | ---: |
| 1 | **Hoja ciega de `creatividad`** (R125) | el titular | ronda 95 | las 20 filas rellenas por una persona y el ingestor las acepta | 15 min humanos |
| 2 | **El eje de capacidad sobre 140 tareas** | el agente | ronda 95 | `p < 0,05` sobre los dos bancos ciegos | **140 generaciones** |
| 3 | **`calidad_del_banco`** como palanca del minor | el agente | ronda 95 | subir la nota sin subir los tokens: hoy las dos van juntas | por presupuesto |
| 4 | **`tokens_por_tarea`** (0,3803 contra meta 15) | el agente | ronda 95 | un formato que escriba **menos** de 39,44 tokens sin perder nota | por presupuesto |
| 5 | **Test del neto negativo del formato** | el agente | ronda 95 | un test que impida cablear un formato con neto < 0 | 0 |
| 6 | **`check-constancia.py`** sobre la ronda 94 | el agente | ronda 95 | verde con los 84 tickets | 0 |
| 7 | **El laboratorio Docker** | el titular | sin fecha | `docker compose up` con dos nodos y `test-failover.sh` en verde | hardware |
| 8 | **ARM64** | el titular | sin fecha | `cargo build --target aarch64-unknown-linux-gnu` en verde | hardware |

**8 abiertos, ≤ 15 (R25).** Los dos de hardware **no tienen fecha a propósito**: R10 dice que lo
bloqueado se documenta, no se simula.

## 4 · Lo que la ronda 95 no debe repetir

| trampa | cómo se cayó en ella esta ronda | cómo se evita |
| --- | --- | --- |
| **una bandera de regla duplicada** | `fuente-vigente` ya era la de R136: la regla nueva **no se ejecutaba** y el recuento no subía | el contador de reglas como test: si añades una y el número no sube, está colisionando |
| **una `a` de condición escrita con el margen** | `0,029 → 0,53` sobrevivió dos rondas | **R162** y su demo en rojo |
| **un comparador léxico sobre una respuesta parafraseada** | `acierta()` midió siete rondas lo que no era | si el sistema reescribe, el comparador tiene que ser semántico |
| **una tabla de resolución copiada** | el prompt traía «6 de 8, 10 de 14, 20 de 28» y solo uno daba `p < 0,05` | ejecutar la binomial, y **mirar el número absurdo** (dio `p = 1,0` y eso la cazó) |
| **cablear una palanca con neto negativo** | `codigo` sube **+0,1563** de nota y **cuesta** 0,0021 puntos | el neto se calcula **con la latencia medida**, no estimada desde los tokens |

## 5 · Las cifras que la ronda 95 hereda

| qué | valor | fuente |
| --- | ---: | --- |
| capacidad | **68,52** | `scripts/compute-capacity.py --json` |
| base de R38 | 68,92 | [ADR 0159](../adr/0159-release-decision.md) |
| objetivo | 70,92 | idem |
| falta | **+2,40** | resta |
| nota sobre 140 tareas | **0,5082** | `examples/calidad-banco-v94-analisis.json` |
| acierto | **0,3500** | idem |
| tokens por tarea | **39,44** | idem |
| p50 | **940,4 ms** | idem |
| throughput | **16,5449 tok/s** | idem |
| cobertura | **6 de 7 = 0,8571** | `examples/cobertura-v94.json` |
| techo | **31,39** (alcanzable **21,05**) | [techo-v94.md](techo-v94.md) |
| Σ pasos mínimos de los ejes | **0,7750** | [resolucion-ejes-v94.md](resolucion-ejes-v94.md) |
| presupuesto ejecutado | **148 + 60 = 208** de **438** | fases 4 y 7 |

## 6 · La pregunta de siempre, antes de escribir código

> ¿Esto cambia lo que responde el binario, y qué número se mueve?

Si la respuesta es «ninguno», el ticket se cierra **falsando la hipótesis con una medición**, no con
«no aplica» (R51, §6 del prompt).

## 7 · El comando de arranque de la ronda 95

```bash
git status --porcelain            # vacío
bash scripts/preflight.sh         # < 90 s
.venv/Scripts/python.exe scripts/compute-capacity.py --json
python scripts/estado-ronda.py
```
