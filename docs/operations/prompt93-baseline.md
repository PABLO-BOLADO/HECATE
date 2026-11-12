# Baseline · ronda 93

> **T1 · T2** · R129 (libro de obra) · R132 (84 tickets) · R157 (presupuesto repartido)
> Punto de partida: `v4.3.10` en `8d2e898`. **Nada de este documento se cita de memoria.**

## 1 · El repositorio, con su comando

| comprobación | valor | comando |
| --- | --- | --- |
| `git describe --tags` | **`v4.3.10`** | `git describe --tags` |
| `git rev-parse HEAD` | **`8d2e898ddeb8c6b1a4868751b2dbed20dd7b525f`** | idem |
| `v4.3.10^{commit}` | **`8d2e898…`** (el tag apunta a HEAD) | `git rev-parse 'v4.3.10^{commit}'` |
| `origin/main` | **`8d2e898…`** (publicado) | `git ls-remote origin refs/heads/main` |
| `git status --porcelain` | **0 líneas** | idem |
| `Cargo.toml` | **`4.3.10`** | `grep -m1 ^version Cargo.toml` |

## 2 · Las cifras, de `examples/metrics.json`

| cifra | valor |
| --- | ---: |
| `verify_steps` | **132** (127 con `SKIP_RUST=1`) |
| `rust_tests` | **1420** (1414 + 6 ignorados) |
| `python_tests` | **927** |
| `docs_count` | **817** |
| `adr_count` | **188** |
| último ADR | **0197** → **0198 libre** |
| capacidad | **68,23** |
| base de R38 | **68,92** |
| objetivo `v4.4.0` | **70,92** |
| backlog | **8 abiertos de 15**, **0 huérfanos** |

## 3 · H1 · El brazo sin instrucción está truncado

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/calidad-banco-v92-analisis.json'));print({k:v['tokens'] for k,v in d['brazos'].items()})"
```

Salida:

```
{'con_instruccion': {'media': 28.6, 'p50': 15.0, 'min': 2.0, 'max': 96.0},
 'sin_instruccion': {'media': 95.97, 'p50': 96.0, 'min': 92.0, 'max': 96.0}}
```

**`min = 92` con `max = 96` y tope de 96.** Una distribución natural no empieza en 92 y acaba en 96.
**Ninguna de las 140 respuestas del brazo de control baja de 92 tokens**: todas llegan al tope.

**La firma está en el `min`, no en la media.** La media (95,97) y el `p50` (96) parecen «verbosidad»;
el `min` de 92 dice que es un corte.

**El brazo con instrucción también está truncado en su cola**: `max = 96` con `p50 = 15` significa que
algunas llegan al tope. Cuántas es T11; el volcado no publica hoy ese recuento, y ése es el defecto de
R154.

## 4 · H2 · La meta del `throughput` y el ítem hablan unidades distintas

**La meta, con su procedencia.** `scripts/measure-api-latency.py:276` calcula:

```python
throughput = e2e_500["tokens"] / (e2e_500["ms"] / 1000.0)
```

**tokens ÷ segundos = tokens/s.** Y `scripts/compute-capacity.py:76` hereda ese número:

```python
META_THROUGHPUT_T_S = 40.0
```

**El ítem, con su unidad.** `examples/calidad-banco-v92-analisis.json` publica
`throughput_tareas_por_s = 0,5534` para `con_instruccion`, y `compute-capacity.py:856` lo divide entre
la meta:

```
estado cargado  = 0,5534 / 40        = 0,013835   ← tareas/s contra una meta en tokens/s
estado correcto = 17,2919 / 40       = 0,432298   ← tokens/s contra tokens/s
delta = (0,432298 − 0,013835) × 0,02 × 100       = +0,8369 puntos
```

**El factor es 31,25, y no es un número mágico: son los tokens por tarea.**
`examples/throughput-v92.json` mide `tokens_totales = 626` sobre `muestras = 20` → **31,3 tok/tarea**,
y `0,5534 tareas/s × 31,3 tok/tarea = 17,32 tokens/s ≈ 17,29` (el agregado medido).

### La corrección al número del prompt, con su cifra

El prompt cita **`17,2259`** como «lo que mide `throughput-v92.json`». Al comprobarlo, ese valor
**existe una sola vez** en el artefacto y es **una de las 5 corridas** (`muestras: 4`,
`tokens_totales: 178`), no el agregado. El agregado que el propio artefacto declara es
**`throughput_medido_t_s: 17.2919`**.

| cifra | valor | estado resultante |
| --- | ---: | ---: |
| el prompt (una corrida) | 17,2259 | 0,430648 |
| **el agregado del artefacto** | **17,2919** | **0,432298** |

La diferencia es **0,0017 de estado** y **+0,0023 de puntos**. No cambia ninguna predicción, y se
publica la del agregado porque es la que el artefacto sostiene.

## 5 · H3 · El cuello, con su margen y su precio

| ítem | peso | estado | margen | precio |
| --- | ---: | ---: | ---: | --- |
| `tareas_compuestas_resueltas` | 0,04 | **0,028689** | **3,8852** | **244 generaciones** |
| `capacidad_solo_tejido` | 0,06 | 0,375000 | 3,7500 | no medible (`p = 0,7266`) |
| `nodos_fisicos` | 0,05 | 0,333333 | 3,3333 | hardware |
| `coherencia` | 0,03 | 0,000000 | 3,0000 | retirada (R121) |

**Solo el primero se puede pagar esta ronda**, y sus cuatro bancos se midieron con el **contrato
viejo**: re-medirlos es también R152.

## 6 · Las siete predicciones, escritas ANTES de medir (R12, R73)

| # | predicción | criterio de falsación |
| --- | --- | --- |
| **P1** | el `throughput` corregido de unidad vale **0,4323 ± 0,02** | fuera de banda → hay otro factor además del de 31,3 tokens/tarea |
| **P2** | con un tope que no corte, el brazo **sin** instrucción sube su nota **≥ +0,15** | < +0,05 → el truncamiento no explica la caída y la comparación de la ronda 92 era válida |
| **P3** | el **porcentaje truncado** del brazo con instrucción es **≤ 25 %** | > 40 % → las dos notas del trade eran cotas inferiores |
| **P4** | los cuatro bancos compuestos con el contrato nuevo dan **≥ 2 confirmaciones** | ≤ 1 → el cuello no se mueve y la ruta D queda falsada |
| **P5** | la base del cuello sube de 7/61 a **≥ 10/61** | sigue en 7 → la composición no cambia con el contrato y el cuello es el pool |
| **P6** | la capacidad final es **≥ 70,92** | < 70,92 → `v4.3.11` y el techo se actualiza (R147) |
| **P7** | el traspaso repite **0** fases y salta **0** | > 0 → el ledger no sirve |

**P2 y P3 son la prueba del instrumento.** Si P2 falla, la ronda 92 tenía razón; si P3 falla, **las
dos notas del trade eran cotas inferiores**.

## 7 · El presupuesto, repartido por fase (R157)

| fase | generaciones | justificación |
| --- | ---: | --- |
| 3 · el brazo truncado, re-medido | **175** | 140 del brazo sin instrucción (todas truncadas) + 35 de la cola del brazo con instrucción. Cierra un hueco del instrumento, no abre uno nuevo (R157.3) |
| 5 · los cuatro bancos compuestos | **244** | cierra el cuello que el ADR 0197 nombró y `V90-4`, que lleva abierto desde la ronda 90 |
| 0, 1, 2, 4, 6, 7, 8, 9 | **0** | leen del árbol, corrigen código o deciden |
| **total** | **419** | **≤ 500** ✔ |

**Los dos trabajos caros cierran huecos ya abiertos** (`V90-4` y el truncamiento de la ronda 92).
Ninguno abre deuda nueva, que es lo que R157.3 exige para ordenarlos antes que cualquier otro.

## 8 · Deudas heredadas, declaradas y no tapadas

1. **El libro de la ronda 92 tiene la fase 9 sin `sha`.** Se commiteó y etiquetó después de escribirlo,
   así que `estado-ronda.py` mostraba `commits 9/10`. Es legal (R128 permite el hueco contiguo al
   final) y el commit es `8d2e898`, que es lo que dice el tag. **No se rellena ahora**: hacerlo exigiría
   un commit después del tag de la 92. Se hereda declarado.
2. **`RONDA_ACTUAL = 90` en `compute-capacity.py:276`, escrito a mano.** La ronda vigente es la 93: la
   antigüedad de todas las fuentes sale **3 rondas corta**. `check-rules.py` ya lo documenta
   (`_ronda_vigente()` lo deriva del disco para otras comprobaciones) pero **no lo compara**. Se corrige
   en la fase 7 con su medición, porque cambia `antiguedad` y `stale` y eso mueve el tablero.
3. **`verify.sh:1589` y `:1610`** siguen dando `command not found` para `invertido` y `superado_por`
   (comillas dobles con backticks dentro). Vive desde la ronda 91. Se corrige en la fase 0 si el paso
   que lo contiene se toca; si no, se declara otra vez.

## 9 · `tickets_declarados: 84` (R132)

Los identificadores son **T1–T84 contiguos**, así que son **84 tickets** sin discusión. Al contar por
rangos, el reparto real es:

| fase | rango | tickets |
| --- | --- | ---: |
| 0 | T1–T9 | 9 |
| 1 | T10–T17 | 8 |
| 2 | T18–T26 | 9 |
| 3 | **T27–T35** | **9** |
| 4 | T36–T43 | 8 |
| 5 | T44–T53 | 10 |
| 6 | T54–T61 | 8 |
| 7 | T62–T69 | 8 |
| 8 | T70–T77 | 8 |
| 9 | **T78–T84** | **7** |
| **total** | **T1–T84** | **84** |

**La cabecera de §6 del prompt dice 8 en la fase 3 y 8 en la fase 9**, pero sus propios rangos dan 9 y
7. Los dos errores se compensan y el total (84) es correcto, que es lo que importa: es el mismo defecto
que el cuarto número de la puerta, y se resuelve **contando el libro** y no la cabecera. El libro
(`rounds/v93/ledger.json`) es el que manda y `tickets_declarados` se pone a lo que contiene, con la nota
de conteo escrita, como hizo la ronda 92.
