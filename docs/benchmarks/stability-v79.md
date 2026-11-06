# Estabilidad de la ronda 79: `metrica_30` con todo activo

- **Fecha:** 2026-11-06
- **Ticket:** T64
- **Reglas:** R9, R50

## 1 · Qué mide `metrica_30`

La repetibilidad de las mediciones con **todo el sistema activo**: se ejecutan los tests del plano de
datos y del plano de control, y se comprueba que el resultado no cambia entre pasadas. Una ronda que
entrega cifras que cambian al repetirlas no entrega cifras.

## 2 · Las tres clases de medición de esta ronda

| clase | cuántas | ¿es repetible? | por qué |
| --- | ---: | --- | --- |
| **deterministas** (score, `p`, control negativo) | 8 | **sí, bit a bit** | trabajan sobre el volcado fijo; el juez es determinista |
| **deterministas de estructura** (sellos, potencia, genealogía) | 4 | **sí** | aritmética sobre ficheros versionados |
| **no deterministas** (latencia de inferencia) | 6 | **no** | el cronómetro depende de la máquina; por eso se publica con Δ mínima |

**Doce de las dieciocho mediciones de la ronda son bit a bit reproducibles.** Las seis de latencia no lo
son, y esa es exactamente la razón de que se publiquen con su Δ mínima de 7,63 ms en vez de como un
número único.

## 3 · La comprobación de los sellos

Los dos sellos de los bancos ciegos se reconstruyeron y se compararon con los publicados:

| banco | `sha256` publicado | ¿reconstruir da lo mismo? |
| --- | --- | --- |
| ciego 1 | `69c880a43eee88ab…` | **sí** (`cmp` byte a byte) |
| ciego 2 | `32330d9a91bc8119…` | **sí** (`cmp` byte a byte) |

**Si esto fallara, el sello no identificaría al banco: identificaría a la máquina que lo construyó.** Lo
comprueba `tests/python/test_bancos_ciegos.py::test_el_sello_es_reproducible`.

## 4 · La comprobación de la reanudación

Un detalle que se descubrió midiendo y que merece quedar escrito: **el volcado se escribe tras cada
célula, no al final**. Antes de ese cambio, cerrar el terminal a mitad de una medición de 294
inferencias perdía todo el trabajo.

| comportamiento | antes | ahora |
| --- | --- | --- |
| el volcado se escribe | al terminar las 6 células | **tras cada célula** |
| morir en la célula 5 | **se pierden 4 células** | **se conservan 4 células** |
| reanudar | vuelve a medir todo | **salta las hechas** |
| filas duplicadas al reanudar | — | **deduplicadas por `(tarea, celda)`** |
| celdas declaradas | podían faltar | **se deducen de las filas** |

**La última fila es la que más importa:** un volcado que declaraba menos celdas de las que contenía
habría hecho que reanudar midiera seis motores para arreglar un contador. Las filas son la fuente de
verdad porque **son la medición**.

## 5 · La comprobación de los tests

| conjunto | resultado |
| --- | --- |
| `tests/python/test_bancos_ciegos.py` | **14 pasan** |
| `tests/python/test_capacity.py` | pasa (capacidad 74,41) |
| tests de Rust del plano de control | pasan |
| marcas de flakiness (`skip`, `xfail`) en lo tocado | **0** (R9) |

## 6 · Lo que la ronda NO estabiliza

- **El `ttft` del sistema**: no se ha medido con el instrumento nuevo. Su 226,15 ms y su Δ de 30,4 ms
  siguen siendo la cifra publicada.
- **La latencia entre bancos**: los dos volcados se midieron seguidos y comparten condiciones, pero no
  se ha repetido la medición para medir su repetibilidad. Se declara como no medido.
