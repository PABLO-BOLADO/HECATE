# La perplejidad NCM no sirve como señal de dificultad. La longitud sí.

> **Dos hipótesis del prompt 55 falsadas con medición, y un hallazgo que no estaba en el encargo.**
>
> Medido con `python scripts/measure-ncm-surprise.py`. Datos crudos en `examples/ncm-surprise.json`.
> Banco completo: 140 tareas. Juez replicado en Python y **validado contra la cifra publicada**: la
> constante sale 0,5918 y la confianza 0,767, que coinciden con las de la v3.7.0 (0,5918 y 0,757). Si
> el juez estuviera mal replicado, esos dos números no cuadrarían.

---

## Los números

Todas las señales están orientadas a **«más alto = más probable que la constante falle»**.

| Señal | AUC |
| --- | --- |
| **Perplejidad NCM** | **0,499** |
| Confianza del modelo (invertida) | **0,767** |
| Longitud del enunciado | **0,770** |
| Perplejidad + (1 − confianza) | 0,726 |
| Confianza + longitud | **0,807** |

La constante (`llama-3.2-3b`, media 0,5918) falla en **79 de 140** tareas.

---

## Falsación 1 · Ticket 7: la perplejidad NCM es azar

**Hipótesis:** la perplejidad de la NCM sobre el enunciado predice si la célula va a fallar
(AUC ≥ 0,55).

**Resultado: 0,499.** Es 0,5 con ruido. No hay señal.

Esto no es un fallo menor, es la **refutación de una intuición razonable**: la NCM comprime un 23 %
mejor que bz2 en este dominio (§ `ncm-entropy.md`), así que parecía natural que supiera qué tareas son
difíciles. No lo sabe. Comprimir bien y estimar dificultad son dos habilidades distintas, y este
modelo tiene la primera sin la segunda.

**Por qué es creíble y no un artefacto:**

- Las 140 tareas están todas; no se ha filtrado ninguna.
- La perplejidad se calcula sobre el enunciado, que es lo único disponible en producción.
- El mismo script produce 0,767 con la confianza, señal que **sí** se sabe buena. Un instrumento roto
  no daría un número correcto en la señal de control.

## Falsación 2 · Ticket 23: combinar perplejidad con confianza empeora

**Hipótesis:** `[perplejidad_NCM, confianza]` supera el AUC de la confianza sola (0,767 → ≥ 0,80).

**Resultado: 0,726.** Añadir la perplejidad **baja** el AUC en 4 puntos.

Es la consecuencia aritmética de la falsación anterior: una señal que es azar sólo puede añadir ruido.
Se publica igual porque el ticket pedía el experimento, no el resultado cómodo.

---

## Hallazgo no buscado · La longitud es tan buena señal como la confianza

**La longitud del enunciado da AUC 0,770**, un punto por encima de la confianza. Y combinada con
ella sube a **0,807**.

Esto tiene dos lecturas, y las dos importan:

1. **Buena noticia para el ticket 16** (FLARE, routing por longitud): la hipótesis de que la longitud
   correlaciona con la dificultad **se cumple en este banco**, con 0,770. Es la única pieza de la Fase
   C con evidencia a favor que ha salido de esta sesión.
2. **Mala noticia para la interpretación de la confianza**: si la longitud sola explica casi tanto
   como la confianza, parte de lo que se atribuía a «el modelo sabe cuándo duda» puede ser «los
   enunciados largos son más difíciles». La v3.7.0 ya avisó de que el juez premia la verborrea; esto
   añade que **el enunciado largo también predice el fallo**. Son dos confundidos distintos y
   convergentes.

No se puede separar con este instrumento cuánto de la confianza es señal propia y cuánto es longitud
disfrazada. Se deja escrito como límite, no como conclusión.

---

## Contaminación, medida y acotada

| Cantidad | Valor |
| --- | --- |
| Enunciados que aparecen literalmente en el split `train` | **3 de 140** (`m01`, `c01`, `h01`) |
| Efecto esperado en la cifra | despreciable, y hacia arriba (favorecería a la perplejidad) |

Los enunciados viven en Rust, no en `.md`, así que el corpus de entrenamiento sólo los contiene cuando
un documento los cita. Tres documentos lo hacen. **La perplejidad salió 0,499 aun con esa ventaja**,
lo que refuerza la falsación: ni siquiera con las tres tareas algo memorizadas se acerca al umbral.

---

## La longitud como política: ordena, pero no captura

Tener AUC alto **no** significa capturar margen, y aquí está la prueba con la misma disciplina que la
v3.7.0. Medido con
`cargo test -p hecate_node --test four_metrics metrica_18 -- --nocapture`: 7 folds estratificados,
umbral elegido sólo en entrenamiento, y se aparta a la segunda mejor célula por media global cuando el
enunciado supera el umbral.

| Política | score (validación cruzada) |
| --- | --- |
| Constante | **0,5918** |
| **Longitud (CV)** | **0,5781** |
| Oráculo | 0,7158 |

**`%_margen_capturado = −11,0 %`.** Se apartó en sólo 5 de 140 tareas y **empeoró**.

Es el mismo resultado que dio la confianza en la v3.7.0 (0 % y −6 %). Y eso, con la señal que tiene el
AUC más alto medido hasta hoy (0,770), cierra el diagnóstico con una precisión que antes no se tenía:

> **El cuello de botella no es predecir el fallo. Es saber qué célula acierta.**

Las dos preguntas son distintas y sólo la primera tiene señal:

| Pregunta | Señal medida |
| --- | --- |
| «¿Va a fallar la constante?» | **AUC 0,770** con la longitud, 0,767 con la confianza |
| «¿Qué célula lo hará mejor?» | deltas por dimensión de +0,02 a +0,04, IC cruza cero (v3.7.0) |

Se puede saber que una tarea va a fallar y no saber a quién dársela. Eso es exactamente lo que pasa
aquí, y ninguna señal de entrada lo arregla: hace falta información sobre el **desempeño de cada
célula en esa tarea**, que es lo que el juez de contención de palabras clave no puede dar.

## Qué queda para el router

| Señal | AUC | Estado |
| --- | --- | --- |
| Perplejidad NCM | 0,499 | **descartada**, es azar |
| Confianza | 0,767 | buena señal, **no captura** (−6 % en v3.7.0) |
| Longitud | **0,770** | mejor AUC medido, **no captura** (−11 %) |
| Confianza + longitud | 0,807 | mejor combinación para predecir fallo, sin probar como política |

**Ninguna señal de entrada ha capturado margen.** Tres medidas independientes (confianza, perplejidad,
longitud) y tres fracasos. La conclusión no es «buscar otra señal de entrada», es que **el problema
está en la alternativa, no en el disparador**, y eso apunta otra vez al juez.

## Reproducir

```bash
python scripts/measure-ncm-surprise.py
```
