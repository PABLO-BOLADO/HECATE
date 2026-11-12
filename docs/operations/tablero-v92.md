# Tablero · ronda 92

> **R135** (ordenar por margen × antigüedad) + **R150** (las palancas no cableadas van primero)
> **T73** · leído de `compute-capacity.py --json`, no de memoria

## 1 · Primero, las palancas

R150 manda poner delante **cualquier palanca medida y no cableada**: es el margen más barato del
proyecto porque el trabajo de medirla ya está hecho.

| palanca | estado | puntos | test de extremo a extremo |
| --- | --- | ---: | --- |
| `verbosidad_instruccion_sistema` | **`cableada` y cobrada** | **+4,774** | `crates/core/hecate-node/tests/instruccion_generacion.rs` (5 tests, con negativo) |

**No queda ninguna palanca en `medida_no_cableada`.** La única que había se cobró en la fase 7 con
las 140 tareas del banco canónico.

## 2 · Después, los ítems que quedan, por margen × antigüedad

Los cinco mayores márgenes de la fórmula:

| ítem | peso | estado | margen | antigüedad | ¿se puede mover? |
| --- | ---: | ---: | ---: | ---: | --- |
| `cobertura_coste` | 0,04 | **0,0000** | 4,0000 | 0 | **no**: retirado por invertido (R144, ADR 0189) |
| `tareas_compuestas_resueltas` | 0,04 | 0,0287 | 3,8852 | 12 | **no** en esta ronda: 244 generaciones (`V90-4`) |
| `capacidad_solo_tejido` | 0,06 | 0,3750 | 3,7500 | 3 | **no**: `p = 0,7266`, no medible (R126) |
| `nodos_fisicos` | 0,05 | 0,3333 | 3,3333 | 0 | **no**: hardware bloqueado (R41, R10) |
| `coherencia` | 0,03 | **0,0000** | 3,0000 | 3 | **no**: `entra_en_la_formula: false` (R121) |

**Los cinco mayores márgenes están todos bloqueados**, cada uno por una regla distinta y ninguna por
falta de esfuerzo. Eso es lo que el tablero tiene que decir: no queda margen barato.

## 3 · Lo que la ronda 92 sí movió

| ítem | antes | ahora | delta |
| --- | ---: | ---: | ---: |
| `latencia_p50` | 0,13418 | **1,00000** | **+5,195** |
| `tokens_por_tarea` | 0,241468 | 0,52448 | **+0,849** |
| `calidad_del_banco` | 0,564500 | 0,504900 | **−0,238** |
| `acierto_del_banco` | 0,644900 | 0,350000 | **−0,590** |
| `throughput` | 0,235000 | 0,013835 | **−0,442** |
| **suma** | | | **+4,774** |

**`latencia_p50` está saturado**: 1,0000 es el techo de la fórmula (`1 430 ms`) y ya no puede dar
más. Su margen pasa a **0,0000**, así que el ítem con más peso de los seis deja de ser una palanca.

## 4 · Qué queda por hacer, con su precio

| candidato | puntos si se moviera del todo | precio | ¿bloqueado? |
| --- | ---: | --- | --- |
| `tareas_compuestas_resueltas` → 1,0 | **+3,885** | 244 generaciones sobre el banco compuesto | presupuesto, no hardware |
| `capacidad_solo_tejido` → 1,0 | **+3,750** | más tareas que distingan tejido de célula (`n = 8` hoy) | **potencia**, no hardware |
| `nodos_fisicos` → 1,0 | **+3,333** | una segunda máquina física | **hardware** |
| `cobertura_coste` → 1,0 | **+4,000** | re-medir su banco con una curva monótona | **instrumento** |
| `versatilidad` → 1,0 (v89) | **+0,400** | adoptar el banco de la ronda 89 | **comparabilidad** |

**El más barato de los cinco es el de 3,885 puntos**, y no está bloqueado por hardware: está
bloqueado por presupuesto de generación. Es el candidato nombrado para la ronda 93.

## 5 · Lo que el tablero dice del release

Con **68,23** y una base de **68,92**, faltan **0,69** para volver a la base y **2,69** para el
objetivo de la `v4.4.0`. **Ninguno de los cinco márgenes bloqueados se puede cobrar esta ronda**, y el
que se cobró (+4,774) ya está dentro de la cifra.

Conclusión: **R38 no se cumple** y el release es **`v4.3.10`** (R147, ADR 0197).
