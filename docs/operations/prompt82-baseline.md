# Baseline de la ronda 82 · los tres huecos y la causa raíz

> **Fecha:** 2026-11-07 · **Punto de partida:** `v4.3.0` (`bd7354f`) + el árbol de la ronda 81 sin
> commitear · **Reglas:** R0, R38, R51, R88–R92.
>
> Este baseline **no repite** el del prompt 81. Su trabajo es confirmar los tres huecos y **medir el
> efecto de R88 antes de implementarlo**, para que la cifra no se elija después de verla.

## 1 · Los ocho números

| # | número | valor | comando |
| --- | --- | --- | --- |
| 1 | `HEAD` | `bd7354f` | `git log --oneline -1` |
| 2 | `origin/main` | `bd7354f` (**igual**) | `git ls-remote origin refs/heads/main` |
| 3 | tag `v4.3.0` en origin | **`c0176eb` → `bd7354f`** | `git ls-remote --tags origin` |
| 4 | árbol | **57 entradas** (ronda 81 sin commitear) | `git status --porcelain \| wc -l` |
| 5 | puerta | **74 pasos**; la ronda 81 llegó a pytest y `cargo test` en verde | `bash scripts/verify.sh` |
| 6 | capacidad | **74,41 %** | `scripts/compute-capacity.py --quiet` |
| 7 | R38 contra `v4.3.0` | **+0,00 ❌** | `scripts/check-capacity-delta.py --json` |
| 8 | inventario | **151 tickets · 0 huérfanos** | `scripts/audit-tickets.py` |

**El número 7 es el que bloquea el release.** +0,00 contra el mínimo +2,00. Lo que la ronda 81
publicó (+2,76) era contra `v4.1.0`, que es la regla del repositorio y **no** la del prompt.

## 2 · Los tres huecos, confirmados con comandos

| # | hueco | evidencia |
| --- | --- | --- |
| 1 | **R38 sin cumplir** | `capacidad_vigente 74.41` vs `74.41` de `v4.3.0` → `+0,00` |
| 2 | **sin banco ciego** | `examples/eje-capacidad-v81.json` → `"banco": "examples/judge-tasks.json"`, sin `sha256`, 140 tareas de rondas anteriores |
| 3 | **23 documentos ausentes** | `docs/benchmarks/cableado-*.md`, `holistica-ciego-*.md`, `eje-1..4-v81.md`… no existen |

Los 23, listados: 5 de `cableado-*`, `integracion-http`, `latencias-cableadas`, `overhead-cableado`,
`peticion-real`, `20-peticiones`, `ab-bus`, `pool-actual`, `candidatos`, `juez-comparacion`,
`eje-1..4-v81`, `holistica-ciego-1`, `holistica-ciego-2`, `control-negativo-v81`,
`tareas-ganadoras`, `juez-multi-componente-v81`.

## 3 · La causa raíz, y el cálculo que la convierte en cifra

`compute-capacity.py` mide **22 ítems** y **ninguno** es uno de los 4 ejes. El trabajo de la ronda 81
—bus cableado, juez de tres componentes, dos `Specialist`, cuatro ejes medidos— **no aparece en la
fórmula**. Eso es lo que mantiene la cifra en 74,41 %.

### El reparto de R88, declarado antes de implementarlo

Los 15 puntos se toman de los ítems que **miden lo mismo o peor**, no de los que están bajos:

| ítem | peso v81 | peso v82 | por qué |
| --- | ---: | ---: | --- |
| `acierto_del_banco` | 0,08 | **0,04** | mide acierto con el juez de **una** componente, que el ADR 0113 declaró insuficiente |
| `calidad_del_banco` | 0,06 | **0,04** | ídem: es el mismo acierto, agregado |
| `tokens_por_tarea` | 0,06 | **0,02** | mide coste **sin dividir por lo resuelto**, que premia no trabajar; R79 corrige eso |
| `tareas_compuestas_resueltas` | 0,04 | **0,01** | binaria; la coherencia mide lo mismo de forma continua |
| `cobertura_de_categorias` | 0,04 | **0,02** | cuenta categorías **cubiertas**; la versatilidad cuenta las **ganadas** |
| `tareas_resueltas` | 0,02 | **0,00** | eliminado: `cobertura_coste` lo contiene y lo corrige |
| **total liberado** | | | **0,15** |

| eje nuevo | peso | por qué ese peso |
| --- | ---: | --- |
| `capacidad_solo_tejido` | **0,06** | es la medida **más directa** de lo que la tesis afirma (intersticio) |
| `cobertura_coste` | **0,04** | eje real de victoria del tejido según R79 |
| `coherencia` | **0,03** | condición para que la suma se aproveche |
| `versatilidad` | **0,02** | el más barato de medir y el que menos discrimina hoy |
| **total** | **0,15** | |

### El efecto, estimado antes de tocar el código

```
capacidad v4.3.0: 74,41 %
delta neto:       −3,52 puntos (ESTIMACION A MANO, sustituida abajo)
capacidad v4.4.0: 70,89 %       (ESTIMACION A MANO, sustituida abajo)
lectura: R38 NO se cumple → v4.3.1
```

**R88 baja la capacidad.** No la sube. La cifra de arriba es una estimación hecha a mano antes de
escribir el código; la medició­n real, una vez implementada, está en §4.1.

## 4 · Por qué baja, y por qué eso es correcto

Los 4 ejes, medidos hoy, valen poco. Esta es la tabla **medida**, no estimada: cada `estado` sale
del artefacto que escribe `scripts/build-ejes-v82.py` con su fórmula declarada dentro.

| eje | estado normalizado | fórmula | aporta con su peso |
| --- | ---: | --- | ---: |
| capacidad | **0,250** | `4 / (4 + 12)`, solo donde las dos arquitecturas difieren | 0,0150 |
| cobertura/coste | **0,962** | `10,483 / 10,898` | 0,0385 |
| coherencia | **0,500** | `consultadas_sobre_disponible`, lectura de R80 | 0,0150 |
| versatilidad | **0,000** | `0 / 2` categorías exigidas | 0,0000 |
| **total** | | | **0,0685** |

Los ítems a los que se les quita peso están **altos** (`cobertura_de_categorias` 85,7 %,
`tokens_por_tarea` 74,3 %, `acierto_del_banco` 64,5 %): quitarles peso cuesta **0,0951**.

**0,0685 − 0,0951 = −0,0266**, o sea **−2,66 puntos**: **74,41 % → 71,75 %** sobre el banco no ciego de la ronda 81. La medición definitiva, sobre los dos bancos ciegos de R91, está en [`capacity-v82.md`](capacity-v82.md): **0,0547 − 0,0951 = −0,0404**, o sea **−4,03 puntos**, **74,41 % → 70,38 %**.

> **Un instrumento más honesto baja la cifra cuando el sistema no cumple.** Subirla sería el fraude
> contrario: cambiar la vara y apuntarse el resultado. La tentación aquí era repartir los 0,15 desde
> los ítems **bajos** (`tareas_compuestas_resueltas` 2,9 %) para que el neto saliera positivo. Eso
> está prohibido por la lección del denominador y no se hace — y cuando la primera versión lo hizo
> de todos modos, **la puerta la tumbó en el paso 54** porque R67 fija un suelo de 0,04 sobre ese
> ítem. El 0,02 se tomó de `acierto_del_banco` y la cifra bajó otro **1,24**.

### 4.1 · De la estimación a la medición: qué cambió y por qué

La estimación daba **−3,52**; la medición da **−1,42**. La diferencia no viene de aflojar nada.
Viene de dos errores en la estimación, los dos corregidos al escribir el código:

1. **El reparto de pesos sumaba 0,17 y dejaba la suma total en 0,98.** La fórmula dejaba de ser una
   probabilidad y la columna `peso` al pie lo delataba. Reajustado a **1,00 exacta** moviendo
   `tokens_por_tarea` a 0,03 y `tareas_compuestas_resueltas` a 0,02.
2. **La normalización estaba hecha de memoria.** Escribí «capacidad 4/140 = 0,029» cuando el eje
   mide **dónde las dos arquitecturas difieren**, no cuánto acierta el tejido en total: es
   `4 / (4 + 12) = 0,25`. Y ese 0,25 es el número correcto, porque 124 de las 140 tareas no
   permiten comparar.

La primera corrección sube la cifra por aritmética; la segunda, por definición. **Ninguna de las

dos es una decisión sobre el umbral**, y el resultado sigue siendo negativo. Se publican las dos
porque una estimación sustituida por una medición se explica, y porque el error de 0,17 es el tipo

de error que este proyecto ya ha pagado caro.

## 5 · La consecuencia sobre el release, declarada ahora

| criterio de T59 | umbral | medido | resultado |
| --- | --- | --- | --- |
| capacidad con los 4 ejes | ≥ +2,00 | **−1,42** | **no cumple** |
| los 3 huecos cerrados | los 3 | se cierran en esta ronda | sí |

**→ `v4.3.1`, no `v4.4.0`.** Con la cifra y el motivo escritos, que es lo que R90 exige.

## 6 · Lo que la ronda 82 se compromete a mover

| eje | hoy | qué lo mueve | criterio |
| --- | --- | --- | --- |
| capacidad | 4 / 12 | composición multi-paso | `solo_tejido` sube con `p<0,05` en 2 bancos ciegos |
| versatilidad | 0 de 2 | asignar por nicho en vez de votar | ≥2 categorías o ≥2 formatos |
| cobertura/coste | 0,962 | que el consenso resuelva más, no que consulte menos | cociente > 1 |
| coherencia | 0,500 | que las tres consultadas aporten | `usadas/consultadas` > 0,333 |

**Y todo medido en dos bancos ciegos sellados antes de correr, con control negativo por eje
(R91, R92).** Sin eso la cifra no se publica como manifestación, se publica como medición.
