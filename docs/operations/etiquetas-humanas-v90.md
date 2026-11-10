# Las 21 etiquetas humanas: siguen vacías, y se dice (v90 · T66)

> **Artefacto de T66.** R125 es explícita: **la etiqueta humana no la pone el sistema**. Se entrega la
> hoja ciega y el ingestor; la etiqueta la pone una persona **o el hueco sigue**. Esta ronda el hueco
> sigue, y este documento lo publica con su cuenta en vez de con una frase.

## 1 · Qué falta exactamente

| | |
| --- | ---: |
| entradas de la hoja ciega | **21** (3 por cada una de 7 categorías) |
| etiquetas puestas por una persona | **0** |
| campo `quien_etiqueta` | `"<nombre de la persona>"` — sigue siendo el marcador |
| quién puede cerrarlo | una persona, con el ingestor delante |

`examples/juez-hoja-ciega-v88.json` **pasa** su comprobación (R125): 21 respuestas, semilla declarada
y **sin la nota del juez** en ninguna entrada. `examples/juez-etiquetas-v88.json` es la plantilla con
las 21 filas y la columna `etiqueta` **vacía en las 21**.

## 2 · Por qué el sistema no las pone

El sistema **sí** puede puntuar con su juez; lo que no puede es **etiquetar de referencia**. La
diferencia es la que hace inútil la etiqueta del sistema: si el juez pone la nota y el juez pone la
referencia, la comparación mide la coherencia del juez consigo mismo.

Esta ronda tiene una medición que lo cuantifica y que sale del propio trabajo: el A/B de jueces de la
fase 2 dio **κ = 0,0149** (acuerdo 32 de 140, 108 tareas cambian de ganador) y Pearson 0,4887. Dos
jueces del mismo sistema, sobre las mismas respuestas, **no coinciden**. Un sistema así no puede ser su
propia referencia.

## 3 · El coste de que sigan vacías, con su cifra

| ítem afectado | peso | cómo trata el hueco |
| --- | ---: | --- |
| `calibracion` | 0,04 | mide la calibración del juez contra sí misma, sin referencia humana |
| `calidad_del_banco` | 0,04 | promedia la nota del juez, no la corrección real |

Ninguno de los dos se declara falso por esto. Lo que se declara es que **su medida no tiene una
referencia humana**, y eso limita lo que se puede afirmar sobre ellos.

**No se rellena el hueco con un número.** Un `0,5` en las 21 etiquetas daría cifras y no mediría nada;
sería la operación que el §10 del prompt prohíbe.

## 4 · Qué se entrega para que se pueda cerrar

La entrega existe y está descrita: la **hoja ciega** (sin la nota del juez) y el **ingestor**. Cerrarlo
es abrir la hoja, etiquetar 21 tareas y correr el ingestor. No hace falta ni una generación ni una
línea de código nueva.

**Lo único que falta es una persona.** Por eso R125 existe: para que la ronda no pueda declarar
«etiquetas hechas» sin que nadie las haya hecho.

## 5 · Lo que este documento no afirma

- **No afirma** que las 21 etiquetas sean suficientes para calibrar el juez. 21 es la hoja que hay; si
  hicieran falta más, es otra tarea con otra cuenta.
- **No afirma** que el juez esté mal. Afirma que sin referencia humana no se puede saber si está bien,
  y que el A/B entre sus dos versiones da κ = 0,0149, que es acuerdo de azar.
- **No cierra el hueco.** Lo deja declarado con su cuenta, que es lo que R125 permite.

## 6 · Estado declarado

```
hoja_ciega: 21 entradas, semilla declarada, sin nota del juez   -> R125 en verde
etiquetas: 0 de 21
quien_etiqueta: "<nombre de la persona>"  (sin rellenar)
estado: hueco declarado, no rellenado
quien_lo_cierra: una persona
```

Es un estado **legal**: `medido: false` no es un fallo. Repetirlo muchas rondas sin decir por qué sí lo
sería (R124), y por eso el §4 dice exactamente qué falta y cuánto cuesta.
