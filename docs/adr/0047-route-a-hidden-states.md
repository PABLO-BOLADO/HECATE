# ADR 0047 — Vía A: la señal oculta tiene AUC 0,757 y no llega al umbral

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.1` → `v4.0.0`
- **Cierra**: `P68-25` (la señal oculta del prefill) y con ella la última puerta de la vía A
- **Instrumento**: [`scripts/measure-hidden-signal.py`](../../scripts/measure-hidden-signal.py)
- **Registro**: [`examples/hidden-signal.json`](../../examples/hidden-signal.json)

## Contexto

La vía A quedó cerrada por una frontera monótona
([`metrica-29-final.md`](../benchmarks/metrica-29-final.md)): la cascada no se abarata bajando la
fracción verificada, y el mínimo de tokens con `score ≥ 0,6009` es 21,5 frente a un objetivo de 14,8.
La conclusión de ese documento es explícita:

> para bajar de 21,5 hace falta una señal **mejor**, no una regla mejor

La única señal que este repositorio puede obtener sin hardware es el **estado oculto del prefill**: la
representación interna del modelo pequeño después de leer el enunciado, antes de generar. La
perplejidad de la NCM ya se midió como señal y dio **AUC 0,4991** (azar), pero eso mide una
transformación de los bytes del texto, no lo que el modelo entiende.

## La medición

| paso | valor |
| --- | --- |
| tareas | 140 |
| respuesta de la célula constante | `qwen2.5-3b` (la que elige `ODAR` en las 140) |
| nota | `coseno(respuesta, referencia)` con `all-MiniLM-L6-v2` |
| «falla» | nota < 0,7 |
| fallos | **101 de 140** (72,1 %) |
| característica | último estado oculto de `Qwen2.5-0.5B`, último token, capa final (**896** dim) |
| clasificador | regresión logística con estandarización **dentro** del pliegue |
| validación | 5 pliegues estratificados, semilla 2026 |

| medida | AUC |
| --- | ---: |
| **estado oculto, media de pliegues** | **0,7572** ± 0,0974 |
| **estado oculto, agrupado fuera de pliegue** | **0,7563**, IC95 **[0,6605, 0,8449]** |
| control · longitud del enunciado | 0,6351 |
| control · etiquetas permutadas | **0,4813** |

Los pliegues, uno a uno: `0,748 · 0,731 · 0,694 · 0,944 · 0,669`.

### Lo que la cifra dice, y lo que no

- **Hay señal.** 0,7563 está muy por encima del azar (0,5) y del control permutado (0,4813), y por
  encima de la señal de longitud (0,6351) y de la perplejidad de la NCM (0,4991). El modelo pequeño
  **ya sabe algo** del enunciado antes de generar.
- **No llega al umbral.** La hipótesis pedía AUC > 0,80 con el intervalo entero por encima. El
  intervalo es [0,6605, 0,8449]: cruza 0,80. Con 140 tareas, este experimento **no puede distinguir
  0,757 de 0,80**, y por eso no autoriza a activar la señal ni a declararla inútil.
- **No se prueba nada más.** No se probaron capas intermedias, ni *mean pooling*, ni cabezas de
  atención. Se declara: probar variantes hasta que una pase de 0,80 no es validar, es elegir el
  resultado. Si algún día se prueban, se publican **todas**, con corrección por comparaciones múltiples.

## Decisión

**La señal oculta no se activa.** No entra como característica de la cascada, ni de `ODAR`, ni de
ninguna política de reparto. El estado de la vía A no cambia: sigue cerrada, ahora con dos mediciones
en vez de una.

**Y no se cierra la puerta del todo**, que sería lo cómodo: lo que se cierra es *esta* señal a *este*
tamaño. La diferencia importa porque la condición de reapertura es distinta.

## Condición de reapertura

La vía A se reabre si aparece **una** de estas dos cosas:

1. una señal previa a la respuesta con **AUC > 0,80 y el IC95 entero por encima de 0,80** sobre este
   mismo banco de 140 tareas;
2. un banco de tareas mayor (≥ 500) que permita decidir entre 0,757 y 0,80 con un intervalo que no
   cruce el umbral, aunque la media no cambie.

Nótese que (2) no promete que la señal sirva: promete **saberlo**. Es la diferencia entre no medir y
medir mal.

## Consecuencias

- **Lo que se gana**: la última puerta de la vía A tiene una cifra y un instrumento reproducible en el
  repositorio, no una frase sobre lo que «podría» hacerse.
- **Lo que se pierde**: la esperanza de que la cascada se abaratase con una señal gratis. Se pierde con
  número, que es como se pierden las esperanzas en este proyecto.
- **Lo que queda**: `metrica_29` sigue siendo la última palabra de la vía A, y la Regla 28 permite
  publicar el estado del proyecto sin que dependa de que este experimento salga bien.
