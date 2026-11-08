# Coherencia con la métrica de R93 · ronda 83

- **Ticket**: T36–T42 del prompt 83 reformulado
- **Reglas**: R75, R92, R93, R98
- **ADR**: [`0125-coherence-vs-random.md`](../adr/0125-coherence-vs-random.md)
- **Artefacto**: `examples/coherencia-v83.json`
- **Errata que sustituye**: [`errata-coherencia-v83.md`](errata-coherencia-v83.md)

## 1 · La fórmula

$$\text{coherencia} = \frac{\text{supervivientes}}{\text{consultadas}}$$

- **`supervivientes`**: células consultadas cuyo **contenido contribuye** a la respuesta final.
- **`consultadas`**: 3 por tarea.
- **Suelo 0, techo 1.** El suelo es alcanzable: un método estricto sin mayoría devuelve 0 y lo declara.

## 2 · El rango y su lectura

| supervivientes | coherencia | lectura |
| ---: | ---: | --- |
| 0 de 3 | **0,0000** | la agregación no usa ninguna: composición rota |
| 1 de 3 | **0,3333** | selección, no composición ← **el v4.3.1 estaba aquí** |
| 2 de 3 | **0,6667** | composición parcial · umbral de R93 |
| 3 de 3 | **1,0000** | composición completa |

## 3 · Lo medido

### Banco ciego 1 · 80 tareas · sello `a64c19bf7e6b…`

| método | superv./tarea | coherencia | tareas que componen |
| --- | ---: | ---: | ---: |
| `seleccion` | 1,000 | **0,3333** | 0,0 % |
| `consenso_numerico` | **1,650** | **0,5500** | 38,8 % |
| `consenso_textual` | 1,150 | 0,3833 | 13,8 % |
| `union_corroborada` | 1,450 | 0,4833 | 33,8 % |

### Banco ciego 2 · 60 tareas · sello `40b883d4cb85…`

| método | superv./tarea | coherencia | tareas que componen |
| --- | ---: | ---: | ---: |
| `seleccion` | 1,000 | **0,3333** | 0,0 % |
| `consenso_numerico` | 1,250 | 0,4167 | 21,7 % |
| `consenso_textual` | 1,217 | 0,4056 | 20,0 % |
| `union_corroborada` | **1,317** | **0,4389** | 30,0 % |

**`seleccion` da 0,3333 exacto en los dos bancos.** No es casualidad: devuelve **un** superviviente
por tarea, siempre, sobre tres consultadas. Es el suelo estructural.

## 4 · El control negativo

| control | banco 1 | banco 2 | desenlace |
| --- | ---: | ---: | --- |
| **ablación** (se vuelve a selección) | 0,5500 → **0,3333** | 0,4389 → **0,3333** | **`efecto real`** |
| orden barajado | 0,5500 → 0,5500 | 0,4389 → 0,4389 | `artefacto` |
| respuestas de otra tarea | 0,5500 → 0,5500 | 0,4389 → 0,4389 | `artefacto` |

**Sólo la ablación discrimina.** Los otros dos se publican porque fallan, y su fallo tiene causa:

> La coincidencia entre células es una propiedad **del par**, no de la tarea ni del orden. Dos modelos
> que coinciden en una tarea coinciden en otra. **Un control que no puede destruir el supuesto no
> distingue un instrumento vivo de uno muerto.**

## 5 · Comparación con la cifra retractada

| | `v4.3.1` (retractado) | `v4.3.2` (R93) |
| --- | ---: | ---: |
| fórmula | `usadas / consultadas` | `supervivientes / consultadas` |
| qué cuenta `usadas` | respuestas **idénticas a la elegida** | respuestas cuyo **contenido sobrevive** |
| suelo | **1/3 por construcción** | **0** |
| techo práctico con pool diverso | **1/3** | 1 |
| efecto de un pool más diverso | **baja el eje** | no lo mueve |
| control | `randint(0,3)`, media 1,5 — **otra distribución** | ablación, mismo estadístico |
| cifra | 0,3750 / 0,3889 | **0,5500 / 0,4389** |
| lectura publicada | «peor que el azar» | «selección, no composición» |

**La cifra sube, y eso no es lo importante.** Lo importante es que ahora **puede bajar**: un sistema
que no componga da 0,3333 y uno que destruya respuestas daría 0.

## 6 · Nivel del eje

| banco | coherencia | umbral R93 (2/3) | % que compone | umbral (50 %) | nivel |
| --- | ---: | --- | ---: | --- | --- |
| ciego-1 | 0,5500 | no | 38,8 % | no | **`manifiesta parcial`** |
| ciego-2 | 0,4389 | no | 30,0 % | no | **`manifiesta parcial`** |

**El cuello tiene nombre: el pool no converge lo suficiente.** Con seis células que discrepan en la
mayoría de las tareas, que dos coincidan es el máximo alcanzable sin una generación de síntesis.

**Plan**: la síntesis cuesta una generación por tarea y su efecto **no está medido**. Se declara como
`propuesta_con_ADR` con su coste (M, 12–16 h) y su condición de desbloqueo
(`solo_tejido > solo_router` con `p < 0,05`).

**Ningún veredicto cierra la línea.**
