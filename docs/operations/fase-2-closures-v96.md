# Fase 2 · H2 · el tejido gana, o se dice que no puede (T17–T28)

> Ronda 96. Doce tickets, **0 generaciones de las 280 declaradas**. **P2, P3 y P4 falsadas**, y la
> ronda dice **por qué** con nombre (R169).

## 1 · El resultado, en una línea

**El tejido no gana. Ninguna de las cuatro estrategias que componen bate a la ablación; dos empatan
y dos pierden.** La causa está nombrada y medida: `composicion` existe, se ejecuta, y **no paga** en
las 140 tareas canónicas.

## 2 · T17 · El diagnóstico, antes de tocar nada

**`scripts/diagnostico-empate-v96.py`** → `examples/diagnostico-empate-v96.json`.

Replica la comparación del eje reutilizando `measure-ejes-v82.py` (mismo juez, mismo
`elegir_del_tejido`, mismo umbral `0,70`) y **conserva el detalle por tarea**, que el artefacto no
guarda.

```text
control de reproduccion: CUMPLE (publicado 11-11 sobre 140)
  tareas 140 · solo_tejido 11 · solo_router 11 · ambas 47 · ninguna 71
  el tejido devuelve la respuesta de UNA celula : 140 (100.00%)
  el tejido devuelve una SINTESIS               : 0 (0.00%)
  celula elegida mas veces : {'qwen2.5-3b': 76, 'llama-3.2-3b': 56, 'qwen2.5-0.5b': 8}
```

**El hallazgo que ordena la fase: el «tejido» del eje no compone ni una sola vez en 140 tareas.**
`elegir_del_tejido` es una **reimplementación local** de self-consistency (la respuesta más repetida
y, sin mayoría, la de mayor confianza), no las estrategias de `python/hecate/runtime/agregacion.py`.
**Un método que elige no puede superar al router por composición: como mucho lo iguala eligiendo la
misma célula, que es exactamente el 11-11 que se mide.**

| categoría | n | tejido | router | nadie |
| --- | ---: | ---: | ---: | ---: |
| `codigo` | 20 | 1 | 4 | 4 |
| `conocimiento` | 20 | 1 | 1 | 15 |
| `creatividad` | 20 | 0 | 0 | 19 |
| `depuracion` | 20 | 2 | 3 | 12 |
| `matematicas` | 20 | 1 | 1 | 0 |
| `razonamiento` | 20 | **5** | 2 | 10 |
| `uso_herramientas` | 20 | 1 | 0 | 11 |

## 3 · T22 y T23 · La medición: composición contra selección

**`scripts/ablacion-tejido-v96.py`** → `examples/ablacion-tejido-v96.json`. Las cinco estrategias de
`agregacion.py`, sobre las **mismas 840 respuestas**, con el mismo juez y el mismo umbral.

```text
=== composicion contra seleccion · 140 tareas · 0 generaciones ===
  estrategia           compone  tejido  router  ventaja  estado         p
  seleccion                 NO      11      11       +0     0.5       1.0
  consenso_numerico         si      10      10       +0     0.5       1.0
  consenso_textual          si      11      11       +0     0.5       1.0
  union_corroborada         si       8      19      -11  0.2963  0.052239
  fusion_conclusion         si       7      14       -7  0.3333  0.189247
```

**La ablación reproduce el eje: `seleccion` da 11-11.** Ese es el control de que el instrumento de
la fase mide lo mismo que el publicado.

| estrategia | ventaja | tokens | Δ tokens |
| --- | ---: | ---: | ---: |
| `seleccion` (ablación) | **0** | 2 366 | — |
| `consenso_numerico` | 0 | 2 459 | +3,9 % |
| `consenso_textual` | 0 | 2 381 | +0,6 % |
| `union_corroborada` | **−11** | 1 879 | **−20,6 %** |
| `fusion_conclusion` | **−7** | 7 442 | **+214,5 %** |

**Las dos que empatan no componen nada distinto:** el consenso devuelve la respuesta de una célula
cuando hay mayoría, que es lo mismo que hace la ablación. Las dos que **sí** componen pierden.

## 4 · T24 · La ablación, y por qué apagar `seleccion` empeora

`seleccion` es la estrategia del producto que **no compone** (`supervivientes = 1`). Es la ablación
correcta: apaga el mecanismo —componer— y deja todo lo demás igual (mismo juez, mismo banco, mismas
respuestas, misma sesión).

**El resultado es que encender el mecanismo empeora.** `union_corroborada` concatena fragmentos y el
juez lee la **última** cifra de la respuesta: al alargarla, la conclusión queda enterrada y la nota
baja. `fusion_conclusion` lo corrige a medias —deja el fragmento más corroborado **al final**— y aún
pierde 7-14, gastando **3,1× los tokens**.

**Esto confirma por otra vía lo que la ronda 85 ya midió** y la 91 confirmó: `fusion_conclusion`
gana **solo en las categorías con varias piezas en la referencia**. Aquí gana en `depuracion` y
pierde en las otras cinco.

## 5 · T25, T26, T27 · Las tres predicciones del producto

| # | predicción, escrita antes | medido | veredicto |
| --- | --- | --- | --- |
| **P2** | el tejido gana **≥ 17 de 22** | la mejor: **11 de 22** (`seleccion`, `consenso_textual`) | **falsada** |
| **P3** | los tokens suben **≤ +15 %** | `fusion_conclusion` **+214,5 %**; `union_corroborada` −20,6 % | **falsada** para la palanca documentada |
| **P4** | la ablación **nombra la causa** y el delta es ≥ 0,10 | causa **`composicion`**, nominal; el delta de ventaja es **−11 / −7** (negativo) | **falsada**: el mecanismo produce diferencia, y en contra |

**Las tres falsadas, y las tres con el instrumento limpio.** No es que la ronda no encontrara la
palanca: es que **la palanca existe y tiene el signo contrario**.

## 6 · La advertencia que hay que leer antes de la cifra

**Estas respuestas se generaron con el contrato de la ronda 79**, antes de que la ronda 92 cableara
la instrucción de sistema en el binario. Lo que esta fase mide es **el efecto de la estrategia de
agregación sobre respuestas fijas** —que es exactamente la ablación que R106 y R169 piden—, **no la
puntuación absoluta del producto de hoy**. Afirmar lo segundo sería el «número que sube al cambiar de
banco» con otro nombre.

## 7 · T20 · Los sellos, antes de medir

| banco | sello |
| --- | --- |
| `examples/ciego-1-v82.json` | el de la ronda 82, sin tocar |
| `examples/ciego-2-v82.json` | idem |
| `examples/emergence-raw-v2.json` | 840 filas, sin tocar |

**No se re-selló nada porque no se tocó ningún banco:** los tres ficheros son los que produjeron el
eje de la ronda 95 y su `sha256` no ha cambiado. El sello se exige antes de **medir un banco nuevo**;
aquí el banco es el mismo y lo que cambia es la estrategia.

## 8 · El presupuesto: 280 declaradas, 0 ejecutadas, y se devuelven (R166)

| fase | qué | declarado | ejecutado |
| --- | --- | ---: | ---: |
| 2 · T21 | línea base tejido vs router | 140 | **0** |
| 2 · T23 | el mecanismo nuevo | 140 | **0** |
| **total de la fase** | | **280** | **0** |

**No se gastaron porque no hacía falta generar nada:** las 840 respuestas estaban en disco desde la
ronda 79 y lo que cambia entre las cinco variantes es **cómo se agregan**, no lo que el modelo
escribe. Es el caso 3 de R166: no era presupuesto, era una decisión, y se escribe como decisión.

**Las 280 vuelven al presupuesto de la ronda** y quedan disponibles para la fase 3.

## 9 · El resumen de los doce tickets

| # | estado | artefacto | qué se hizo | cifra |
| --- | --- | --- | --- | --- |
| **T17** | cerrado | `examples/diagnostico-empate-v96.json` | el diagnóstico del empate | **100 % elige** |
| **T18** | cerrado | `examples/diagnostico-empate-v96.json` | el mecanismo declarado antes | `composicion` |
| **T19** | cerrado | `examples/ablacion-tejido-v96.json` | la ablación definida | `seleccion` |
| **T20** | cerrado | `examples/ciego-1-v82.json` | los sellos, sin tocar | idem ronda 95 |
| **T21** | cerrado | `examples/eje-capacidad-v95.json` | la línea base reproducida | **11-11 exacto** |
| **T22** | cerrado | `scripts/ablacion-tejido-v96.py` | las cinco estrategias medidas | **0 gen** |
| **T23** | cerrado | `examples/ablacion-tejido-v96.json` | el mecanismo sobre las 140 | **0 gen** |
| **T24** | cerrado | `examples/ablacion-tejido-v96.json` | la ablación, en la misma sesión | ventaja **−11 / −7** |
| **T25** | **falsado** | `examples/ablacion-tejido-v96.json` | P2: ganar ≥ 17 de 22 | **11 de 22** |
| **T26** | **falsado** | `examples/ablacion-tejido-v96.json` | P3: tokens ≤ +15 % | **+214,5 %** |
| **T27** | **falsado** | `examples/ablacion-tejido-v96.json` | P4: la ablación nombra la causa | **`composicion`, signo negativo** |
| **T28** | cerrado | `examples/ablacion-tejido-v96.json` | el artefacto publicado | **5 estrategias** |

## 10 · Lo que la fase 2 deja dicho

1. **El eje de capacidad never midió el tejido: midió un router con otra regla de desempate.** El
   100 % de las respuestas de `elegir_del_tejido` son literalmente las de una célula. Eso no
   invalida el 11-11 publicado —es lo que ese instrumento mide— pero sí invalida leerlo como «el
   tejido empata con el router».
2. **Componer no paga, y ahora se sabe por qué:** `union_corroborada` alarga la respuesta y el juez
   lee la última cifra; `fusion_conclusion` lo corrige a medias y aun así pierde, gastando 3,1× los
   tokens.
3. **La tesis (R82) no se refuta: se mide que la implementación no la realiza.** La suma existe (el
   pool tiene las células); el intersticio **no se manifiesta** en la agregación disponible.
4. **La ronda 96 ya puede decir que no puede, y lo dice con tabla.** Es la respuesta que el disparo
   pedía en su segunda mitad: «o que se publique con tabla que no puede».
