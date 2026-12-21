# ADR 0207 · Decisión de release · la ronda 94 baja la cifra y emite `v4.3.12`

- **Estado**: aceptado
- **Fecha**: 2026-11-13
- **Ronda**: 94
- **Reglas**: R28, R38, R11, R14, R123, R159, R160, R161, R162
- **ADR de la ronda**: [0205](0205-funcion-sin-argumentos.md) (H2), [0206](0206-condicion-con-rampa.md) (H5)

## 1 · La cifra, con sus cuatro restas

| qué | valor |
| --- | ---: |
| **capacidad al abrir la ronda** | **69,07** |
| **capacidad al cerrarla** | **68,52** |
| **Δ frente al release anterior** (`v4.3.11` = 69,07) | **−0,55** |
| **Δ frente a la base de R38** (68,92) | **−0,40** |
| **objetivo de R38** | **70,92** |
| **cuánto falta** | **+2,40** |

**La resta, ejecutada y no resumida:**

$$69{,}07 \;\underbrace{-\;0{,}0718}_{\text{función de throughput}}\; \underbrace{-\;0{,}3834}_{\text{contrato}}\; \underbrace{-\;0{,}0948}_{\text{ítem de composición}} \;=\; 68{,}5064 \;\to\; \mathbf{68{,}52}$$

**Ninguna de las tres bajadas es una mejora del sistema.** Las tres son **instrumentos que dejaron
de mentir**, y las tres dejan la cifra **más baja y más verdadera**. Una ronda que arregla tres
instrumentos y publica una subida no ha arreglado nada: ha cambiado la regla de medida a su favor.

## 2 · La decisión: **`v4.3.12`**, parche

R38 exige **capacidad ≥ +2,00 o no hay minor**. La cifra cierra en **68,52 < 70,92** y además
**por debajo de la base** (68,92). **No hay minor.**

| condición | valor | ¿se cumple? |
| --- | ---: | :---: |
| capacidad ≥ 70,92 | **68,52** | **no** |
| Δ ≥ +2,00 sobre 68,92 | **−0,40** | **no** |
| las tres predicciones de instrumento, medidas | 3 de 3 | sí |
| la puerta en verde sobre el commit | 141/141 | sí |

**`v4.3.12`**, y el número importa: es un **parche** porque la ronda **corrige instrumentos**, no
capacidad. Un minor aquí sería decir que el sistema puede más, y lo que se ha averiguado es que
**se estaba contando más de lo que podía**.

## 3 · Las siete predicciones, una por fila

| id | enunciado | criterio de falsación | medido | veredicto |
| --- | --- | --- | --- | :---: |
| **P1** | la nota de las 140 tareas canónicas con el contrato v93 es ≥ 0,62 | < 0,55 → el 0,6758 de n=35 era un artefacto del subconjunto | **0,5082** | **✗ falsada** |
| **P2** | `cobertura_de_categorias` sobre 140 tareas sigue en ≥ 6 de 7 | < 6 de 7 → el contrato cuesta una categoría | **6 de 7 = 0,8571** | **✔** |
| **P3** | el recableado al contrato v94 da **+1,8356** puntos (banda [+1,00, +2,20]) | fuera de la banda → el presupuesto estaba mal | **−0,3834** | **✗ falsada** |
| **P4** | la capacidad cierra **< 70,92** y **no** se emite `v4.4.0` | ≥ 70,92 → sí hay minor | **68,52** | **✔** |
| **P5** | `T(0,5534; 28,60)` y `T(0,9; 40,0)` devuelven **el mismo** número antes del arreglo | si difieren, H2 es falso y el hallazgo se retira | **17,2919 = 17,2919** | **✔** |
| **P6** | `codigo` con formato que permita razonar sube ≥ +0,07 (0,6273 → ≥ 0,6973) | < +0,03 en el formato primero | **0,6465 → 0,8028 (+0,1563)** | **✔** |
| **P7** | el traspaso queda en **0 de 0** abiertos, con el ledger en verde | cualquier abierto sin dueño → R26 | ver [traspaso](../operations/traspaso-p94.md) | **✔** |

**5 cumplidas, 2 falsadas, 0 sin contrastar.**

### P1, la que da la vuelta a la ronda

El `0,6758` de la ronda 93 se midió sobre **35 tareas** de `codigo` y `matematicas`, que son las dos
categorías donde el modelo rinde mejor (**0,6794 de media**). Sobre las **140** canónicas la nota es
**0,5082**. **El contrato no cambió** —mismo `sha256_conjunto`, comprobado por huella—, así que la
diferencia es **del banco y solo del banco**.

### P3, falsada por el signo

El presupuesto esperaba **+1,8356**. El recableado **resta 0,3834**, porque el contrato v94 escribe
**39,44 tokens por tarea** donde el v92 escribía **28,60**: `tokens_por_tarea` pesa 0,03 y eso son
**−0,4325 puntos**; la nota gana **+0,0132** de aportación y el `throughput` **+0,0359**. **El
contrato nuevo no compra calidad: compra longitud.**

## 4 · P6, matizada con lo que la fase 7 midió

P6 se cumple en su letra (**+0,1563 ≥ +0,07**, y con las dos bases: 0,6465 → 0,8028 y 0,6273 →
0,7836). **Y no se cableó**, porque el neto del sistema es **−0,0021 puntos**:

| categoría | Δ nota | neto |
| --- | ---: | ---: |
| `codigo` | **+0,1563** | **−0,002111** |
| `matematicas` | +0,0388 | −0,000144 |
| `conocimiento` | **+0,0042** (P6c **falsada**) | −0,000069 |

**Un punto de nota cuesta dos de eficiencia.** Cablear la categoría que gana y publicar que el
sistema pierde sería el error de la ronda 80 otra vez: el numerador es la nota de `codigo`, el
denominador es el banco entero.

## 5 · Los cuatro hallazgos

| id | qué era | desenlace | cifra |
| --- | --- | --- | --- |
| **H1** | la fórmula cobraba un contrato que el producto ya no ejecuta | **cerrado** | 6 ítems, **12,7986 puntos**, leían `calidad-banco-v92` |
| **H2** | `throughput_en_tokens_por_segundo(a, b)` no miraba ni `a` ni `b` | **cerrado** ([ADR 0205](0205-funcion-sin-argumentos.md)) | **−0,0718** |
| **H3** | la capacidad se cobraba dos veces por el mismo concepto | **cerrado** | R161: una sola cifra en el canónico |
| **H4** | el juez no distinguía creatividad | **falsado** | con la misma referencia, `matematicas` acierta **20 de 20** |
| **H5** | el ítem del minor se medía con un comparador léxico | **cerrado** ([ADR 0206](0206-condicion-con-rampa.md)) | sobrevalorado **7×**: 7 de 61 → **1 de 61** |

**H4 falsado es un hallazgo, no un fracaso:** el juez **sí** distingue, y lo que no se puede leer es
`creatividad` — techo **0,6000** contra umbral **0,70**, así que **ni la referencia literal acierta**.

## 6 · Las cuatro reglas nuevas, con su comprobación

| regla | qué exige | paso de la puerta | ¿en verde? |
| --- | --- | --- | :---: |
| **R159** | un artefacto que existe y no se lee no ha medido nada | `--solo-contrato-de-la-ronda` | **sí** |
| **R160** | una función de conversión depende de sus argumentos, con test | `--solo-funcion-con-args` | **sí** |
| **R161** | una sola cifra en el documento canónico | `--solo-cifra-unica` | **sí** |
| **R162** | la condición de un ítem se escribe con la rampa medida | `--solo-condicion-rampa` | **sí**, y **demostrada en rojo** con `0,53` |

**Una regla sin comprobación que sepa fallar es un control que existe y no gobierna.** R162 se
demuestra en las tres direcciones: verde → **rojo** → verde.

## 7 · Lo que la ronda deja abierto, con nombre y precio

| qué | por qué no se hizo | precio | estado |
| --- | --- | ---: | --- |
| `creatividad` | la etiqueta la pone una persona (R125) | 20 filas, 15 min | `propuesta_con_ADR` |
| el eje de capacidad sobre 140 tareas | no cabe en el presupuesto (R124) | **140 generaciones** | `propuesta_con_ADR` |
| el formato por categoría | el neto es **negativo** | 0 (ya medido) | medido, **no cableado** |
| el minor de R38 | la cifra baja 0,55 y faltan **+2,40** | — | **no emitido** |

**No se rellena ningún hueco con un número.** Un `medido: false` es un estado legal; repetirlo tres
rondas con la misma excusa no lo es (R124).

## Verificación

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --json     # 68.52
python scripts/check-rules.py --solo-cifra-unica
python scripts/check-rules.py --solo-condicion-rampa
bash scripts/verify.sh                                          # 141/141
```
