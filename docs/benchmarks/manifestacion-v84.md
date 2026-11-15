# Manifestación de los cuatro ejes · ronda 84

- **Ticket**: T52 del prompt 84
- **Reglas**: R78, R82, R87, R92, R93, R102
- **Diagnóstico**: [`diagnostico-corroboracion-v84.md`](../operations/diagnostico-corroboracion-v84.md)
- **Artefactos**: `examples/coherencia-v83.json`, `examples/ejes-ciegos-v82.json`

## 1 · La tabla

| eje | banco 1 (80) | banco 2 (60) | control (**ablación**) | nivel | cuello |
| --- | ---: | ---: | --- | --- | --- |
| **capacidad** | **0,4444** (4/9) | **0,5714** (8/14) | `p = 1,0000` y `0,7905` | `manifiesta parcial` | **agregación** |
| **cobertura/coste** | **0,4205** | **0,5207** | 0,4205 → 0,0000 | `no manifiesta` | **agregación** |
| **coherencia** | **0,5500** (38,8 %) | **0,4389** (30,0 %) | 0,5500 → **0,3333** = `efecto real` | `manifiesta parcial` | **pool no converge** |
| **versatilidad** | **0,0000** (0/2) | **0,0000** (0/2) | brechas uniformes | `no manifiesta` | **agregación** |

## 2 · El control que se usa, y los dos que se descartan

**R92 exige un control por eje. El de la ronda 82 —barajar— no sirve para la composición**, y se
publica la cifra que lo demuestra:

| control | banco 1 | banco 2 | desenlace |
| --- | ---: | ---: | --- |
| **ablación** (se vuelve a selección) | 0,5500 → **0,3333** | 0,4389 → **0,3333** | **`efecto real`** |
| orden barajado | 0,5500 → 0,5500 | 0,4389 → 0,4389 | `artefacto` |
| respuestas de otra tarea | 0,5500 → 0,5500 | 0,4389 → 0,4389 | `artefacto` |

**Los dos que fallan, fallan por la misma causa estructural:** la coincidencia entre células es una
propiedad **del par**, no de la tarea ni del orden. Dos modelos que coinciden en una tarea coinciden en
otra.

## 3 · Los tres cuellos tienen el mismo nombre

**Tres de los cuatro ejes apuntan a la agregación.** No es una coincidencia: es el mismo impuesto
cobrado tres veces.

| eje | qué mide | por qué falla |
| --- | --- | --- |
| capacidad | tareas que el tejido resuelve y la célula no | la composición no llega al **14,6 %** de las tareas difíciles |
| cobertura/coste | tareas por unidad de cómputo | consulta 3 células, usa 1, paga 3 → **0,42×** el router |
| versatilidad | categorías donde el tejido gana | brechas **uniformes** de −0,047 a −0,116: resta igual en las siete |

**La coherencia tiene un cuello distinto y más pequeño:** sube a 0,5500 y no al 2/3 exigido porque el
pool no converge lo suficiente. Con seis células que discrepan en la mayoría de las tareas, que dos
coincidan es el máximo alcanzable sin una generación de síntesis.

## 4 · Lo que ningún eje permite afirmar

- **No se declara `artefacto` como veredicto global.** R82 lo prohíbe.
- **No se declara `manifiesta`** en ningún eje: los dos mejores están en `manifiesta parcial`.
- **No se cierra la línea.** Tres ejes con cuello nombrado y una palanca especificada por eje.

## 5 · La palanca única, y por qué es una sola

**Los tres cuellos de la agregación se desbloquean con la misma pieza: síntesis de fragmentos.**

| cuello | qué haría la síntesis de fragmentos |
| --- | --- |
| capacidad | actuaría en las tareas sin acuerdo, donde hoy no llega nada |
| cobertura/coste | el coste de las 3 células dejaría de pagarse por el valor de 1 |
| versatilidad | dejaría de restar lo mismo en las siete categorías |

**Coste: M, 14–18 h.** Condición de desbloqueo: `solo_tejido > solo_router` en el banco 1 con
`p < 0,05`. Estado: **`propuesta_con_ADR`** (ADR 0131, campo (b) a (e)).

## 6 · La lectura

> **Los cuatro ejes no fallan por cuatro motivos. Fallan por dos: la agregación no compone contenido y
> el pool no converge. El resto es aritmética.**

Y una cosa que sí funciona y no cuesta: **componer por consenso sube la coherencia de 0,3333 a 0,5500
con los mismos 41 aciertos y los mismos 7 461 tokens.** Está medido, y no se ha traducido en cobertura
porque **el consenso sólo se dispara donde la tarea ya era fácil**.
