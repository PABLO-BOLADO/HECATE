# La medición de latencia de la ronda 91 (v91 · T13 y T16)

**El artefacto es `examples/latencia-v91.json`.** Este documento explica qué se midió, cómo se
intercaló (R3), qué resolución tiene el instrumento y qué se puede y qué no se puede afirmar con él.

## 1 · Qué se midió, y con qué configuración

Cuatro brazos, **las mismas 40 tareas**, la misma semilla (7) y `temperature = 0`. La diferencia entre
brazos es **una sola cosa cada vez**, que es lo único que permite atribuir un efecto a una causa.

| brazo | endpoint | formato | `max_tokens` | mensaje de sistema | qué aísla |
| --- | --- | --- | ---: | --- | --- |
| `A_producto` | `/completion` | `prompt` en crudo | **64** | no | **la configuración del producto** |
| `B_plantilla` | `/v1/chat/completions` | `messages` | 64 | no | la plantilla de chat |
| `C_instruccion` | `/v1/chat/completions` | `messages` | 64 | **sí** | **la instrucción de entrega** |
| `D_volcado` | `/v1/chat/completions` | `messages` | 96 | sí | reproduce el volcado de la `v3.6.0` |

La configuración del brazo A está **citada del código** en
`docs/operations/configuracion-del-producto-v91.md`: `DEFAULT_MAX_TOKENS = 64`
(`ingress.rs:298`), `prompt` en crudo (`llama_cpp.rs:78`), sin mensaje de sistema (`openai.rs:92`).

El mensaje de sistema del brazo C **no se inventa**: es el literal que ya existe en
`scripts/measure-emergence.py:204`, copiado carácter por carácter.

## 2 · Cómo se intercaló (R3)

**Una pasada de cada brazo por turno**, nunca un brazo entero y después otro. El artefacto lo deja
comprobable: `p50_de_cada_pasada` guarda cada pasada en orden, y `protocolo.intercalado` lo declara.

El motivo está medido en la ronda 75 y lo repite el §8 del prompt: medir A cinco veces y después B cinco
veces confunde la deriva térmica entre tandas con la diferencia entre configuraciones. Con el
intercalado, las dos configuraciones pagan el mismo calentamiento.

**Los brazos B, C y D van con una sola pasada y el A con cinco.** No es una economía: con
`temperature = 0` y semilla fija la generación es **determinista** —el recuento de tokens es idéntico en
las tres corridas de la ronda— y lo único que varía es el tiempo. Solo el brazo que publica latencia
necesita las cinco repeticiones de R139. Correr los otros tres cinco veces sería cinco veces el mismo
número.

## 3 · El resultado, con las cifras del artefacto

| brazo | n | tokens/tarea | p50 (ms) | rango | estado del ítem |
| --- | ---: | ---: | ---: | ---: | ---: |
| `A_producto` | **5** | **62,12** | **10 657,3** | **44,26 %** | **0,1342** |
| `B_plantilla` | 1 | 46,30 | 6 275,8 | — | 0,2279 |
| `C_instruccion` | 1 | 21,98 | 1 487,9 | — | 0,9611 |
| `D_volcado` | 1 | 23,73 | 1 595,5 | — | 0,8963 |

### 3.1 · Los tokens son deterministas; la latencia no

**El recuento de tokens se reprodujo idéntico en tres corridas independientes de la ronda:**

```
corrida 1  (20:18)   A 62,12   B 46,30   C 21,98
corrida 2  (08:11)   A 62,12   B 46,30   C 21,98   D 23,73
corrida 3  (09:12)   A 62,12   B 46,30   C 21,98   D 23,73
```

Los doce valores coinciden al segundo decimal. **El token es una magnitud reproducible en esta máquina.**

La latencia **no**: las cinco pasadas del brazo A dieron 6 714,2 / 6 020,3 / 10 657,3 / 10 736,8 /
10 678,7 ms, un **rango del 44,26 %** sobre la mediana.

### 3.2 · La resolución declarada (R126)

$$\Delta_{mínima} = \frac{rango\%}{100} \times p50 = \frac{44{,}26}{100} \times 10\,657{,}3 = \mathbf{4\,716{,}5\ ms}$$

**El instrumento no distingue dos configuraciones que difieran en menos de 4,7 segundos.** Eso no es un
defecto: es lo que hay, y publicarlo es lo que impide afirmar de más. La tabla de §4 aplica ese límite
a cada afirmación.

## 4 · Qué se puede afirmar y qué no

| afirmación | diferencia | Δ mínima | veredicto |
| --- | ---: | ---: | --- |
| la instrucción de brevedad baja la latencia | 9 169,4 ms | 4 716,5 ms | **medible** |
| la instrucción de brevedad baja los tokens (62,12 → 21,98) | −64,6 % | — | **medible** (determinista) |
| el tope de 96 a 64 baja la latencia | 4 381,5 ms | 4 716,5 ms | **no medible** |
| el tope de 96 a 64 baja los tokens (91,72 → 62,12) | −32,3 % | — | **medible** (determinista) |
| el p50 del producto difiere del de la ronda 90 | 940,1 ms | 4 716,5 ms | **no medible** |

**La tercera y la quinta fila son las incómodas, y se publican igual.** El tope *sí* cambia los tokens
—eso es determinista y está medido— pero **no se puede afirmar que cambie la latencia** con este
instrumento. Y el producto **no se puede afirmar más lento que la configuración de la ronda 90**: la
diferencia de 940 ms está muy dentro del ruido.

## 5 · La descomposición del cociente de la ronda 90

$$\text{tope: } \frac{91{,}72}{62{,}12} = 1{,}48\times \qquad \text{instrucción: } \frac{62{,}12}{21{,}98} = 2{,}83\times$$

$$1{,}48 \times 2{,}83 = \mathbf{4{,}18\times} \qquad\text{el prompt decía } 4{,}54\times$$

**El 4,54× del prompt se reparte en un 1,48× de tope y un 2,83× de instrucción.** La instrucción es
casi el doble de palanca que el tope, y es la que el producto no tiene.

## 6 · Los defectos que esta medición encontró por el camino

### 6.1 · El artefacto no se escribía hasta el final, y se perdieron tres mediciones

La primera versión del medidor solo escribía al terminar. La corrida se cortó dos veces y **no dejó
nada**: 40 minutos de generaciones y ningún artefacto. Ahora `_escribir` se llama **tras cada pasada**,
con `completo: false` mientras falten brazos. Un artefacto parcial con su bandera es infinitamente mejor
que ninguno, y además deja ver qué brazos ya están.

### 6.2 · La salida iba con búfer y el log parecía congelado

`print` acumula 8 KB antes de escribir si la salida está redirigida a un fichero. El operador veía un log
de cero bytes durante media hora y no podía distinguir «trabajando» de «muerto». Se arregla con
`sys.stdout.reconfigure(line_buffering=True)` al entrar en `main`, y con `flush=True` en cada línea de
progreso.

### 6.3 · El analizador comparaba contra una cifra que no gobierna

`scripts/analiza-latencia-v91.py` llevaba dos constantes escritas a mano: `ESTADO_LATENCIA_FORMULA =
0.1472` y `0.7430`. La primera es el valor que **midió** la ronda 90, **no** el que tiene cargado la
fórmula: V90-1 lo declinó (ADR 0181) y el ítem sigue en **0,500157** desde `policies-ab-v39.json`.
Comparar contra 0,1472 daba **−0,078 puntos** donde el honesto es **−2,196**: **28 veces menos**.

Es el defecto que la ronda entera persigue —una cifra copiada que deja de seguir al árbol— cometido por
el script que iba a auditarlo. Ahora los dos valores y los dos pesos se leen de
`compute-capacity.py --json`, y si el árbol cambia, el análisis cambia con él.

## 7 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-latencia-v91.py --seco    # el plan, sin arrancar nada
.venv/Scripts/python.exe scripts/measure-latencia-v91.py           # 8 pasadas, ~50 min
.venv/Scripts/python.exe scripts/analiza-latencia-v91.py           # P3, T17 y T18
```

**Duración medida: 50 minutos** para las 8 pasadas en esta máquina. El presupuesto de generación está
declarado en T20 y esta fase **no gasta generaciones del banco**: re-mide con las mismas 40 tareas
(R124).

## 8 · Lo que esta medición NO hace

- **No adopta la instrucción de brevedad.** Fase 3, con la nota delante (R143).
- **No afirma el salto de latencia del tope.** Está dentro del ruido y se publica `no medible`.
- **No re-mide ninguna falsación** (R14): la fila de la ronda 90 se **cita** del artefacto.
- **No mide el banco de 140.** Mide 40 tareas para el p50, que es una mediana robusta.
