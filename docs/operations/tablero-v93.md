# El tablero · ronda 93

> Ticket T68 del prompt 93. Ordenado por **margen × antigüedad de la fuente** (R135) con las
> **palancas no cableadas primero** (R150). Sustituye a [`tablero-v93`] de la ronda anterior.

## 1 · La cifra, y lo que la mueve

**Capacidad: 69,07.** Base de R38: **68,92**. Objetivo del minor: **70,92**.

| lectura | valor | fuente |
| --- | ---: | --- |
| capacidad vigente | **69,07** | `compute-capacity.py --quiet` |
| Δ sobre la base del release | **+0,15** | 69,07 − 68,92 |
| Δ sobre 64,74 con umbrales base (R90) | **−2,58** | `check-capacity-delta.py --json` |
| Δ de definición (no cuenta) | +6,91 | ídem |
| **¿R38 (+2,00)?** | **no** | las dos lecturas dicen que no |

**Las dos lecturas se publican.** Quedarse con la favorable es elegir el denominador después de ver el
numerador.

## 2 · Lo que la ronda movió, y lo que no

| ítem | antes (r92) | ahora (r93) | Δ estado | Δ puntos |
| --- | ---: | ---: | ---: | ---: |
| `throughput` (la unidad, H2) | 0,013835 | **0,432297** | +0,418462 | **+0,8369** |

**Ese es el único movimiento de la ronda, y viene entero de corregir una unidad** (R155). Los otros 24
ítems no se han tocado: el contrato nuevo se midió, sus dos predicciones (P4, P5) se falsaron, y por
eso **no se recableó** (R152).

## 3 · El tablero, por margen × antigüedad (R135)

| # | ítem | peso | estado | margen | precio | antigüedad | ¿palanca cableada? |
| ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| **1** | `tareas_compuestas_resueltas` | 0,04 | 0,0287 | **3,8852** | **798 gen.** (los 3 bancos que faltan) | r92 | **sí**, pero la base no se mueve sola |
| **2** | `capacidad_solo_tejido` | 0,06 | 0,3750 | **3,7500** | **480 gen.** | r87 | no: `p = 0,7266` |
| **3** | `nodos_fisicos` | 0,05 | 0,3333 | **3,3333** | $360 | r75 | **no: hardware** (R41/R10) |
| **4** | `coherencia` | 0,03 | 0,0000 | 3,0000 | — | r87 | **retirada** por su control (R121) |
| **5** | `calidad_del_banco` | 0,04 | 0,5049 | 1,9804 | re-medir | r92 | sí |
| **6** | `acierto_del_banco` | 0,02 | 0,3500 | 1,3000 | re-medir | r92 | sí |
| **7** | `versatilidad` | 0,02 | 0,0000 | 2,0000 | **0,40 ya perdidos** | r87 | sí, y no se adopta (§4) |
| **8** | `cobertura_coste` | 0,04 | 0,6714 | 1,3144 | 480 gen. | r91 | **no: invertido** |
| **9** | `robustez_en_dificil` | 0,04 | 0,5250 | 1,9000 | — | r77 | sí |
| **10** | `calibracion` | 0,04 | 0,6700 | 1,3200 | — | r77 | sí |

**Las cuatro primeras filas suman 13,97 de margen y ninguna se puede cobrar esta ronda**: la 1 necesita
798 generaciones, la 2 necesita 480 y un cambio de régimen, la 3 es hardware, la 4 está retirada.

## 4 · Las dos que parecían gratis, y no lo son

### `versatilidad`: los 0,40 que el prompt daba por presentes

`eje-versatilidad-v89.json` vale 0,2000 y **no está cableado**. `ARTEFACTOS_DE_EJE` apunta al `v87`
(0,0000), medido sobre el banco ciego `ciego-1-v82` con sello. El propio artefacto lo dice:

```
"no_adoptado": true,
"no_adoptado_motivo": "cambio de banco: ... Un numero que sube al cambiar de banco
                       no es un numero que sube.",
"precio_de_adoptarlo": 0.4
```

**Adoptarlo daría +0,40 puntos y no se hace**: el banco cambió, y un número que sube al cambiar de
banco no es un número que sube. Es la lección de la ronda 88 aplicada a un eje.

### `cobertura_coste`: 0,6714 que no aportan nada

Entra en la tabla con estado 0,6714 y **aporta 0,0000** porque `entra_en_la_formula: false` (R144,
`invertido`). **El peso no se redistribuye** (R121). Volver a meterlo sin corregir la monotonía de su
curva subiría la cifra 2,69 puntos por un eje que premia acertar menos.

## 5 · El margen, con su naturaleza

| qué | margen | ¿se puede cobrar? |
| --- | ---: | --- |
| los 4 primeros | **13,97** | **no esta ronda** (generaciones, hardware, retirada) |
| recalcular todo el tablero | 31,08 | margen total publicado por la ronda 88 |
| alcanzable con palancas de software | ~24,7 | menos `nodos_fisicos` (3,33) y `coherencia` (3,00) |

**De los 31,08 de margen, 6,33 no son alcanzables por software** y el resto exige generaciones que no
caben en 419.

## 6 · Por qué el ítem nombrado no se cobra

El ítem nombrado para llegar a 70,92 es `tareas_compuestas_resueltas`, con margen **3,8852**. La rampa
está ejecutada ([`rampa-compuestas-v93.json`](../../examples/rampa-compuestas-v93.json)):

| escenario | base necesaria | tareas de 61 |
| --- | ---: | ---: |
| hoy (1 de 4 confirma) | 0,1148 | 7 |
| los 4 confirman, base de hoy | 0,1148 | 7 |
| objetivo 0,53 con **4 de 4** | 0,5300 | **32,3** |
| objetivo 0,53 con **3 de 4** | 0,7067 | **43,1** |

**Mover las confirmaciones vale +0,3443 como máximo.** Cobrar el margen entero exige que el tejido
resuelva **32 de 61** tareas compuestas en vez de 7: un factor **4,6×**. Eso es un cambio de régimen
del método, no del instrumento.

## 7 · El comando

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
.venv/Scripts/python.exe scripts/rampa-compuestas-v93.py
```
