# ADR 0212 · El formato compra nota y la paga en tokens, y el neto es negativo en las nueve palancas

- **Estado:** Aceptado
- **Fecha:** 2026-11-13
- **Ronda:** 95 · fase 4 (T35–T46)
- **Regla que se estrena:** [R164](../adr/0040-non-negotiable-rules.md) · una palanca con neto no
  positivo no se cablea, y el bloqueo lo sujeta un test
- **Sustituye a:** la tesis de [ADR 0208](0208-la-nota-se-paga-en-estructura.md) **en su
  dirección**, no en su aritmética. La aritmética de 0208 se ejecuta aquí y da el signo contrario.

## 1 · Qué se midió, y con qué contrato

Tres formatos breves sobre las dos categorías caras, **120 generaciones**, el mismo tope (512) y la
misma plantilla (`completion-crudo`). Lo único que cambia es la instrucción de sistema, que entra al
binario por `--instruccion-sistema` —el cuarto parámetro del contrato de R154, y **verificado en el
código**: `measure-banco-v94.py:159` la pasa y `ingress.rs` la sustituye, no la añade.

| id | instrucción literal | bytes |
|---|---|---:|
| **F1** `breve-estructurado` | *Responde en dos líneas: primero el paso que decide, después el resultado.* | 77 |
| **F2** `solo-resultado` | *Responde solo con el resultado final, sin explicación.* | 57 |
| **F3** `codigo-sin-prosa` | *Responde solo el código o el fragmento corregido, sin explicación ni comentarios.* | 85 |

La línea base **se re-puntúa, no se lee**: `calidad-banco-v94-analisis.json` no publica
`razonamiento` por categoría, así que contrastar P4 contra él sería contrastar contra un cero
inventado. Se re-puntuaron las 20 tareas de cada categoría desde `calidad-banco-v94.json` con el
mismo juez (**0 generaciones**) y **reproduce la nota publicada** en las dos categorías
(`0,6465` y `0,6415`, marca `=` en la tabla del analizador).

## 2 · La tabla, sin ninguna celda estimada

| formato | categoría | n | nota | corrección | razonamiento | tokens | truncado |
|---|---|---:|---:|---:|---:|---:|---:|
| — (base v94) | `codigo` | 20 | 0,6465 | 0,7900 | 0,5030 | 91,35 | 0,00 % |
| **F1** | `codigo` | 20 | 0,8217 | 0,8825 | 0,7610 | **266,05** | 15,00 % |
| **F2** | `codigo` | 20 | 0,8385 | 0,8950 | 0,7820 | **263,05** | 10,00 % |
| **F3** | `codigo` | 20 | **0,8436** | 0,8975 | 0,7897 | **266,85** | 15,00 % |
| — (base v94) | `depuracion` | 20 | 0,6415 | 0,5994 | 0,6837 | 112,00 | 0,00 % |
| **F1** | `depuracion` | 20 | 0,7488 | 0,6089 | 0,8887 | **248,40** | 5,00 % |
| **F2** | `depuracion` | 20 | 0,7644 | 0,6232 | **0,9057** | **253,85** | 10,00 % |
| **F3** | `depuracion` | 20 | **0,7905** | **0,7131** | 0,8680 | **242,20** | 5,00 % |

Los seis brazos quedan por debajo del 20 % de truncamiento, así que los seis son comparables
(R156). Todos suben la nota en las dos categorías. **Ninguno baja los tokens.**

## 3 · Las tres predicciones

| # | predicción | medido | veredicto |
|---|---|---:|---|
| **P2** | el mejor formato corta **≥ 35 %** de los tokens | **−154,19 %** (multiplica ×2,54) | **✗ falsada** |
| **P3** | ese formato cuesta **≤ 0,04** de nota | **+0,1490** (sube) | **✔ cumplida** |
| **P4** | `razonamiento` **≥ +0,06** con **≤ +15** tokens | **+0,2867** con **+175,50** | **✗ falsada** por los tokens |

**P2 falsada por el signo.** La instrucción que pide brevedad escribe **el triple**: 313 caracteres
de media en la base, 932 / 946 / 934 en F1 / F2 / F3. El preámbulo sube en proporción (123 → 161 /
164 / 170 caracteres), así que no es «más preámbulo»: es **más de todo**.

**P4 falsada por su segunda mitad, y esa mitad es la que decide.** El razonamiento sube cinco veces
más de lo que la predicción pedía — pero **sólo se compra más caro**, y con un factor ×11,7 sobre el
presupuesto de tokens que la propia predicción se puso. R146 lo dice desde la ronda 93: con dos
puntos no hay curva, y aquí hay **dos puntos y una sola dirección**.

## 4 · El neto del banco entero, con su signo (R164)

El formato se cablearía **sólo en las dos categorías medidas** (R117). Las otras cinco entran con su
valor de hoy. Con eso, el neto del banco se calcula sobre las 140 tareas:

| palanca | neto | `calidad_del_banco` | `tokens_por_tarea` |
|---|---:|---:|---:|
| **F3 en las dos** (ganador por nota) | **−0,158999** | +0,197771 | **−0,599628** |
| F3 sólo `depuracion` | −0,180570 | +0,085143 | −0,365713 |
| F2 sólo `codigo` | −0,185009 | +0,109714 | −0,437580 |
| F3 sólo `codigo` | −0,188015 | +0,112629 | −0,443500 |
| F1 sólo `codigo` | −0,227862 | +0,100114 | −0,442262 |
| F2 en las dos | −0,241180 | +0,179943 | −0,606837 |
| F1 sólo `depuracion` | −0,244626 | +0,061314 | −0,377369 |
| F1 en las dos | −0,257465 | +0,161429 | −0,604608 |
| F2 sólo `depuracion` | −0,274243 | +0,070229 | −0,387329 |

**Las nueve son negativas.** La mejor: la nota del banco sube **0,5082 → 0,5576** (+0,0494) y los
tokens van **39,44 → 83,11** (×2,11). El estado de `tokens_por_tarea` cae de 0,3803 a 0,1805, y a
peso 0,03 eso son **−0,5996 puntos**, contra los **+0,1978** que compra la nota a peso 0,04.

$$\text{neto} = \underbrace{+0{,}1978}_{\text{calidad}} \;\underbrace{-0{,}5996}_{\text{tokens}} = \mathbf{-0{,}1590}$$

**El neto publicado es una cota superior.** `latencia_p50` está saturada en 1,0000 con `p50`
940,4 ms contra una meta de 1 430, así que sólo puede bajar: el neto real será **≤ −0,159**, no
mejor. `throughput` no puede subir con el mismo motor generando el triple de tokens.

## 5 · La decisión

**No se cablea.** Ninguna de las nueve palancas. El bloqueo es de R164 y lo sujeta
`tests/python/test_neto_del_banco.py` (9 tests, verde en 3,01 s). El artefacto es
`examples/neto-del-banco-v95.json`; la regla es el paso 141 de la puerta
(`check-rules.py --solo-neto-del-banco`).

Y **la capacidad no baja de 68,52 por esto**: no cablear deja la cifra donde está. Cablear la habría
llevado a **68,36** (−0,159). Lo que se evita no es una subida: es una bajada.

## 6 · Lo que esto le hace a la tesis de la ronda

El prompt 95 abrió con **H1: «la nota se paga en estructura, no en tokens»**, y con la previsión de
que un formato breve y estructurado comprara `razonamiento` con ~10 tokens.

**La medición dice lo contrario, y con las dos mitades:**

1. **La estructura sí sube** — `razonamiento` +0,2867 en `codigo` y +0,2220 en `depuracion`. La
   primera mitad de la tesis es cierta.
2. **No se paga con ~10 tokens: se paga con +175,50.** La segunda mitad es falsa, y por un factor
   de 17,5×.

Y hay un dato que **no** estaba en la tesis y que la medición trae: **la corrección también sube**
(`codigo` 0,7900 → 0,8975; `depuracion` 0,5994 → 0,7131). No es que el juez premie prosa: es que
**el modelo responde mejor cuando se le pide de otra forma**, y responde mejor escribiendo más. El
trade no es «estructura contra tokens» sino **«calidad contra tokens», con un precio de 8,0 tokens
de gasto por cada 0,01 de nota del banco**.

$$\frac{83{,}11 - 39{,}44}{0{,}5576 - 0{,}5082} = \frac{43{,}67}{0{,}0494} = 884\ \text{tokens por punto de nota}$$

A peso 0,03 contra 0,04, el punto de nota cuesta más de lo que vale. Esa es la aritmética, y es la
que cierra la ruta A de §4.3 del prompt.

## 7 · Lo que NO se hace, y queda declarado

- **No se cablea nada.** Ni el ganador por nota.
- **No se descarta el formato para siempre.** Lo que se ha medido es **estos tres** formatos con
  **este** motor (`qwen2.5-coder-1.5b-instruct-q4_k_m`). Un motor que obedezca la restricción de
  contenido podría cortar de verdad; el aparato para medirlo ya existe y cuesta 120 generaciones.
- **No se toca el juez.** Sube `correccion` y `razonamiento` en la misma dirección, y R111 lo avala
  con 92,02 % y 0 falsos positivos. La pregunta de si premia registro o contenido **no se contesta
  aquí**: pide un control negativo (relleno léxico neutro hasta igualar longitud) que no está en
  esta fase, y se deja como `propuesta_con_ADR` con su comando literal en `palancas-v95.json`.
- **No se re-mide** (R14). La fase 5 mide el ganador sobre el banco entero por **otro** motivo
  —R152, los seis ítems juntos— y no para re-abrir esta falsación.

## 8 · Consecuencias sobre la ronda

| qué | antes | después |
|---|---:|---:|
| capacidad si se cableara el ganador | 68,52 | **68,36** |
| capacidad al no cablear | 68,52 | **68,52** |
| `calidad_del_banco` (estado) | 0,5082 | 0,5576 *(sólo si se cableara)* |
| `tokens_por_tarea` (estado) | 0,3803 | 0,1805 *(sólo si se cableara)* |
| ruta A de §4.3 del prompt | **+0,24 … +1,42** | **cerrada**, neto negativo en las nueve |

**La ronda 95 no cruza 70,92 por esta vía.** P6 se cumplirá: la capacidad cierra por debajo del
objetivo y **no hay `v4.4.0`**. Lo que la ronda sí entrega es la respuesta a «¿y si el formato
cortara?»: **no corta, con tres intentos y 120 generaciones**, y el número que lo dice tiene signo.
