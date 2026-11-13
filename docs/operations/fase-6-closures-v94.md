# Cierre de la fase 6 · ronda 94 · la categoría que falta

- **Ronda:** 94 · **Fase:** 6 · **Tickets:** T47–T54
- **Presupuesto:** **0 generaciones**. La fase **no genera**: puntúa lo que la fase 4 ya midió.
- **Reglas:** R11, R14, R73, R75, R121, R124, R125, R138 · **ADR:** ninguno nuevo (la palanca va como
  `propuesta_con_ADR`)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T47** | cerrado | [cobertura-v94.json](../../examples/cobertura-v94.json) | falta `creatividad`: **0 de 20**, nota **0,2190** |
| **T48** | cerrado | [cobertura-v94.json](../../examples/cobertura-v94.json) | el contrato de la ronda 92 **no** cambió el acierto: **0 de 20 antes y después** |
| **T49** | cerrado | [cobertura-v94.json](../../examples/cobertura-v94.json) | tres respuestas una por una, con su desglose |
| **T50** | cerrado | [cobertura-v94.json](../../examples/cobertura-v94.json) | veredicto medido: **el enunciado** |
| **T51** | **falsado** | [cobertura-v94.json](../../examples/cobertura-v94.json) | **no es el juez**: con la misma referencia, `matematicas` acierta 20 de 20 |
| **T52** | **falsado** | [cobertura-v94.json](../../examples/cobertura-v94.json) | la categoría **no es legible**: techo **0,6000** < umbral **0,70** |
| **T53** | cerrado | [cobertura-v94.json](../../examples/cobertura-v94.json) | publicado: la cobertura **no sube**, y se dice por qué |
| **T54** | cerrado | [real-progress.md](real-progress.md) | el ítem se queda en **0,8571** y su margen **no se cobra** |

## 2 · El control que decide la fase: **ni la referencia acierta**

Si se responde **la referencia literal** —la respuesta «perfecta» por definición— la nota de
`creatividad` es **0,6000 en las 20 tareas**. El umbral de correcta es **0,70**.

| categoría | techo (respondiendo la referencia) | ¿correcta? |
| --- | ---: | --- |
| `matematicas` | **0,7500** | **20 de 20** |
| `razonamiento` | **0,7500** | 10 de 20 |
| `codigo` | **0,8333** | 3 de 20 |
| `conocimiento` | **0,7500** | 5 de 20 |
| **`creatividad`** | **0,6000** | **0 de 20** |

**Ninguna respuesta, ni la propia referencia, puede ser correcta en `creatividad`.** No es que el
modelo lo haga mal: es que **el instrumento no puede decir que lo haga bien**. Una categoría cuyo
techo queda por debajo del umbral no está difícil, está **ilegible**.

Comando: `.venv/Scripts/python.exe scripts/analiza-creatividad-v94.py`.

## 3 · Tres respuestas, una por una (T49)

| tarea | enunciado | respuesta del modelo | referencia | nota |
| --- | --- | --- | --- | ---: |
| `x01` | «Escribe un poema de dos lineas sobre el mar» | *«El mar es el ojo del mundo…»* (4 líneas) | `ola que rompe en la arena blanca` | **0,3214** |
| `x02` | «Inventa un nombre para un gato negro» | **«Kitty Noir»** | `noche` | **0,1000** |
| `x03` | «Escribe una frase de una sola linea sobre el invierno» | *«El invierno es una época de frío y nieve.»* | `frio que cala los huesos` | **0,2000** |

**`«Kitty Noir»` es un nombre perfectamente válido para un gato negro** y saca **0,1000**, porque la
corrección va por solapamiento léxico contra la palabra `noche` y no comparte ni una letra. En `x01`
el modelo además incumple el formato —se le piden dos líneas y escribe cuatro—, pero eso no es lo que
la hunde: aun cumpliéndolo no habría rozado `ola`.

## 4 · ¿Cambió el contrato de la ronda 92 la categoría? No (T48)

| medición | n | nota | acierto | tokens |
| --- | ---: | ---: | ---: | ---: |
| contrato v93 (`sin_instruccion`) | 20 | **0,3739** | **0,0000** | 512 |
| contrato v94 (`con_instruccion`) | 20 | **0,2190** | **0,0000** | 15 |

**El acierto era 0 de 20 ANTES del contrato y sigue siendo 0 de 20 después.** La instrucción no
rompió `creatividad`: **la encontró rota**. Lo que movió fue la **nota**, 0,3739 → 0,2190, y cayó
porque acorta la respuesta de **512 a 15 tokens** — y con menos texto hay menos solapamiento con una
referencia que ya no se alcanzaba. El techo del v93 también estaba por debajo del umbral (**0,583**).

## 5 · El veredicto: **el enunciado** (T50, T51 y T52)

| hipótesis | ¿es la causa? | la medición que lo dice |
| --- | --- | --- |
| **el modelo** | **no** | produce lo que se le pide; `«Kitty Noir»` es válido y no comparte vocabulario con `noche` |
| **el juez** | **no** | con la misma referencia, `matematicas` da **0,750** y **20 de 20**; los pesos no son el cuello |
| **el enunciado** | **sí** | techo **0,6000** < umbral **0,70**: **0 de 20** por construcción |

**No se toca el juez (R138).** Subir el peso de `razonamiento` o bajar el umbral haría que
`creatividad` pasara el corte **sin medir nada**: sería cambiar la regla de medida para cobrar el
ítem, que es exactamente lo que R14 prohíbe y lo que la ronda 87 costó 1,55 puntos aprender.

**T51 se cierra falsado** («si es el juez, escribir el test y no tocarlo»): no es el juez.
**T52 se cierra falsado** («comprobar que la categoría es legible»): **no es legible**.

## 6 · La palanca para la ronda 95, y por qué no se cobra aquí

La referencia de una tarea creativa **no es una respuesta graduable**: es **una** muestra. Y la
etiqueta de si un poema sobre el mar es bueno **no la puede poner el sistema**. Lo dice una regla que
ya existe:

> **R125 · La etiqueta humana no la pone el sistema.** Se entrega la hoja ciega y el ingestor; la
> etiqueta la pone una persona o el hueco sigue.

| campo | valor |
| --- | --- |
| **qué** | hoja ciega de etiquetado humano para las 20 tareas de `creatividad`, con su ingestor |
| **regla** | **R125** |
| **estado** | `propuesta_con_ADR` |
| **comando literal** | `.venv/Scripts/python.exe scripts/emite-hoja-ciega-v95.py --categoria creatividad` |
| **por qué no se cobra hoy** | entregar la hoja y esperar **no sube una cifra**; rellenar el hueco con un número es lo que R124 prohíbe |

**Y el hueco se queda, publicado, con nombre y cifra.** No se rellena (R11, §10).

## 7 · La cifra: esta fase mueve **0,00** y se dice

| qué | antes | después | Δ |
| --- | ---: | ---: | ---: |
| `cobertura_de_categorias` | 0,8571 | **0,8571** | **0,0000** |
| su margen (peso 0,02) | 0,2858 | **0,2858** | **0,0000** |
| **capacidad** | 68,61 | **68,61** | **0,0000** |

**La predicción de la ronda decía que cubrir `creatividad` valía +0,286 puntos.** No se cobran:
no porque la palanca sea mala, sino porque **la palanca no existe todavía** — hace falta una persona
delante de una hoja ciega. Un margen que no se puede cobrar **no es progreso**, y publicarlo como si
lo fuera sería el mismo error que la ronda 87 encontró en tres controles a la vez.

## 8 · La puerta

| cifra | valor |
| --- | ---: |
| pasos | **140** |
| reglas en verde | **111** |

## 9 · El comando

```bash
.venv/Scripts/python.exe scripts/analiza-creatividad-v94.py
.venv/Scripts/python.exe scripts/compute-capacity.py --json
python scripts/check-fase.py 6
```
