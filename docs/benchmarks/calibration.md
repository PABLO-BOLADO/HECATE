# Calibración: por qué la confianza no era una probabilidad, y qué se puede hacer

> Medido el 31 de octubre de 2026 sobre `examples/emergence-raw-v2.json` (140 tareas × 5 células =
> 700 respuestas reales de `llama-server`). Sonda: `scripts/probe-calibration.py`.
> Implementación: `python/hecate/runtime/isotonic_calibrator.py` y
> `crates/core/mesh-router/src/isotonic.rs`.

## El hallazgo que explica el fracaso del prompt 48

La cascada conformal del prompt 47 escalaba en 11 de 70 tareas y **empeoraba en 5 de ellas**. La
conclusión de entonces fue «la confianza no separa acertar de fallar». Era una hipótesis razonable y
resultó ser **falsa a medias**:

```text
confianza media : 0,6851
aciertos reales : 37,7 %
ECE             : 0,3080      <- Error de Calibración Esperado
AUC             : 0,7329      <- capacidad de separar acertar de fallar
```

El AUC de 0,73 dice que **la confianza sí separa**: ordena bien las respuestas. El ECE de 0,31 dice que
**el valor está mal**: un 0,69 de confianza corresponde a un 37,7 % de aciertos. Son dos defectos
distintos y sólo uno era el que se había supuesto.

La cascada comparaba `confianza >= umbral`. Con la confianza sobreconfiada en más de treinta puntos,
cualquier umbral calibrado con cuantiles quedaba en el sitio equivocado: aceptaba respuestas cuya
probabilidad real de error era del 60 % y difería respuestas que ya eran correctas.

## Por qué se midió antes de implementar

La regla del proyecto es demostrar la premisa antes de gastar el esfuerzo. Aquí había una razón
matemática concreta para hacerlo:

> **El AUC es invariante a cualquier transformación monótona.**

La regresión isotónica es monótona. Por tanto, si el AUC hubiera sido 0,5, **ninguna** calibración
isotónica podría haber mejorado nada: sólo habría reetiquetado las probabilidades sin reordenar las
respuestas. Medir el AUC primero es lo que separa «esto puede funcionar» de «esto va a producir números
bonitos y ninguna mejora».

Salió 0,73. Había señal; el problema era de escala.

## Un error en la propia sonda, y cómo se detectó

La primera versión del PAVA ajustaba **el error** directamente. PAVA produce por definición una función
**no decreciente**, y `P(error | confianza)` es **decreciente**. El algoritmo fusionó todos los bloques
en uno y publicó una curva de dos tramos **invertida**:

```text
P(error) de 0,5000 a 0,6232    <- más confianza, MÁS error
```

Eso habría sido catastrófico y era un artefacto del ajuste. Se detectó porque no cuadraba con el AUC:

| decil | confianza media | tasa de acierto | P(error) |
| --- | --- | --- | --- |
| 0 | 0,3631 | 0,0857 | 0,9143 |
| 1 | 0,4801 | 0,1571 | 0,8429 |
| 2 | 0,5458 | 0,2714 | 0,7286 |
| 3 | 0,6045 | 0,2714 | 0,7286 |
| 4 | 0,6632 | 0,3143 | 0,6857 |
| 5 | 0,7193 | 0,3571 | 0,6429 |
| 6 | 0,7730 | 0,4143 | 0,5857 |
| 7 | 0,8337 | 0,5714 | 0,4286 |
| 8 | 0,8991 | 0,5571 | 0,4429 |
| 9 | 0,9694 | 0,7714 | 0,2286 |

La relación empírica cae de 0,91 a 0,23 de forma monótona. **Los datos estaban bien y el ajuste estaba
mal.** La corrección es ajustar la **precisión** (que sí crece con la confianza) y devolver su
complemento.

Vale la pena dejar esto escrito: la sonda se escribió para decidir si merecía la pena implementar el
calibrador, y el primer resultado que dio era una curva invertida que habría justificado no
implementarlo. **Un instrumento roto también puede decir «no».**

## El resultado, fuera de muestra

Ajuste en las tareas de índice par, medida en las impares:

| | ECE |
| --- | --- |
| confianza cruda | 0,2859 |
| confianza calibrada | **0,0598** |

Una mejora de **4,8×**.

Publicar el ECE de la curva medida sobre sí misma habría dado un número cercano a cero **por
construcción** —la isotonía se ajusta exactamente a los datos que luego se miden—, y sería el error
metodológico más fácil de cometer aquí. Por eso la sonda emite **dos** artefactos:

| fichero | ajustado con | para qué |
| --- | --- | --- |
| `examples/calibration-isotonic.json` | 700 muestras | lo que se desplegaría en producción |
| `examples/calibration-isotonic-holdout.json` | 350 muestras (tareas pares) | lo que usa el análisis de emergencia |

El análisis de Rust carga el **segundo**, porque evalúa sólo las tareas impares y con el primero
habría fuga: la mitad de la evaluación estaría dentro del ajuste.

## El `alpha` alcanzable, que es una mala noticia

Con `alpha = 0,10` —el valor que usaba el prompt 47— la curva desplegada **sólo acepta confianzas por
encima de 0,9901**. Por debajo de ahí la probabilidad de error medida sigue siendo 0,2222:

```text
confianza 0,50 -> P(error) 0,7667
confianza 0,95 -> P(error) 0,3103
confianza 0,99 -> P(error) 0,3103   (el tramo siguiente empieza en 0,9901)
confianza 1,00 -> P(error) 0,0000
```

Es decir: **un 10 % de error no es alcanzable por estas células en este banco**. Una cascada que lo
exigiera escalaría en todas las tareas, que es exactamente lo que se mide (`B + cascada calibrada`
escala 70 de 70). De ahí que el análisis use `alpha = 0,25`, el primer umbral que la curva puede
sostener.

Que a 0,95 y a 0,99 dé lo mismo tampoco es un error de implementación: la isotonía devuelve funciones
**constantes a trozos**, y entre 0,95 y 0,99 no hay ningún tramo nuevo.

## Por qué PAVA propia y no `sklearn`

`sklearn` no está instalado en este entorno. Añadir una dependencia de decenas de megas para veinte
líneas de algoritmo habría sido desproporcionado; y sobre todo, escribir el PAVA deja la garantía a la
vista: el resultado es monótono **por construcción del algoritmo**, no por confianza en una librería.

El precio es el que se pagó: hubo que depurar la dirección del ajuste. Está documentado arriba y en
los dos módulos.

## Qué NO arregla la calibración

La calibración corrige la **escala**, no la **información**. Si dos células distintas producen la misma
confianza para una tarea, calibrar no las distingue. La cascada sigue teniendo que elegir a quién
preguntar primero, y eso lo decide la política de reparto, no el calibrador.

Tampoco arregla que la confianza se mida con `exp(media logprob)`, que es una cantidad con supuestos
propios sobre la tokenización y la longitud de la respuesta. El calibrador absorbe el sesgo medio de
esa cantidad en esta población; no garantiza que el sesgo sea el mismo en otra.

## Reproducir

```bash
python scripts/probe-calibration.py
```

Escribe las dos curvas y `examples/calibration-probe.json` con el AUC, el ECE crudo, el ECE fuera de
muestra y la partición. Si alguien cambia los datos y el AUC baja de 0,55, el veredicto impreso cambia
a «no hay señal» y el módulo deja de tener justificación: la sonda lo dice, que es para lo que está.
