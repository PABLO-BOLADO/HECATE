# Ataque a las hipótesis: H1 y H2 confirmadas, H3 con evidencia a favor, y el instrumento bajo sospecha

- **Fecha:** 2026-11-06
- **Ticket:** T15 · Fase 1
- **Reglas:** R12, R14 · [ADR 0103](../adr/0103-statistical-power.md)
- **Reproducir:** `python scripts/analyze-bank-genealogy.py` · `python scripts/statistical-power.py` ·
  `python scripts/analyze-threshold-sensitivity.py`

## 1 · H1 — Sesgo de construcción: **confirmada**

| relación | pares compartidos | conclusión |
| --- | ---: | --- |
| 40 ⊆ 61 | **40 de 40** (100 %) | el banco de 61 contiene al de 40 entero |
| 61 ⊆ 76 | **61 de 61** (100 %) | el banco de 76 contiene al de 61 entero |
| 49 ⊆ 68 | **48 de 49** (98 %) | el banco de 68 contiene al de 49 salvo un par |

Umbral de falsación: contención ≥ 90 %. **Resultado: 100 %.** H1 se confirma: los bancos no son
independientes, son superconjuntos de la misma fuente.

## 2 · H2 — Baja potencia: **parcialmente confirmada, y no es la causa**

Potencia de la prueba de signos, `P(X ≥ 5)` con `X ~ Binom(N, r)`, que es el criterio real
(`2⁻⁵ = 0,031 < 0,05`):

| banco | N | potencia con `r = 0,08` | potencia con `r = 0,1148` |
| --- | ---: | ---: | ---: |
| 40 | 40 | 0,213 | 0,492 |
| 49 (validación) | 49 | 0,312 | 0,630 |
| 61 (ampliado) | 61 | 0,545 | **0,844** |
| 76 | 76 | 0,730 | 0,951 |

**El banco de 61 sí tenía potencia para ver el efecto que reporta (0,844).** Así que la falta de
potencia **no** explica el fallo de validación: con la tasa del ampliado (`0,1148`), la probabilidad
de observar `≤ 1` acierto en 49 tareas es **`p = 0,0187`**, por debajo de 0,05.

**Conclusión:** los dos bancos tienen tasas estadísticamente incompatibles. La diferencia no es
tamaño muestral; es que **miden cosas distintas**.

H2 se confirma para el banco de 40 (potencia 0,213: no podía distinguir efecto de ruido) y se
**falsaría** como explicación del fallo de validación, porque ahí sobraba potencia.

## 3 · H5 — El juez: **el instrumento está bajo sospecha**, con una cifra nueva

La sensibilidad al umbral del juez, en el banco ampliado (P1, N=61):

| umbral | tejido | célula | `p` |
| ---: | ---: | ---: | ---: |
| 0,450 | 34 | 43 | 0,996 |
| 0,500 | 23 | 27 | 0,927 |
| 0,550 | 12 | 11 | 0,500 |
| 0,575 | 9 | 7 | 0,363 |
| **0,600** | **7** | **0** | **0,0078** |
| 0,625 | 6 | 0 | 0,0156 |
| 0,650 | 3 | 0 | 0,125 |
| 0,700 | 1 | 0 | 0,500 |

**El efecto existe en una ventana de dos décimas: de 0,600 a 0,625.** Por debajo de 0,60 la célula
sola empata o gana (`23` contra `27` en 0,500; `34` contra `43` en 0,450). Por encima de 0,625 el
tejido se queda sin tareas y el test pierde potencia.

Y en validación, **no hay ninguna ventana**:

| umbral | tejido | célula | `p` |
| ---: | ---: | ---: | ---: |
| 0,450 | 15 | **32** | 1,000 |
| 0,500 | 9 | **22** | 1,000 |
| 0,550 | 3 | **11** | 0,997 |
| 0,575 | 1 | **5** | 0,984 |
| 0,600 | 1 | 0 | 0,500 |
| 0,625 | 0 | 0 | 1,000 |

**En validación, a todo umbral por debajo de 0,60, la célula sola gana por goleada.** El tejido no
está «casi» ganando: está perdiendo.

Esto no confirma H5 (no prueba que el juez mida paráfrasis), pero **la hace más probable que
cualquier otra**: un efecto que solo existe en una ventana de 0,05 de un juez de embeddings, y que
desaparece al cambiar de banco, se parece más a un artefacto del juez que a una propiedad del
organismo.

## 4 · H3 — El pool: **evidencia a favor, sin medición nueva**

Sobre las **mismas 61 tareas**, P2 da `0,4061` y P1 da `0,4590`. P2 es **peor por 0,0529**, muy por
encima del umbral `+0,03` que pedía H4. Componer por paso no mejora concatenar: la reemplaza por otra
resta. Eso es lo que predice H3 —sin material compositivo en el pool, ninguna formulación compone— y
en contra de H4.

| formulación | tareas | score | veredicto |
| --- | ---: | ---: | --- |
| P1 (concatenar) | 61 | **0,4590** | referencia |
| P2 (por paso) | 61 | **0,4061** | peor por 0,0529 |

## 5 · H4 — Queda pendiente, y es la Fase 2

H4 exige `p < 0,05` **en los dos bancos ciegos**. No se puede contestar con lo que hay: los bancos
existentes son superconjuntos (H1) y comparten fuente. Se contesta en la Fase 2, con
`examples/banco-ciego-1-v79.json` y `examples/banco-ciego-2-v79.json`.

## 6 · El estado del diagnóstico al cerrar la Fase 1

| hipótesis | estado | cifra |
| --- | --- | --- |
| H1 sesgo de construcción | **confirmada** | contención 100 % (40⊆61) y 98 % (49⊆68) |
| H2 baja potencia | confirmada solo en el banco de 40 | potencia 0,213 a `r=0,08`; 0,844 en el de 61 |
| H3 pool sin material | **evidencia a favor** | P2 −0,0529 contra P1 en las mismas 61 tareas |
| H4 composición real | **pendiente** | exige bancos ciegos |
| H5 juez mide paráfrasis | **bajo sospecha** | efecto en ventana de 0,05; en validación la célula gana a todo umbral < 0,60 |

**Lo que el diagnóstico dice en una frase:** el efecto vive en una ventana de 0,05 de umbral, en un
banco que contiene al anterior, y desaparece cuando cambia el banco. **Eso es la firma de un
artefacto de construcción, no de un descubrimiento.** La Fase 2 lo confirma o lo desmiente con
bancos ciegos, que es lo único que puede hacerlo.
