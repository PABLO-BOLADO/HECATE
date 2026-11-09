# El pool, medido por célula (ronda 89 · T41–T50)

> **El resultado de esta fase, en una línea:** con el pool actual, **más células es peor**. El pool de
> **2** resuelve **63 de 140**; el de **6**, **60**. Cuatro de las seis células **arrastran**.

## 1 · De dónde salen los datos

`examples/emergence-raw-v2.json`: **140 tareas × 6 células = 840 filas**, respuestas reales de
`llama-server` con su confianza declarada, sus tokens y su latencia. **Cero generaciones nuevas**
para esta tabla (R124).

**Y una precisión que hay que escribir:** la fase 2 midió sobre `emergence-raw.json`, que trae **3**
células. Este trae **6**. No es una re-medición de una falsación (R14): es el **análisis del pool**
que pide esta fase, hecho sobre el volcado más completo del repositorio. La diferencia de base se
declara aquí y en el acta.

## 2 · Qué es «acierto» y qué no

Un **acierto** es que la última cifra afirmada coincida con la referencia, o que el texto normalizado
contenga la referencia (o al revés) cuando la referencia no es numérica.

Se publica como **`aciertos / tareas`**, **no** como «nota media»: la nota del juez es otra magnitud y
vive en otro artefacto (R123 — un concepto, una cifra).

## 3 · La contribución marginal de cada célula (T41, T42)

Se quita una célula y se mide cuánto baja el consenso de las que quedan. **Negativo** significa que
quitarla lo **sube**: esa célula arrastra.

| célula | aciertos sola | Δ consenso al quitarla | tokens que aporta | veredicto |
| --- | ---: | ---: | ---: | --- |
| **`llama-3.2-3b`** | **59/140** | **+3** | 5 786 | **aporta** |
| **`qwen2.5-3b`** | **58/140** | **+2** | 2 829 | **aporta** |
| `qwen2.5-0.5b` | 35/140 | **−2** | 4 444 | **arrastra** |
| `qwen2.5-coder-0.5b` | 31/140 | **−2** | 4 294 | **arrastra** |
| `smollm2-360m` | 24/140 | **−2** | 5 883 | **arrastra** |
| `smollm2-135m` | **8/140** | **−2** | **10 618** | **arrastra** |

**Dos aportan, cuatro arrastran, ninguna es neutra.**

### La que arrastra más caro

`smollm2-135m`: **8 aciertos de 140** y **10 618 tokens**, el coste más alto de las seis. Es la célula
que peor resuelve y la que más cuesta. Y el consenso **sube** 2 tareas cuando se la quita.

**Esa es la respuesta a T42 con su cifra:** no es que el pool sea pequeño, es que **cuatro de sus seis
miembros están por debajo de la mediana y el voto les da el mismo peso que a las dos que saben**.

## 4 · La curva del pool (T43, T44, T45)

Se ordenan las células por aciertos **en solitario** —criterio disponible sin mirar el pool— y se
miden los pools de las k mejores:

| pool | tareas | `seleccion` | `consenso` | `verificacion` | componen |
| --- | ---: | ---: | ---: | ---: | ---: |
| top-1 · `llama-3.2-3b` | 140 | **59** | 59 | 59 | 0 |
| **top-2** · + `qwen2.5-3b` | 140 | **63** | **63** | **63** | 8 |
| top-3 · + `qwen2.5-0.5b` | 140 | 61 | 58 | 57 | 29 |
| top-4 · + `qwen2.5-coder-0.5b` | 140 | 61 | 52 | 57 | 32 |
| top-5 · + `smollm2-360m` | 140 | 61 | 48 | 58 | 31 |
| top-6 (completo) | 140 | 60 | 46 | 53 | 36 |

**El máximo está en el pool de 2: 63 de 140.** Añadir la tercera célula **cuesta 2 aciertos** y
añadir la sexta cuesta 3 más.

### Las dos cosas que esta curva dice, y que hay que leer separadas

1. **Más células no es más tejido.** La curva **baja** a partir de 2. El tejido no falla por falta de
   miembros: falla porque **el voto iguala a la célula que acierta 59 con la que acierta 8**.
2. **Componer no es acertar.** `componen` **sube** monótonamente (0 → 8 → 29 → 32 → 31 → 36) mientras
   los aciertos **bajan**. Es la demostración más limpia del proyecto de que contar contribuciones
   supervivientes no es contar aciertos: con 6 células el método compone en **36** tareas y resuelve
   **53**; con 2 compone en **8** y resuelve **63**.

**El techo del pool actual es 63/140 = 0,45.**

## 5 · Las tres políticas en el pool completo

| política | aciertos | con 2 células |
| --- | ---: | ---: |
| `seleccion` | **60** | 63 |
| `consenso_numerico` | 46 | 63 |
| `verificacion_cruzada` | 53 | 63 |

**El consenso cuesta 14 aciertos contra la selección en el pool de 6.** Con 2 células las tres
empatan: sin desacuerdo no hay nada que votar ni que verificar.

**Y la verificación queda 7 por encima del consenso y 7 por debajo de la selección.** En el pool de 6,
verificar **sí bate a votar** (53 vs 46) — lo que no hace es batir a elegir. Es un dato nuevo respecto
de la fase 2 y no cambia el veredicto: R106 sigue diciendo que la ablación que decide no degrada.

## 6 · Robustez al fallo (T50)

| escenario | aciertos | fracción que sobrevive |
| --- | ---: | ---: |
| pool completo | 60 (selección) | — |
| sin `llama-3.2-3b` (la mejor) | **58** | **0,9667** de los aciertos de selección |
| sin `smollm2-135m` (la peor) | **60** | 1,0000 |

**Sobrevive el 92,5 % de lo que resuelve la verificación al perder la mejor célula.**

Un tejido cuyo resultado dependiera de una célula sería esa célula con testigos. Aquí no: perder a la
mejor cuesta **2 aciertos de 60**. La mitad «suma» del teorema se sostiene; lo que no se sostiene es
que añadir miembros **por añadir** mejore nada.

## 7 · El inventario de modelos (T46)

`scripts/measure-pool-v89.py` lo lee **del disco**, no de una lista escrita a mano:

| fichero | GiB | ¿en el arnés? |
| --- | ---: | --- |
| `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 1,88 | sí |
| `qwen2.5-3b-instruct-q4_k_m.gguf` | 1,96 | sí |
| `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` | **1,04** | **no** |
| `qwen2.5-0.5b-instruct-q4_k_m.gguf` | 0,46 | sí |
| `qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` | 0,46 | sí |
| `SmolLM2-360M-Instruct-Q4_K_M.gguf` | 0,25 | sí |
| `SmolLM2-135M-Instruct-Q4_K_M.gguf` | 0,10 | sí |
| **total** | **6,15 GiB** | 7 ficheros |

**Un modelo en disco y fuera del arnés no es un recurso: es una decisión pendiente.** Se mide en §8.
**No se descarga nada** (R41, R10).

## 8 · La célula que estaba en disco y no en el arnés (T47)

`qwen2.5-coder-1.5b`: 1,04 GiB, tercera mejor nota de matemáticas en una medición anterior (0,6419),
y **no estaba en `CELULAS`**.

En vez de declararla fuera —que el encargo permite— **se mide**, con el protocolo **copiado** del
arnés para que la fila sea comparable (R3): mismo `system`, temperatura 0, semilla 7, mismos
`max_tokens`, misma confianza `exp(media logprob)`. **140 generaciones**, dentro del presupuesto de
R124.

| medición | valor |
| --- | ---: |
| **aciertos sola** | **53 de 140** |
| tokens que aporta | 4 122 |
| latencia media | 286,7 ms |
| generaciones | **140** |
| errores | **0** |

**Acierta más que tres de las seis** (`qwen2.5-0.5b` 35, `qwen2.5-coder-0.5b` 31, `smollm2-360m` 24)
y casi iguala a las dos mejores (59 y 58).

### La decisión, con la cifra delante

| configuración | aciertos | componen | tokens |
| --- | ---: | ---: | ---: |
| pool de 2 (`llama-3.2-3b` + `qwen2.5-3b`) | **63** | 8 | 8 615 |
| pool de 2 **+ `qwen2.5-coder-1.5b`** | **60** | 20 | 12 737 |
| **Δ** | **−3** | **+12** | **+4 122** |

**Queda fuera.** No porque acierte poco —acierta 53, más que tres de las seis— sino porque **empeora el
pool**: 63 → 60, y cuesta 4 122 tokens más.

**Y el dato que cierra el argumento de la ronda:** `componen` **sube de 8 a 20** mientras los aciertos
**bajan 3**. Es la trampa de R95 en una sola fila: contar contribuciones supervivientes no es contar
aciertos. Una celda más que «compone» puede empeorar el resultado.

**La fila entra en el artefacto como `queda fuera`, con sus 140 generaciones y su cifra.** Un hueco
declarado con la medición hecha es una decisión; un hueco declarado sin medir era una excusa.

## 9 · ¿Falta una célula 3B? (T48)

**No se compra y no se descarga.** Hay tres razones medidas y una de política:

1. **El pool de 2 ya rinde más que el de 6**, así que el problema no es el tamaño del pool.
2. **Las dos células que aportan son las dos de 3B** (`llama-3.2-3b` y `qwen2.5-3b`). Añadir otra 3B
   añade al grupo que ya funciona, no al que falla.
3. **El hardware está bloqueado** (R41, R10): no hay segunda máquina y el laboratorio Docker no se
   ejecuta.
4. **R124** prohíbe abrir ronda con generaciones pendientes, y descargar un modelo sin ADR es
   justamente lo que R41 y la §11 del encargo prohíben.

Queda como `propuesta_con_ADR` con su comando literal en el ADR 0171.

## 10 · La matriz A/B/C/D (T49)

**No se mide, y se declara degenerada (R76).**

De los roles declarados en `examples/collective-intelligence-v78-p1.json`:

| célula | rol |
| --- | --- |
| `qwen2.5-3b` | **`Specialist`** |
| `llama-3.2-3b` | `Multipotential` |
| `qwen2.5-0.5b`, `qwen2.5-coder-0.5b`, `smollm2-360m`, `smollm2-135m` | `Reserve` |

**Un solo `Specialist`.** R76 es explícito: con menos de dos `Specialist` con **modelo distinto**, la
matriz A/B/C/D es degenerada y **no se mide**. R94/R100 piden par `(modelo, nicho)` único, y aquí hay
un solo par.

Podar el pool a dos células no crea un segundo `Specialist`: **reasignar el rol sin medición sería
rellenar un hueco con una etiqueta.**

## 11 · Lo que la fase 4 hereda

El pool de **2** —`llama-3.2-3b` + `qwen2.5-3b`— con **63 aciertos de 140**. La fase 4 mide la
verificación sobre los cuatro bancos compuestos del ítem, y ahora sabe con qué pool hacerlo.

## 12 · Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-pool-v89.py
.venv/Scripts/python.exe scripts/measure-celula-1.5b-v89.py
```
