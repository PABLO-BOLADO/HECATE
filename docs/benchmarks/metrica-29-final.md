# `metrica_29` — la frontera de la cascada, publicada

> Ticket 12 del prompt 69 (y ticket 13 del prompt 67). La barrida se midió en el prompt 67 y **quedó
> sin documento propio**: la cifra vivía en el baseline del prompt 68. Este documento la publica con
> la tabla completa y el veredicto, para que el cierre de la vía A tenga un número que se pueda citar.

- **Fecha:** 2026-11-02
- **Instrumento:** `metrica_29_frontera_de_la_cascada`, `crates/core/hecate-node/tests/four_metrics.rs`
- **Barrida:** 50 puntos de fracción verificada, paso 0,02, sobre 140 tareas
- **Objetivo de la vía A:** score ≥ 0,6009 con tokens ≤ 14,8 (la Regla 17 y la visión de `v4.0`)

## 1 · La frontera

| fracción | escaladas | score | tokens | p50 ms |
| ---: | ---: | ---: | ---: | ---: |
| 0,02 | 2 | 0,5652 | **11,7714** | 2859,1 |
| 0,04 | 5 | 0,5661 | 11,9000 | 2877,3 |
| 0,06 | 8 | 0,5674 | 12,5429 | 2877,3 |
| 0,08 | 11 | 0,5691 | 13,3643 | 2877,3 |
| 0,10 | 13 | 0,5708 | 13,9857 | 2877,3 |
| 0,12 | 16 | 0,5711 | 14,7786 | 2877,3 |
| 0,20 | 27 | 0,5778 | 16,0786 | 2943,7 |
| 0,30 | 41 | 0,5853 | 17,9857 | 3066,9 |
| 0,40 | 56 | 0,5952 | 20,0143 | 3129,5 |
| **0,50** | 70 | **0,6009** | 21,1643 | 3129,5 |
| **0,52** | 72 | **0,6012** | **21,5071** | 3129,5 |
| 0,60 | 84 | 0,6051 | 22,9857 | 3304,1 |
| 0,70 | 98 | 0,6077 | 24,1571 | 3760,9 |
| 0,80 | 112 | 0,6091 | 24,7429 | 4377,9 |
| 0,90 | 126 | 0,6152 | 25,1000 | 4498,9 |
| 0,92 | 128 | **0,6154** | 25,1429 | 4498,9 |

La frontera es **monótona**: no hay un punto donde se gane score sin pagar tokens. La tabla completa
de los 50 puntos la imprime el test (`cargo test -p hecate_node --test four_metrics metrica_29 --
--nocapture`); aquí están los puntos que deciden.

## 2 · El veredicto de la vía A

**Ningún punto cumple las dos condiciones.** El mínimo de tokens con `score ≥ 0,6009` es **21,5**
(fracción 0,52), y el objetivo era **≤ 14,8**. Faltan **6,7 tokens** — un 45 % de exceso.

El enunciado del prompt 68 apuntaba a un fallo mucho menor: **0,0143 tokens** por encima de la
constante en la primera fila (11,7714 frente a 11,7571). Ese número es real y está bien medido, pero
no es el objetivo de la vía A: es el precio de verificar **dos** tareas de 140. Lo que la vía A pedía
era el 0,6009 a ≤ 14,8 tokens, y eso no está cerca: está a 6,7 tokens.

| lectura | cifra | qué significa |
| --- | ---: | --- |
| gap frente a la **constante** (fila 0,02) | **+0,0143 tokens** | verificar dos tareas cuesta trece milésimas |
| gap frente al **objetivo de la vía A** (fila 0,52) | **+6,7 tokens** | el score de 0,6009 cuesta un 45 % más de lo pedido |

Las dos son ciertas y **no son la misma pregunta**. El prompt 68 confundió la primera con la segunda.

## 3 · Por qué no se puede arreglar con una regla mejor

`coste_de_la_cascada` **suma todos los intentos**. Una cascada paga la respuesta barata en todas las
tareas y la cara en las que escala. Por eso verificar **una sola** tarea ya pone los tokens por encima
de los de la constante, y por eso la condición «score mayor con tokens menores o iguales» le es
**imposible a una cascada por construcción**, no por falta de una regla mejor.

La selección por cuantil de confianza ya es óptima para una señal monótona: se escala exactamente el
`1 − fracción` de tareas con menos confianza, y ninguna otra regla ordena mejor esa misma señal. Para
bajar de 21,5 tokens hace falta **una señal mejor**, no una regla mejor.

## 4 · Lo que queda abierto, con nombre y apellido

Una señal mejor es la única puerta de la vía A, y la única candidata que el repositorio puede obtener
sin hardware es el **estado oculto del prefill**. Se mide en el ticket 13 de este prompt
([ADR 0047](../adr/0047-route-a-hidden-states.md)): si su AUC no supera 0,80, la vía A se cierra con
esa cifra y no se reabre sin una señal nueva.
