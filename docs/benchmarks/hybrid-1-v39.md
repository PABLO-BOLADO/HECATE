# Híbrido 1 · el coste entra en la ordenación — **FALSADO**

> Ticket 6 del prompt 66. Piezas del repositorio: `mu` y `sigma` de cada célula (las de `ODAR`) más
> los tokens medios por célula, que ya se medían y **no entraban en ninguna decisión**. Pieza del
> paper: **RouterBench** `2403.12031`.
>
> Código: `crates/core/mesh-router/src/hybrid_policy.rs::elegir_con_coste` (8 tests).
> Medición: `crates/core/hecate-node/tests/four_metrics.rs::metrica_28_hibridos`.

## 1 · La hipótesis, escrita antes de medir

`ODAR` ordena por `mu − λσ`. Esa cifra **no depende de la tarea**, así que elige la misma célula
siempre — 0 desvíos en 140 tareas, medido en `metrica_27_tesis`.

Pero la tesis pide tres cosas, y `ODAR` optimiza una:

```text
score > constante   ·   tokens <= constante   ·   p50 <= constante
```

**Hipótesis:** si dos células son **estadísticamente indistinguibles** en calidad, elegir la más
barata no cuesta score y satisface gratis la segunda condición. La banda de indistinguibilidad es
`λ · σ` de la mejor, la misma vara que `ODAR` usa para penalizar la duda.

**Mecanismo, no corazonada:** el coste no entra en la ordenación porque nunca se le dio una entrada.
Dársela no puede empeorar el score más allá de lo que la propia incertidumbre permite, y puede
mejorar el coste sin límite inferior.

**Umbral de éxito:** que la célula elegida sea distinta de la constante y tenga menos tokens con un
score que no baje más de `σ`.

**Umbral de falsación:** que la banda contenga una sola célula (no hay empate que deshacer) **o** que
la mejor calidad y el menor coste sean la misma célula (no hay compensación que explotar).

## 2 · La tabla por célula

| célula | μ | σ | tokens | μ − 1σ |
| --- | ---: | ---: | ---: | ---: |
| `qwen2.5-3b` | **0,5645** | 0,2510 | **11,8** | **0,3136** |
| `llama-3.2-3b` | 0,4578 | 0,1628 | 24,1 | 0,2950 |
| `qwen2.5-coder-0.5b` | 0,4109 | 0,1575 | 18,2 | 0,2534 |
| `qwen2.5-0.5b` | 0,4015 | 0,1513 | 19,0 | 0,2502 |
| `smollm2-360m` | 0,3748 | 0,1432 | 21,7 | 0,2316 |
| `smollm2-135m` | 0,2860 | 0,1439 | 43,2 | 0,1421 |

## 3 · El veredicto, y por qué es más fuerte de lo que esperaba

```
células dentro de la banda de indistinguibilidad: 5 de 6
FALSADO, y por un motivo más fuerte: hay banda (5 células), pero la mejor calidad Y el menor
coste son la misma célula.
```

La hipótesis preveía dos formas de falsarse. Se falsó por la segunda, que es la buena:

- **No es** que falte banda. La banda contiene **5 de las 6 células**: `σ` es grande (0,25 para la
  mejor) porque la puntuación varía mucho entre tareas, así que casi todo cabe dentro.
- **Es** que dentro de esa banda, `qwen2.5-3b` tiene **a la vez el mejor μ y el menor número de
  tokens** (11,8 frente a 24,1 de la segunda).

**No existe compensación entre calidad y coste en este tejido.** No hay nada que reordenar porque no
hay dilema: la célula que mejor puntúa es también la que menos gasta. Cualquier política que respete
las tres condiciones de la tesis está obligada a elegirla, y ya la elige.

## 4 · Lo que esto dice del tejido, que es más importante que del híbrido

Es el tercer resultado consecutivo que apunta al mismo sitio. `qwen2.5-3b`:

| propiedad | valor | posición |
| --- | ---: | --- |
| media de calidad | 0,5645 | **1.ª de 6** |
| tokens por respuesta | 11,8 | **1.ª de 6** (la más barata) |
| tareas ganadas como oráculo | 66 de 140 | **1.ª de 6** |

Una célula domina en las tres dimensiones a la vez. Con un tejido así, **la constante no es una
decisión conservadora: es la decisión óptima**, y el margen de +0,0509 del oráculo existe sólo porque
en 74 tareas concretas otra célula acierta más — sin que ninguna señal previa lo anuncie.

Eso es una propiedad del **banco de células**, no de la política. El ADR 0042 ya lo dejó escrito como
condición de reapertura: mientras exista una célula dominante, ningún router tiene margen.

## 5 · Lo que este híbrido NO falsa

- **No falsa que el coste deba entrar en la ordenación.** Falsa que **en este tejido** haya algo que
  ordenar. Con un banco donde la mejor no fuera también la más barata, el mecanismo sigue en pie y el
  código está probado para ese caso (test `si_la_diferencia_es_real_gana_la_mejor`).
- **No dice que RouterBench esté equivocado.** Dice que su advertencia —normalizar el presupuesto
  cambia el ranking de routers— aquí no se puede ni comprobar, porque no hay dos ejes que normalizar.
- **No se activa en `ingress`.** Se declara: el código es una función pura, exportada y probada,
  pero no se conecta al camino porque en este tejido devuelve siempre la constante y conectarla no
  cambiaría una sola respuesta. Añadir una rama que nunca se toma sería el verde vacío que la regla 1
  prohíbe.

## Reproducir

```bash
CARGO_TARGET_DIR=… cargo test -p hecate_node --test four_metrics metrica_28_hibridos -- --nocapture
CARGO_TARGET_DIR=… cargo test -p mesh_router --lib hybrid_policy
```
