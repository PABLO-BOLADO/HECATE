# Las cuatro tareas ganadoras de los bancos ciegos, una por una

- **Fecha:** 2026-11-06
- **Ticket:** T26
- **Regla:** R57 · [ADR 0104](../adr/0104-fragile-or-artifact.md)
- **Datos:** `examples/collective-intelligence-v79-ciego-{1,2}-p1.json`, campo `por_tarea`

## 1 · Las cuatro

| banco | tarea | categorías | tejido | mejor célula | **margen** |
| --- | --- | --- | ---: | ---: | ---: |
| ciego 1 | **CIEGO-018** | `creatividad` + `depuracion` | 0,7149 | 0,5744 | **+0,1405** |
| ciego 1 | CIEGO-063 | `conocimiento` + `depuracion` | 0,6298 | 0,5950 | +0,0348 |
| ciego 1 | CIEGO-067 | `creatividad` + `matematicas` | 0,6040 | 0,5787 | +0,0253 |
| ciego 2 | CIEGO-003 | `codigo` + `conocimiento` | 0,6102 | 0,5777 | +0,0325 |

**Tres de las cuatro ganan por menos de 0,035.** La cuarta, CIEGO-018, gana por 0,1405 y es la única
victoria holgada de toda la ronda ciega.

## 2 · Qué tienen en común: nada que se pueda usar

Se buscó un patrón por categoría, y **no lo hay**:

| categoría | apariciones en las 4 ganadoras |
| --- | ---: |
| `depuracion` | 2 |
| `creatividad` | 2 |
| `conocimiento` | 2 |
| `codigo` | 1 |
| `matematicas` | 1 |
| `razonamiento` | 0 |
| `uso_herramientas` | 0 |

**Las cuatro ganadoras no comparten ninguna categoría.** `razonamiento` y `uso_herramientas` —los
nichos del único `Specialist`— **no aparecen en ninguna**. Eso es coherente con que la configuración
`specialist` valga 0,085 en los dos bancos: el banco no pide su nicho.

Con cuatro casos, buscar un patrón categorial sería contar cuatro monedas. Lo honesto es decir lo que
se ve: **no hay patrón en cuatro casos, y cuatro casos no hacen un patrón.**

## 3 · El detalle que sí se puede afirmar: la distribución

Si el tejido tuviera una ventaja sistemática, el margen se distribuiría con una cola hacia lo
positivo. Lo observado es lo contrario:

| banco | márgenes de las ganadoras |
| --- | --- |
| ciego 1 | +0,1405 · +0,0348 · +0,0253 |
| ciego 2 | +0,0325 |

**Una ganadora con margen grande y tres raspando el umbral.** Y frente a ellas, el barajado saca 3 y 1
respectivamente. La lectura más económica: **CIEGO-018 es una tarea donde el juez puntuó alto a la
concatenación por razones del texto**, no por composición.

## 4 · Comparación con las ganadoras del banco ampliado

| banco | margen máximo | margen mediano |
| --- | ---: | ---: |
| ampliado (v77, 7 ganadoras) | +0,2545 | +0,0901 |
| **ciego 1 (3 ganadoras)** | **+0,1405** | **+0,0348** |
| **ciego 2 (1 ganadora)** | **+0,0325** | **+0,0325** |

**Los márgenes de los bancos ciegos son entre dos y cinco veces menores** que los del ampliado. Si el
efecto fuera una propiedad del tejido, no debería encogerse al cambiar la fuente: debería mantenerse.

## 5 · Conclusión del ticket

**Cuatro ganadoras no sostienen una tesis.** Una de ellas gana por margen claro y tres por centésimas;
el barajado produce el mismo número de ganadoras en los dos bancos; y no comparten categoría. Con eso
no se puede escribir «el organismo supera a su mejor célula» en ningún documento del proyecto.

Este ticket **no cierra la pregunta de si la composición puede funcionar**: cierra la de si **estos**
datos la demuestran. No la demuestran.
