# Ganancia por categoría · R115

> La ganancia de la síntesis se publica de dos formas: **total** y **por categoría ganada**. Una
> síntesis que gana 6 tareas en total pero pierde 6 en otras categorías no es una ganancia: es un
> intercambio. Artefacto: `examples/fragmentos-v86.json`.

## Las dos cifras

| métrica | valor |
| --- | ---: |
| ganancia **total** (`síntesis` − `ablación`, todas las categorías) | **+5** (63 vs 58) |
| ganancia **por categoría ganada** (suma de los Δ positivos) | **+5** |
| categorías con Δ > 0 | **2** |
| categorías con Δ ≥ +6 | **0** |

## Por categoría

| categoría | n | ablación | síntesis | Δ | nivel |
| --- | ---: | ---: | ---: | ---: | --- |
| `depuracion` | 20 | 5 | 8 | **+3** | ganada |
| `codigo` | 20 | 12 | 14 | **+2** | ganada |
| `matematicas` | 20 | 19 | 19 | 0 | empata |
| `razonamiento` | 20 | 8 | 8 | 0 | empata |
| `uso_herramientas` | 20 | 9 | 9 | 0 | empata |
| `conocimiento` | 20 | 4 | 4 | 0 | empata |
| `creatividad` | 20 | 1 | 1 | 0 | empata |

## La lectura honesta

**La ganancia total y la ganancia por categoría coinciden**, y eso es una buena señal: no hay
categorías donde la síntesis pierda en neto mientras otras la rescatan. Las cinco categorías que
empatan lo hacen porque **el enrutado las delega en `seleccion`** (`TIPOS_INDIVISIBLES`), así que dan
exactamente lo mismo por construcción, no por casualidad.

## El criterio de R115 **no** se cumple

R115 pedía **≥+6 en al menos 3 categorías**. Se mide:

| criterio | exigido | medido | ¿cumple? |
| --- | ---: | ---: | --- |
| categorías con ganancia positiva | ≥3 | **2** | **no** |
| ganancia por categoría ≥ +6 | ≥+6 en 3 | máximo **+3** | **no** |
| ganancia total | >0 | **+5** | sí |

**No se mueve el umbral para que pase.** La cifra publicada es 2 categorías con +3 y +2. El criterio
queda pendiente y su condición de cierre es la de ADR 0139: bancos cuyas referencias declaren los
pasos intermedios, que es lo único que puede abrir las otras cinco categorías.

## Por qué el criterio, escrito así, era el correcto

Si se publicara sólo la ganancia total, `+5` sugeriría un progreso uniforme. La tabla muestra que el
progreso está **en dos categorías y en ninguna más**, y que las otras cinco dan cero por delegación
explícita. Esa es la información que un lector necesita para saber dónde está el cuello.
