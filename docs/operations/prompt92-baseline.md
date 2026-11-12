# Ronda 92 · baseline físico, el contrato y las siete predicciones

> **T1 y T2 de la fase 0.** Todo lo que sigue se ha **ejecutado** en `bf546a7`, no recordado. Cada
> cifra lleva su comando al lado; una cifra sin comando no se escribe.
>
> `tickets_declarados: 84` (R132). Base: **`v4.3.9`**. Objetivo de la ronda: que el producto mande
> la misma instrucción que el banco, y cobrar los ítems que ya estaban medidos.

---

## 1 · Estado del repositorio, verificado

| comprobación | esperado por el prompt | medido | ¿coincide? |
| --- | --- | --- | --- |
| `git describe --tags` | `v4.3.9` | `v4.3.9` | **sí** |
| `git rev-parse HEAD` | `bf546a7…` | `bf546a7c36188029aacafe761f7a7b7b2d81f254` | **sí** |
| `git rev-parse 'v4.3.9^{commit}'` | igual que `HEAD` | `bf546a7c36188029aacafe761f7a7b7b2d81f254` | **sí** |
| `git ls-remote origin refs/heads/main` | igual que `HEAD` | `bf546a7c36188029aacafe761f7a7b7b2d81f254` | **sí** |
| `git status --porcelain` | 0 líneas | **0 líneas** (tras la reversión de §7) | **sí, con un acto previo** |
| `Cargo.toml` → `version` | `4.3.9` | `4.3.9` | **sí** |
| último ADR | 0191 | `0191-release-decision.md` | **sí** · **0192 libre** |

`HEAD == origin/main == v4.3.9^{commit}`. **El árbol llegó sucio y se revirtió**; el §7 lo publica
con su medida, porque un árbol sucio al arrancar es un hecho de la ronda y no una anécdota.

## 2 · Las cifras de `examples/metrics.json`

Se leen del JSON, no se copian del enunciado. Las seis del §2.1 del prompt **coinciden todas**:

| cifra | prompt | `metrics.json` |
| --- | ---: | ---: |
| `rust_tests` | 1413 (1407 + 6 ignorados) | **1413** = `rust_tests_run_default` 1407 + `rust_tests_ignored` 6 |
| `python_tests` | 927 | **927** |
| `verify_steps` | 127 · 122 sin Rust | **127** · **`verify_steps_without_rust` 122** |
| `docs_count` | 789 | **789** |
| `adr_count` | 182 | **182** |
| `version` / `next_version` | 4.3.9 / 4.4.0 | **4.3.9** / **4.4.0** |

Y las dos que no están en el enunciado pero gobiernan la ronda: `control_plane_crates` **10** y
`quality_bench_tasks` **140**.

## 3 · La capacidad y el delta, con su comando

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet        # CAPACIDAD: 63.46
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json     # capacidad_con_umbrales_base: 56.55
.venv/Scripts/python.exe scripts/audit-tickets.py                   # huerfano: 0
```

| cifra | valor |
| --- | ---: |
| capacidad vigente | **63,46** |
| con los umbrales de `v4.1.0` (R90) | **56,55** |
| base de R38 | **68,92** |
| objetivo para `v4.4.0` | **70,92** (+2,00) |
| huérfanos | **0** |
| backlog | **8 abiertos** de 15 (R25) |

Estados del censo de tickets: **92 cerrado · 10 falsado · 45 `eliminado_con_ADR` · 8 abierto** = 155.

---

## 4 · T2 · La divergencia, demostrada con dos comandos

**El hallazgo que ordena la ronda.** No es una opinión: son dos `grep`.

```bash
$ grep -n "Responde de forma breve" scripts/measure-emergence.py
204:                    {"role": "system", "content": "Responde de forma breve y directa."},

$ grep -rn "Responde de forma breve" crates/core/hecate-node/src/
CONFIRMADO: el binario no la manda
```

La instrucción literal, con su huella:

| campo | valor |
| --- | --- |
| instrucción | `Responde de forma breve y directa.` |
| longitud | **34** caracteres |
| `sha256` (sin salto final) | `ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2` |
| consumidor 1 | `scripts/measure-emergence.py:204` |
| consumidor 2 | **ninguno** — el binario no manda instrucción de sistema |

Y el coste de esa divergencia, en tokens por tarea:

| | tokens/tarea | fuente |
| --- | ---: | --- |
| el banco (con la instrucción) | **20,21** | `measure-emergence.py`, generación del banco de 140 |
| el producto (sin ella) | **62,12** | `examples/latencia-v91.json`, brazo A |
| cociente | **3,07×** | 62,12 / 20,21 |

**Consecuencia, dicha sin adornos:** todo ítem que dependa de la longitud describe hoy un sistema
que el operador no puede ejecutar. No es un defecto de la métrica: son **dos contratos de generación
y el árbol usa uno para medir y otro para servir**. Es el patrón del prompt 62 —*el bar está en el
código, no en los documentos*— con una instrucción en lugar de un módulo.

---

## 5 · Los tres ítems de la palanca, con su estado exacto

Leídos de `compute-capacity.py --json`, no de memoria:

| ítem | peso | estado | aporta | **margen** |
| --- | ---: | ---: | ---: | ---: |
| `latencia_p50` | 0,06 | 0,134180 | 0,008051 | **5,1949** |
| `tokens_por_tarea` | 0,03 | 0,241468 | 0,007244 | **2,2756** |
| `throughput` | 0,02 | 0,235000 | 0,004700 | **1,5300** |
| **suma del margen** | **0,11** | | | **9,0005** |

**`9,0005` coincide con el §0.2 del prompt.** Con la aritmética ejecutada y no recordada:

```
(1 − 0,134180) × 0,06 × 100 = 5,19492
(1 − 0,241468) × 0,03 × 100 = 2,275596
(1 − 0,235000) × 0,02 × 100 = 1,53000
                              ────────
                               9,000516  →  9,0005
```

Y el neto con el coste en calidad, que es lo que de verdad se cobra: `9,0005 − 0,42 = 8,58`, es decir
`63,46 + 8,58 = 72,04` frente a `70,92` de R38.

---

## 6 · Las siete predicciones, escritas antes de medir (R12, R73)

Estas siete se escriben **antes** de tocar el binario. Ninguna se reescribe después.

| # | predicción | criterio de falsación |
| --- | --- | --- |
| **P1** | el binario con la instrucción baja de **62,12 a ≤ 20** tokens/tarea | > 30 → la instrucción no gobierna el motor y la palanca no existe |
| **P2** | el cumplimiento del formato en el binario es **≥ 85 %** | < 70 % → el motor ignora la instrucción y R149 no se puede cumplir |
| **P3** | `latencia_p50` sube de 0,1342 a **≥ 0,59** | < 0,30 → la latencia no sigue a los tokens y R153 se falsa |
| **P4** | `throughput` sube de 0,2350 a **≥ 0,47** (el doble) | < 0,35 → el throughput no escala con la brevedad |
| **P5** | `calidad_del_banco` con el contrato nuevo queda en **0,46 ± 0,05** | fuera de banda → la curva de la ronda 91 no se reproduce en el binario |
| **P6** | la capacidad final es **≥ 70,92** | < 70,92 → `v4.3.10` y el techo se actualiza (R147) |
| **P7** | el traspaso repite **0** fases y salta **0** | > 0 → el ledger no sirve |

**P1, P3 y P4 son la misma palanca leída tres veces.** Si P1 se cumple y P3 o P4 no, lo que se
aprende es que **la latencia no la gobierna el número de tokens**, y eso vale más que el punto.

---

## 7 · Lo que el arranque encontró y el enunciado no trae

Tres hallazgos, medidos. Los tres son de la misma familia que R149: **un instrumento que declara una
cosa y hace otra.** Se publican aquí porque afectan a la aritmética de la ronda.

### 7.1 · El árbol llegó sucio, y ensuciaba la puerta

`git status --porcelain` salió con **4 líneas**, no con 0. Los cuatro documentos de la ronda 91 con
**11 separadores de tabla** normalizados de `|---|` a `| --- |`, y **cero líneas de contenido**.

Prueba de que no hay contenido detrás (regex sobre `git diff`, líneas quitadas o puestas que no sean
un separador): **0 y 0**.

Pero eso ponía dos pasos de la puerta en rojo:

| regla | documento | qué decía |
| --- | --- | --- |
| **R141** (`verify.sh:1557`) | `hardware-decision-v90.md` | `0 tablas, R141 pide cuatro` |
| **R147** (`verify.sh:1607`) | `techo-v91.md` | `0 tablas: el techo se publica como tabla de margenes` |

**Causa raíz**, en `scripts/check-rules.py:5634` y `:5918`:

```python
tablas = sum(1 for linea in doc.splitlines() if linea.startswith("|---"))
```

> **Actualización (2026-11-12, ADR 0196).** El contador **se ha arreglado**: ahora cuenta tablas en
> cualquiera de las dos formas del separador (`_es_separador_de_tabla` en `scripts/check-rules.py`).
> El umbral no se movió: siguen siendo cuatro. Lo de arriba se conserva porque es el registro de qué
> pasó al abrir la ronda, y **volvió a pasar** al empujar la fase 1.

Eso cuenta la forma **no estándar** `|---|` y **no ve** `| --- |`, que es la estándar. El instrumento
mide **el estilo del separador, no la existencia de la tabla**: un documento correcto escrito en
markdown estándar se pone en rojo, y cualquier formateador de markdown deja la puerta roja sin tocar
una palabra.

**La trampa de descubrimiento:** `preflight.sh` sale **verde en 6 488 ms** porque solo corre las 12
reglas básicas. El fallo aparece en el **push**, 25–45 min dentro de la puerta.

**Decisión:** se revierten los cuatro ficheros al estado commiteado (cero contenido perdido, HEAD no
se mueve) y **no se toca la puerta al abrir ronda** (§10 de R128: no se debilita la puerta). La
fragilidad se queda declarada como deuda con su línea exacta; arreglarla exige autoprueba a la
inversa (R1) y es materia de una ronda, no de un preámbulo.

### 7.2 · `RONDA_ACTUAL = 90`, y la antigüedad de las fuentes

`scripts/compute-capacity.py:275` declara `RONDA_ACTUAL = 90`. De ahí sale `rondas_de_antiguedad =
RONDA_ACTUAL − ronda_de_medicion`, que R135 y R137 usan para ordenar el tablero y decidir qué está
`stale`. Con la ronda 91 publicada, **toda antigüedad está subestimada en 1–2 rondas**.

R137 dice que la antigüedad **se mide, no se declara**. Una constante escrita a mano es exactamente
una antigüedad declarada que caduca en silencio: el mismo defecto que la ronda 90 encontró con tres
ítems leyendo de la `v3.6.0` sin que nada lo dijera.

### 7.3 · La procedencia de los dos ítems que la ronda 91 recableó quedó sin actualizar

`compute-capacity.py --json` publica, para cada ítem, `fuente` y `instrumento_de_la_fuente`. En dos
de los tres ítems de la palanca **los dos campos se contradicen**:

| campo | `latencia_p50` y `tokens_por_tarea` |
| --- | --- |
| `fuente` | `examples/latencia-v91.json -> brazo A (producto) …, cobrado por V90-1 (ADR 0190)` |
| `instrumento_de_la_fuente` | `generacion original de la v3.6.0, NO repetida` |
| `rondas_de_antiguedad` | **39** |
| `fuente_retirada` | **True** |
| `stale` | **True** |
| `margen_por_antiguedad` | **88,75** y **202,6** |

El `fuente` es el bueno: el ADR 0190 recableó los dos ítems a `latencia-v91.json`. Lo que quedó viejo
es `PROCEDENCIA` (`ronda_de_medicion=51`, `retirada` con motivo y «NO repetida»), que hoy **es falso**:
la ronda 91 repitió la medición cinco veces por R139. Efecto medido: dos ítems que son la palanca de
esta ronda aparecen como **retirados** (`fuente_retirada: True`) y con una antigüedad de 39 rondas que
ya no existe.

Esto entra en la ronda por T66 (`compute-capacity.py` publica `contrato_de_generacion` por ítem) y
T73 (el tablero reordenado): no se puede publicar el contrato por ítem si la procedencia del ítem
miente. **No se añade ticket**: cabe en los dos que ya están declarados, y R132 deja el techo en 84.

### 7.4 · Errata del enunciado: el `throughput` no es de la «ronda 13»

El §2.4 del prompt marca el `throughput` como fuente retirada «ronda 13». El artefacto dice
`ronda_de_medicion=77` con **13 rondas de antigüedad** bajo `RONDA_ACTUAL = 90`: el enunciado confundió
la **antigüedad** con el **número de ronda**. La fuente es `examples/api-latency.json` de la ronda 77
(`v4.1.2`), y `fuente_retirada` es **False** para ese ítem — al revés de lo que dice §2.4 y al revés
que los otros dos.

Se publica la errata y **no se reescribe el prompt**: es un documento fechado.

---

## 8 · Lo que esta ronda cobra y lo que no

| bloque | margen | se paga con | ¿esta ronda? |
| --- | ---: | --- | --- |
| `latencia_p50` + `tokens_por_tarea` | **7,4705** | la instrucción de sistema en `ingress.rs` | **sí** (fases 2–4) |
| `throughput` | **1,5300** | R153: medirlo con el protocolo de la latencia | **sí** (fase 5) |
| coste en `calidad_del_banco` | **−0,42** | la nota de las respuestas cortas | **sí** (fase 6) |
| `tareas_compuestas_resueltas` | 3,8852 | 244 generaciones declaradas (`V90-4`) | **no**: fuera de presupuesto |
| `capacidad_solo_tejido` | 3,75 | una ablación con `p < 0,05` | **no**: R126 lo prohíbe |
| `nodos_fisicos` | 3,33 | hardware | **no**: R41/R10 |

**Y la regla que impide cobrar antes de tiempo:** una palanca no se cobra hasta que el binario la
ejecute y un test lo demuestre (R8, R150, R151). Por eso `examples/palancas-v92.json` existe desde la
fase 0 con `estado: medida_no_cableada` y `test_que_lo_demuestra: ""`.

---

## 9 · Cómo se sabe que esta fase está cerrada

```bash
python scripts/estado-ronda.py            # RONDA 92 · SIGUIENTE FASE: 0 · progreso n/84
python scripts/check-constancia.py        # ninguna fase sin artefacto
python scripts/check-fase.py 0            # cada ticket cerrado tiene su artefacto
bash scripts/preflight.sh                 # verde o no se commitea
```

El libro de obra se generó con un script que **cuenta** los 84 tickets y aborta si el reparto no
cuadra con el declarado, para que el entero de R132 no sea una cifra escrita a mano:

```
tickets 84 · reparto [9, 8, 9, 8, 9, 8, 9, 8, 8, 8] · suma 84
```
