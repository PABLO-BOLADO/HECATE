# ADR 0169 · El consenso se aplica por categoría, no sobre el banco entero

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R104, R105, R107, R123, R73

## Contexto

La ronda 88 publicó, en `docs/benchmarks/bancos-componibles-v88.md`, que `consenso_numerico` resuelve
**11 de 20** en matemáticas frente a **9** de la selección. Lo publicó con el título «La mejor noticia
del banco» y lo desestimó en la misma página con el motivo correcto: **diferencia real pero no
significativa con este `n`**, `p` bilateral **0,50** con 2 contra 0.

**Mantener esa desestimación es lo honesto**, y este ADR no la revierte. Lo que cambia es otra cosa:
R104 dice que adoptar una estrategia **distinta por categoría** exige ADR propio. La ronda 89 tiene
ahora la tabla que faltaba, medida sobre respuestas reales.

## La tabla que decide

Medida sobre `examples/emergence-raw.json` (100 tareas × 3 células, cero generaciones nuevas):

| categoría | tareas | `seleccion` | `consenso_numerico` | `verificacion_cruzada` |
| --- | ---: | ---: | ---: | ---: |
| matemáticas | 20 | **18** | **18** | **18** |
| conocimiento | 20 | 11 | 11 | 11 |
| razonamiento | 20 | 5 | 5 | 5 |
| código | 20 | 3 | 3 | 3 |
| creatividad | 20 | 0 | 0 | 0 |
| **total** | **100** | **37** | **35** | **37** |

**El consenso no gana en ninguna categoría y pierde 2 en el total.** La diferencia 11 contra 9 de la
ronda 88 no se reproduce en este banco: aquí empatan en matemáticas, 18 contra 18.

## La decisión

**No se adopta `consenso_numerico` por categoría.** No porque la desestimación de la ronda 88 lo
impida, sino porque **la tabla nueva no lo respalda**: donde la ronda 88 vio 11 contra 9, esta mide 18
contra 18. Adoptar una estrategia que no gana en ninguna de las cinco categorías sería mover el
instrumento para que la cifra suba.

**Lo que sí se adopta** es el criterio, y es la parte que sobrevive:

1. **Una estrategia se elige por categoría, con la tabla de esa categoría delante.** Nunca por el
   total: el total mezcla 20 tareas de aritmética con 20 de creatividad, y una media de los dos no
   describe ninguno.
2. **Una diferencia publicada y desestimada sigue desestimada** hasta que un banco con `n` suficiente
   la repita. No se re-mide (R14); se espera a un banco nuevo.
3. **La categoría se declara antes de medir** (R107), no se elige después de ver dónde gana cada
   estrategia. Elegir la categoría después es el mismo defecto que elegir el denominador después.

## Por qué no se aplica el consenso «donde gana»

Porque **no gana en ningún sitio de este banco**. Y si ganara en uno con 2 de diferencia sobre 20
tareas, `p = 0,50` diría que el efecto no se distingue del azar: adoptarlo sería reclamar como victoria
una diferencia que el propio banco no sostiene, que es el defecto que R73 y el §11 del encargo prohíben
expresamente.

## Consecuencias

- `docs/benchmarks/verificacion-v89.md` publica la tabla por categoría en **todas** sus tablas de
  cierre, no solo en el total.
- `examples/composicion-bancos-v89.json` es el artefacto canónico de esta decisión, con
  `por_categoria` y `total` separados.
- **La ronda 90 hereda una pregunta concreta**: si el pool mejora (fase 3), ¿vuelve a abrirse la
  diferencia 11 contra 9? Esa medición necesita un banco con más tareas por categoría, no otra pasada
  sobre las mismas 20.

## Lo que no cambia

- **R73 sigue vigente**: `P(X ≥ k)` se calcula antes de concluir.
- **La desestimación de la ronda 88 no se toca.** Este ADR la cita y la respeta.
- **R38 sigue en +2,00.** Nada de este ADR mueve un umbral.
