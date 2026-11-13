# El contrato v94 sobre las 140 tareas canónicas · ronda 94

> **Ronda 94** · **140 generaciones nuevas** (T25) + **el brazo de contraste reutilizado con
> verificación** (T29) · contrato `8e8674e0…`, **idéntico** al de la ronda 93 · modelo
> `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf`, **declarado** (el v93 no lo declaraba).

## 1 · El resultado, y es una falsación

| brazo | n | nota | acierto | tokens | p50 | truncado | comparable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **`con_instruccion`** (el producto) | **140** | **0,5082** | **0,3500** | **39,44** | **940,4 ms** | **0,00 %** | **sí** |
| `sin_instruccion` (contraste) | 140 | 0,6044 | 0,4643 | 464,44 | 31 827,7 ms | 85,71 % | **no** (R156) |

**La nota de las 140 tareas canónicas es 0,5082, no 0,6758.** P1 pedía **≥ 0,62** y el criterio de
falsación estaba escrito: **< 0,55 → el 0,6758 de n=35 era un artefacto del subconjunto**.

**0,5082 < 0,55. P1 FALSADA, y por el criterio que ella misma fijó antes de medir.**

## 2 · Por qué el 0,6758 de la ronda 93 no se reproduce

| | ronda 93 | ronda 94 |
| --- | ---: | ---: |
| tareas | **35** | **140** |
| nota | **0,6758** | **0,5082** |
| acierto | **0,6571** | **0,3500** |
| categorías cubiertas | **2 de 7** | 6 de 7 |

**Las 35 tareas de la ronda 93 eran un subconjunto de 2 categorías** —código y matemáticas—, que son
justo las dos donde el modelo rinde mejor:

| categoría | nota (140 tareas) | acierto | n |
| --- | ---: | ---: | ---: |
| `matematicas` | **0,7122** | **0,9000** | 20 |
| `codigo` | 0,6465 | 0,4000 | 20 |
| `depuracion` | 0,6415 | 0,4000 | 20 |
| `razonamiento` | 0,4546 | 0,3000 | 20 |
| `conocimiento` | 0,4475 | 0,1500 | 20 |
| `uso_herramientas` | 0,4359 | 0,3000 | 20 |
| `creatividad` | **0,2190** | **0,0000** | 20 |

**Media de las dos mejores: 0,6794. Media de las 140: 0,5082.** La diferencia entre las dos cifras
es el subconjunto, no el contrato. Es la lección de la ronda 78 —*un número que sube al cambiar de
banco no es un número que sube*— y esta ronda la vuelve a pagar.

## 3 · El contrato no cambió, así que la diferencia es del banco

Los dos artefactos declaran el mismo `sha256_conjunto` (`8e8674e0…`): instrucción
«Responde de forma breve y directa.», `max_tokens` 512, plantilla `completion-crudo`. **Es el mismo
contrato, comprobado por huella y no por lectura.** Por tanto:

> **Si la nota baja de 0,6758 a 0,5082 con el mismo contrato, no es el contrato: es el banco.**

## 4 · `cobertura_de_categorias`: P2 cumplida

| qué | valor |
| --- | --- |
| categorías con al menos una correcta | **6 de 7** |
| valor del ítem | **0,8571** |
| las que cubren | `codigo`, `conocimiento`, `depuracion`, `matematicas`, `razonamiento`, `uso_herramientas` |
| la que falta | **`creatividad`**, con **0 de 20 correctas** y nota 0,2190 |

**Igual que la ronda 92: 6 de 7.** El recableado **no cuesta cobertura**, así que el riesgo de
−1,14 puntos que el §0 del prompt preveía **no se materializa**. P2 cumplida.

## 5 · La intersección: 20 tareas, no hay trade (R73)

| qué | valor |
| --- | --- |
| tareas donde ningún brazo truncó | **20** |
| suelo declarado | **70** |
| `se_publica_el_trade` | **`false`** |

El brazo de contraste trunca el **85,71 %** con el tope en 512, así que la intersección se queda en
las 20 tareas donde no truncó. **Por debajo del suelo de 70 no hay potencia para publicar el trade**,
y no se publica. Es R73 aplicada en la dirección incómoda: el contraste habría sido la tabla más
lucida del documento y no se puede escribir.

## 6 · El `throughput`, con las cinco corridas (R153)

| corrida | tok/s |
| ---: | ---: |
| 1 | 16,0846 |
| 2 | 16,8160 |
| 3 | 15,7095 |
| 4 | 16,7190 |
| 5 | 16,6252 |
| **agregado** | **16,5449** |

**Estado contra la meta de 40 tokens/s: 0,413622.** La meta y la unidad se declaran juntas (R155) y
el denominador —`sum(latencia_ms)/1000` de las **mismas** muestras— se declaró **antes** de medir
(la lección de la ronda 80).

**Las cinco se publican, no solo la agregada.** Con las cinco delante no se puede elegir el
denominador después de ver el numerador.

## 7 · El brazo de contraste, reutilizado con verificación (T29)

El §6 pedía **140 generaciones nuevas** para `sin_instruccion`. **No se gastaron: se reutilizaron las
140 de la ronda 93**, y la reutilización se justifica con una tabla, no con una promesa:

| condición | comprobación |
| --- | --- |
| mismo contrato | `sha256_conjunto` **idéntico** en los dos volcados |
| mismo banco | las 140 tareas de `examples/judge-tasks.json` |
| misma medición | **8 de 8 muestras frescas dan el mismo número de tokens y el mismo truncamiento** |

| tarea | tokens ahora | tokens v93 | trunca ahora | trunca v93 | ¿coincide? |
| --- | ---: | ---: | :---: | :---: | :---: |
| `m01` | 512 | 512 | sí | sí | **sí** |
| `m02` | 88 | 88 | no | no | **sí** |
| `m03` | 512 | 512 | sí | sí | **sí** |
| `m04` | 512 | 512 | sí | sí | **sí** |
| `m05` | 134 | 134 | no | no | **sí** |
| `m06` | 267 | 267 | no | no | **sí** |
| `m07` | 512 | 512 | sí | sí | **sí** |
| `m08` | 512 | 512 | sí | sí | **sí** |

**Media de tokens: 381,12 ahora, 381,12 en el v93.** El motor es determinista con este prompt y este
tope, así que la medición de la ronda 93 **es** esta medición.

**132 generaciones ahorradas.** Repetir 140 respuestas de 512 tokens a 3,2 tok/s cuesta ~5 h de CPU
para confirmar lo confirmado. **La diferencia entre reutilizar con evidencia y rellenar con un número
es la tabla de arriba**, y por eso está.

**El límite, declarado:** el artefacto v93 **no declara el modelo**. El medidor de esta ronda usa
`qwen2.5-coder-1.5b-instruct-q4_k_m.gguf`, el mismo que declara el v92, así que la identidad del
sistema es una **inferencia por el fichero del modelo** y no una lectura del artefacto. El brazo de
contraste **no se cobra** —solo se publica como contraste— y queda `no_comparable` por R156.

## 8 · Lo que este documento NO permite concluir

1. **No permite decir que el contrato v93 sea mejor.** Sobre 140 tareas da **0,5082** contra el
   **0,5049** del v92 con tope 96: **+0,0033 de nota, 0 de acierto**, y **+10,84 tokens por tarea**.
   El contrato nuevo **no compra calidad: compra longitud.**
2. **No permite publicar el trade** de instrucción: la intersección es de 20 tareas y el suelo es 70.
3. **No permite cobrar el `throughput` saturado** de la lectura n=35 (44,74 tok/s): sobre 140 tareas
   el producto hace **16,5449 tok/s**, no 44,74. La lectura de 35 tareas era **2,7 veces** la real.

## 9 · El comando

```bash
.venv/Scripts/python.exe scripts/measure-banco-v94.py --tareas 140 --brazos con_instruccion
.venv/Scripts/python.exe /c/tmp/p94-fusion.py          # fusiona el contraste del v93 con su verificacion
.venv/Scripts/python.exe scripts/analiza-banco-v94.py
```
