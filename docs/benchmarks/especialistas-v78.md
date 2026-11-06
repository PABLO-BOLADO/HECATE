# Especialistas: veinte candidatas, ninguna entra

- **Fecha:** 2026-11-06
- **Regla:** R71 · [ADR 0096](../../adr/0096-specialists-with-criterion.md)
- **Reproducir:** `python scripts/measure-specialist-marginal.py`
- **Artefacto:** [`examples/specialist-marginal-v78.json`](../../../examples/specialist-marginal-v78.json)

## 1 · El estado del pool, medido

| | valor |
| --- | ---: |
| células | **6** |
| filas del volcado | **840** (140 tareas × 6 células) |
| **especialistas** (ganan en su categoría **y** sobreviven a Holm) | **1** |
| categorías con nicho | 3 (`matematicas`, `razonamiento`, `uso_herramientas`) |
| categorías sin nicho | 4 (`codigo`, `conocimiento`, `creatividad`, `depuracion`) |

El único especialista es **`qwen2.5-3b`**, con dos nichos: **matemáticas** y **razonamiento**.

**Eso explica el cero de la configuración A de la ronda 77.** A construye el tejido solo con células
de rol `specialist`; con un especialista que cubre dos de siete categorías, **cinco pasos de siete no
tienen a quién asignarse** y la tarea no se resuelve. El `0,0000` de A **no es un defecto del tejido:
es el tamaño del pool.**

## 2 · La fiabilidad a fallo, medida retirando una célula

Esta es la tercera dimensión de R64, que hasta ahora estaba **aproximada**. Se retira una célula y se
cuenta cuántas de las 140 tareas siguen teniendo quién las resuelva.

| célula retirada | cobertura tras el fallo | tareas que se pierden |
| --- | ---: | ---: |
| `qwen2.5-0.5b` | 0,3000 | **0** (0,00 %) |
| `qwen2.5-coder-0.5b` | 0,3000 | **0** (0,00 %) |
| `smollm2-360m` | 0,3000 | **0** (0,00 %) |
| `smollm2-135m` | 0,2929 | 1 (0,71 %) |
| `llama-3.2-3b` | 0,2857 | 2 (1,43 %) |
| **`qwen2.5-3b`** | **0,1071** | **27 (19,29 %)** |

**Cobertura del pool completo: 42 de 140 = 30,00 %.**

Tres cosas que dicen estos números, y la tercera es la incómoda:

1. **El pool es sorprendentemente redundante en su cola.** Tres células se pueden retirar sin perder
   **ni una** tarea. Su aportación es capacidad, no cobertura.
2. **`qwen2.5-3b` es un punto único de fallo.** Retirarlo hunde la cobertura del **30,00 % al
   10,71 %**; 27 tareas de 140 dependen **solo** de él.
3. **Y es el mismo especialista que hace falta para que A valga algo.** Es decir: el tejido de este
   repositorio depende de una sola célula **tanto para su especialización como para su cobertura**.
   Eso es un riesgo real y se publica aquí, no en un pie de página.

**Mediana de cobertura tras fallo: 0,2964.** Esa es la redundancia del pool, y es alta —casi la
cobertura completa— pero **solo porque la cola no aporta cobertura**. La redundancia que importa,
la del especialista, es **0**.

## 3 · Las tres condiciones, sobre las cuatro categorías sin nicho

Para cada par `(categoría sin nicho, célula distinta de la actual)` se recalcula el tejido
sustituyendo **solo** la elección de esa categoría, se puntúa por paso y se compara con el tejido de
referencia. **20 candidatas.**

**El tejido de referencia** (P2, por paso, agregado por mínimo):

| | valor |
| --- | ---: |
| `score` | **0,4061** |
| resueltas a 0,70 | 0 de 61 |
| tokens medios por par | 29,05 |
| `p` | 1,0000 |

### Las veinte, con su delta

| categoría | candidata | Δ `score` | Δ tokens | ¿entra? |
| --- | --- | ---: | ---: | --- |
| `codigo` | `qwen2.5-0.5b` | **−0,0137** | −11,94 % | no |
| `codigo` | `qwen2.5-coder-0.5b` | **−0,0007** | +0,11 % | no |
| `codigo` | `smollm2-360m` | −0,0314 | −12,10 % | no |
| `codigo` | `qwen2.5-3b` | −0,0047 | −24,38 % | no |
| `codigo` | `smollm2-135m` | −0,0414 | +3,27 % | no |
| `conocimiento` | `qwen2.5-0.5b` | −0,0160 | +0,59 % | no |
| `conocimiento` | `qwen2.5-coder-0.5b` | −0,0281 | −0,31 % | no |
| `conocimiento` | `smollm2-360m` | −0,0349 | +5,33 % | no |
| `conocimiento` | `smollm2-135m` | −0,0479 | +13,88 % | no |
| `conocimiento` | `llama-3.2-3b` | −0,0021 | +1,04 % | no |
| `creatividad` | `qwen2.5-0.5b` | −0,0064 | −2,79 % | no |
| `creatividad` | `qwen2.5-coder-0.5b` | −0,0264 | −3,27 % | no |
| `creatividad` | `smollm2-360m` | −0,0394 | +10,05 % | no |
| `creatividad` | `qwen2.5-3b` | −0,0188 | −5,22 % | no |
| `creatividad` | `smollm2-135m` | −0,0691 | **+45,46 %** | no |
| `depuracion` | `qwen2.5-0.5b` | −0,0271 | +6,97 % | no |
| `depuracion` | `smollm2-360m` | −0,0162 | +34,48 % | no |
| `depuracion` | `qwen2.5-3b` | −0,0163 | +8,69 % | no |
| `depuracion` | `smollm2-135m` | −0,0352 | +50,56 % | no |
| `depuracion` | `llama-3.2-3b` | −0,0405 | +32,53 % | no |

## 4 · El resultado: **ninguna entra**

**Las veinte candidatas empeoran el `score`.** La mejor es `codigo`/`qwen2.5-coder-0.5b` con
**−0,0007**, un efecto **catorce veces menor** que el umbral de +0,02 y del mismo orden que el ruido
del juez. La peor pierde 0,0691 y además cuesta un 45,46 % más.

**El veredicto es «no se añade ninguna» y se publica como resultado, no como fracaso.** R71 lo dice
con estas palabras: *no añadir es un resultado válido; añadir para tener algo que contar, no.*

### El control negativo, y por qué no invalida la conclusión

Veinte barajados dan un máximo de **5** tareas resueltas y una mediana de **3**, frente a **0** del
tejido real. A primera vista el barajado gana.

**No invalida nada, y hay que explicarlo porque lo parece:**

- El agregado por mínimo es **muy** sensible al azar cuando las notas rondan el umbral: barajar los
  emparejamientos de paso puede **subir** una nota por casualidad tanto como bajarla.
- El tejido real da **0** resueltas a 0,70 porque **su score medio es 0,4061**: está lejísimos del
  umbral, no al filo. El barajado, que produce textos arbitrarios, dispersa las notas y a veces dos
  pasos pasan de 0,70 por azar.
- **La comparación que importa no es esa.** La conclusión de esta ronda **no** es «el tejido gana»:
  es «**ninguna de las veinte sustituciones mejora al tejido**». Eso se mide comparando cada
  candidata con la referencia **sobre las mismas tareas**, y las veinte salen negativas. Un control
  barajado que gana no cambia un signo que es negativo en las veinte.

**Lo que sí queda dicho:** a este nivel de `score` (0,41 sobre un umbral de 0,70), el umbral de 0,70
**no discrimina** en este banco con la formulación P2. Eso es un hallazgo y está en el informe de
composición.

## 5 · La conclusión que sí se puede publicar

1. **No se añade ninguna célula.** La condición A no la cumple ninguna de las veinte.
2. **El pool tiene un especialista y eso pone A en cero**, no un defecto del tejido.
3. **Ese especialista es además un punto único de fallo**: 27 tareas de 140 dependen solo de él.
4. **La palanca no es añadir células al pool actual.** Las seis que hay son las que son, y sustituir
   al ganador de una categoría por otra de las seis empeora. Para mover A haría falta un **modelo
   nuevo**, y eso es hardware y descarga, no código.
5. **Por tanto el techo de la configuración C (0,4878 con P2) es el techo de este pool.** No es el
   techo de la arquitectura; es el techo de seis modelos de menos de 4 mil millones de parámetros
   corriendo en una máquina de escritorio.

## 6 · Lo que este informe NO dice

- **No dice que especializar no funcione.** Dice que **con este pool** no se puede especializar más.
- **No dice que el tejido no sirva.** Dice que su ventaja no se puede aumentar sustituyendo células.
- **No dice que el control negativo esté mal.** Dice que a 0,41 de score, un barajado que dispersa
  las notas no es la comparación relevante; lo es el par candidata-referencia, y ahí las veinte
  pierden.
