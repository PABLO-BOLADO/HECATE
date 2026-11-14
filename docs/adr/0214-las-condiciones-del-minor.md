# ADR 0214 · Las condiciones de los dos ítems del minor, y por qué ninguna se puede medir aún

- **Estado:** Aceptado
- **Fecha:** 2026-11-13
- **Ronda:** 95 · fase 7 (T70–T72, T76)
- **Regla que gobierna:** [R162](0040-non-negotiable-rules.md) · la condición de un ítem se escribe
  con la **fila de 4 de 4 de una rampa ejecutada**, no con el margen que hace falta
- **Reabre:** el §4 de [`techo-v94.md`](../operations/techo-v94.md), que nombró
  `tokens_por_tarea` y `calidad_del_banco` para el minor **sin abrir sus artefactos**

## 1 · El hallazgo, sin adornos

La ronda 94 nombró dos ítems del minor. Al abrirlos en esta ronda:

| ítem | peso | estado | margen | **`fuente_retirada`** | motivo |
| --- | ---: | ---: | ---: | :---: | --- |
| `tokens_por_tarea` | 0,03 | 0,3803 | **1,8590** | **sí** | el artefacto dice «NO repetida»: otro pool, otra política y otro juez (ADR 0097) |
| `calidad_del_banco` | 0,04 | 0,5082 | **1,9672** | **sí** | el juez vigente tiene tres componentes y este mide coseno, que es acuerdo y no corrección (R84/R96) |
| | | **suma** | **3,8262** | | |

**Faltan 1,65 puntos para 70,92 y los dos suman 3,8262.** La aritmética dice que llegarían.

**Y la aritmética no basta.** `fuente_retirada: true` significa que **el margen existe en la fórmula
pero no en el instrumento**: el número sale de un artefacto cuya fuente ya estaba retirada cuando la
ronda 94 lo nombró.

> **Nombrar un ítem para el minor sin abrir su artefacto es la deuda del traspaso.** No es un error
> de cálculo —el margen está bien calculado— es no haber mirado si el instrumento que lo produce
> sigue vivo.

## 2 · La decisión

**Las tres condiciones se publican `propuesta_con_ADR`, con el comando literal que las mediría.** No
se escriben como si estuvieran medidas, porque **R162 existe precisamente para impedir eso**: una
condición escrita con el margen es una condición que dice lo que hace falta, no lo que se ha medido.

| ítem | condición propuesta | estado | comando literal |
| --- | --- | --- | --- |
| `tokens_por_tarea` | `0,3803 → 0,9303` | **`propuesta_con_ADR`** | `scripts/rampa-minor-v96.py --item tokens_por_tarea` |
| `calidad_del_banco` | `0,5082 → 0,9207` | **`propuesta_con_ADR`** | `scripts/rampa-minor-v96.py --item calidad_del_banco` |
| `calibracion` | cota **0,8 puntos** | **`propuesta_con_ADR`** | `scripts/rampa-calibracion-v96.py` |

**Los números de la columna «condición propuesta» son aritmética y se declaran como aritmética:**

$$\Delta_{\text{estado}} = \frac{1{,}65}{\text{peso} \times 100} \qquad
\text{tokens}: \frac{1{,}65}{3} = 0{,}55 \qquad
\text{calidad}: \frac{1{,}65}{4} = 0{,}4125$$

No son una rampa. **No se cobran.**

## 3 · El hueco de la calibración, con su cota

| qué | valor |
| --- | ---: |
| peso | 0,04 |
| estado | 0,6701 |
| margen | 1,3196 |
| **cota del término ausente** | **0,2** |
| **cota en puntos** | **0,8** |

El componente `calibracion` del juez llega `None` y su 20 % se reparte 0,5/0,5 entre `correccion` y
`razonamiento`. **La nota efectiva es `(c + r) / 2`, no la del juez.**

$$\text{cota} = 0{,}2 \times 0{,}04 \times 100 = 0{,}8 \text{ puntos}$$

**Por qué es una cota y no un número:** la cota es el **máximo** que puede mover el término ausente
(si su valor medido fuera 1,0 y el repartido 0,0). **Sin medirla no se sabe el signo del error.**
Publicar «0,8» como si fuera el error medido sería rellenar el hueco con un número (R124).

## 4 · Lo que sí puede solo, y no está bloqueado por hardware

| ítem | margen | estado hoy | estado que necesitaría para +1,65 |
| --- | ---: | ---: | ---: |
| `capacidad_solo_tejido` | **3,0000** | 0,5000 | **0,7750** |
| `tareas_compuestas_resueltas` | **3,9836** | 0,0041 | **0,4166** |

El segundo es el que la ronda 94 nombró como «la palanca del minor» y **R10 no aplica: no está
bloqueado por hardware**. Su condición exige una rampa ejecutada, exactamente igual que las otras
dos, y por eso queda también `propuesta_con_ADR`.

**El primero sí se movió esta ronda**, y es lo único que movió la cifra: `0,3750 → 0,5000` al medirlo
sobre las 140 tareas del banco entero
([ADR 0213](0213-el-eje-se-cobra-con-el-banco-entero.md)).

## 5 · Lo que este ADR NO decide

- **No decide que el minor se alcance con estos ítems.** Al contrario: **declara que no se puede**
  con los dos nombrados, porque su fuente está retirada y cobrarlos exigiría volver a medirlos.
- **No mueve el objetivo de 70,92.** Se queda donde R38 lo puso; lo que se mueve es el camino.
- **No cierra los tickets como `cerrado` sin condición.** Se cierran `cerrado` con la condición en
  `propuesta_con_ADR`, que es el estado legal de R51 y de R124 para lo que exige una medición que no
  se ha hecho.

## 6 · Lo que el prompt 96 tiene que hacer, con nombre y comando

1. **Medir `tokens_por_tarea` con el juez vigente** y publicar su `fuente_retirada: false`. Hoy ese
   ítem vale 1,8590 de margen y **no está disponible**.
2. **Medir `calidad_del_banco` con los tres componentes**, incluida la calibración, y comprobar si su
   nota sube o baja. Hoy vale 1,9672 de margen y **no está disponible**.
3. **Ejecutar la rampa de `tareas_compuestas_resueltas`**, que es la única de las tres que no está
   bloqueada por nada externo y que la ronda 94 ya nombró.

**Los tres comandos están escritos arriba.** Un ADR que dice «hay que medir» sin decir con qué
comando es una intención, no una propuesta (R124).

## 7 · Lo que deja dicho

1. **Un margen no dice si el ítem existe.** El margen se calcula con el peso y el estado; el estado
   sale de un artefacto, y un artefacto puede tener la fuente retirada. **Abrirlo.**
2. **R162 no es burocracia: es la diferencia entre una condición y un deseo.** Escribir
   `0,3803 → 0,9303` como condición medida habría convertido una división en una promesa.
3. **Una cota se publica con la palabra cota.** El hueco de la calibración mueve como máximo 0,8
   puntos y no se sabe en qué dirección; decir «0,8» a secas sería el `entra_en_la_formula` de la
   ronda 87 otra vez.
