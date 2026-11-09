# El cuello, nombrado con su tabla

> **Ronda 89, T8.** **R134** ([ADR 0166](../adr/0166-bottleneck-with-table.md)) y **R97** (diagnóstico
> antes de atacar).
>
> **La tabla manda.** Si la tabla contradice el nombre, se corrige el nombre y se publica la
> corrección con su cifra.

## 1 · El nombre que la ronda 88 dejó, y la línea que lo contradice

`docs/benchmarks/bancos-componibles-v88.md`, línea 124, publica:

| células en el consenso | matemáticas | razonamiento |
| --- | ---: | ---: |
| las 2 mejores | 0,5973 | 0,4867 |
| las 3 mejores | 0,6533 | 0,4431 |
| las 6 | 0,6385 | 0,4327 |

Y ocho líneas después concluye:

> **Ninguna configuración alcanza a la mejor célula.** El cuello no está en cómo se agrega: está en
> que cuatro de las seis células están por debajo de 0,50 en matemáticas.

**La primera frase es correcta. La segunda no se sigue de ella.** Que el pool sea débil explica por
qué votar no ayuda; **no explica por qué votar es peor que no votar**. Eso es un coste propio de la
agregación y tiene una cifra que la ronda 88 no puso al lado del nombre.

## 2 · El coste de agregar, con su cifra

Mejor célula sola: **`llama-3.2-3b` = 0,7446** en matemáticas, **0,5696** en razonamiento
(`examples/eje-versatilidad-v88.json`).

| configuración | nota (mate) | **coste contra la mejor célula** |
| --- | ---: | ---: |
| **mejor célula sola** | **0,7446** | — |
| consenso, las 2 mejores | 0,5973 | **−0,1473** |
| consenso, las 6 | 0,6385 | **−0,1061** |
| consenso, las 3 mejores (el que lee la fórmula) | 0,6533 | **−0,0912** |

En razonamiento: mejor célula **0,5696**, tejido **0,4431**, coste **−0,1265**.

**El coste no desaparece al cambiar el tamaño del grupo.** 0,1473 con 2 células, 0,0912 con 3,
0,1061 con 6. Eso descarta «el grupo era demasiado grande» y «el grupo era demasiado pequeño». Lo
que queda es **el método**.

## 3 · Los candidatos a cuello, con su coste y su decisión

| candidato a cuello | coste medido | puntos disponibles | ¿se ataca? | fase |
| --- | ---: | ---: | --- | --- |
| **la agregación vota en vez de verificar** | **0,1473** de nota media | **+3,89** (compuestas) + **+3,75** (capacidad) | **sí** | 2 |
| el efecto no se reproduce en 2 de 4 bancos | 1 de 4 confirmaciones → ítem × 0,25 | **+3,89** | **sí** | 4 |
| calidad del pool (4 de 6 células < 0,50) | no aislado por sí solo | +1,74 (`calidad_del_banco`) | **sí**, sin comprar hardware | 3 |
| latencia | — | +3,00 | **no**: Δ mínima 30,4 ms (ADR 0097) | — |
| nodos físicos | — | +3,33 | **no**: R41 + R10 | — |
| coherencia | 0,3750 < azar 0,5208 | +3,00 | **no**: congelado por R121 | — |

## 4 · El nombre corregido

| antes (ronda 88) | ahora (ronda 89) |
| --- | --- |
| «el cuello no está en cómo se agrega; está en la calidad del pool» | **«la agregación destruye 0,0912–0,1473 puntos porque vota en vez de verificar»** |

**Los dos hechos son ciertos y son dos cuellos distintos, con costes distintos.** El segundo (la
calidad del pool) no se puede atacar sin modelos nuevos, y comprar hardware está aparcado por
política (R41). El primero **sí**: existe un método que no necesita ni un modelo más.

## 5 · Por qué esto cambia la fase 2 de «imposible» a «19 tickets de trabajo»

| nombre | qué se hace después |
| --- | --- |
| «el cuello es el pool» | no hay nada que hacer salvo comprar modelos → el ticket se cierra `propuesta_con_ADR` y la ronda no avanza |
| **«la agregación cuesta 0,1473 porque vota»** | hay un método que no existe y que no necesita modelos nuevos: **corrección mutua**, que descarta la respuesta que no se sostiene en vez de promediarla |

**Se ataca el primero.** El segundo queda nombrado, con su cifra, y no se toca.

## 6 · Lo que este documento no dice

- **No dice que el efecto sea `artefacto`.** R82: la superioridad es por construcción; lo que se mide
  es cuánto se manifiesta hoy.
- **No dice que la agregación sea inútil.** Dice que **la de esta ronda** —votación— cuesta entre
  0,0912 y 0,1473 puntos. La corrección mutua es otra cosa y se mide en la fase 2.

## Procedencia

| dato | fuente |
| --- | --- |
| nota de la mejor célula y del tejido, por categoría | `examples/eje-versatilidad-v88.json` |
| notas del consenso por tamaño de grupo | `docs/benchmarks/bancos-componibles-v88.md:124` |
| puntos disponibles por ítem | `python scripts/compute-capacity.py --json` |
| Δ mínima detectable de latencia | [ADR 0097](../adr/0097-latency-resolution-ceiling.md) |
