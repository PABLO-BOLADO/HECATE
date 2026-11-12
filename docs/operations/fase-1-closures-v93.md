# Cierre de la fase 1 · ronda 93

- **Ronda:** 93 · **Fecha:** 2026-11-19 · **Fase:** 1 · **Tickets:** T10–T17
- **Regla:** R154 · **ADR:** [0199](../adr/0199-contract-three-params.md)

## 1 · Qué se cierra

Caracterizar el contrato de generación **que la ronda 92 tenía**, sin cambiarlo todavía. La fase no mide
nada: lee el código y cuenta lo que ya estaba en el árbol. Coste en generaciones: **0**.

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T10** | cerrado | [contrato-generacion-v93.json](../../examples/contrato-generacion-v93.json) | qué declara el contrato de la ronda 92 y qué deja fuera |
| **T11** | cerrado | [contrato-generacion-v93.json](../../examples/contrato-generacion-v93.json) | el tope de la ronda 92, leído del volcado y del código |
| **T12** | cerrado | [truncamiento-v93.md](truncamiento-v93.md) | `finish_reason` no está en el volcado: el corte era invisible |
| **T13** | cerrado | [build-contrato-v93.py](../../scripts/build-contrato-v93.py) | el contrato con los tres parámetros y su `sha256_conjunto` |
| **T14** | cerrado | [contrato-generacion-v93.json](../../examples/contrato-generacion-v93.json) | la plantilla como tercer parámetro |
| **T15** | cerrado | [contrato-generacion-v93.json](../../examples/contrato-generacion-v93.json) | el tope nuevo y su justificación |
| **T16** | cerrado | [cuenta-truncadas-v93.py](../../scripts/cuenta-truncadas-v93.py) | el corte se cuenta, no se estima |
| **T17** | cerrado | [contrato-generacion-v93.json](../../examples/contrato-generacion-v93.json) | el artefacto con su huella reproducible |

## 2 · Los tres parámetros, con lo que había

| parámetro | valor en la ronda 92 | dónde vivía | ¿tenía huella? |
| --- | --- | --- | --- |
| **instrucción** | «Responde de forma breve y directa.» (34 B) | `examples/instruccion-sistema.txt` | **sí**, `ee21afed…` |
| **`max_tokens`** | **96** en el banco · **64** por omisión en el producto · **512** de techo | `measure-banco-v92.py:72` · `ingress.rs:298` · `ingress.rs:301` | **no** |
| **plantilla** | completion crudo (sin plantilla de chat) | `measure-banco-v92.py:275` | **no** |

## 3 · El hallazgo que no estaba en el guion

El producto entrega **64 tokens** por omisión (`DEFAULT_MAX_TOKENS`), **menos** que los 96 con los que
se midió. Es decir: el operador que no pasa el tope trunca **más** que la cifra publicada. Lo que la
ronda 92 midió como el sistema ya era, en el camino por omisión, un sistema que corta antes.

No se cambia el valor por omisión en esta fase —eso es una decisión de producto con su propio ADR— pero
queda declarado aquí y en el contrato, porque un número que se publica sobre un tope que el producto no
usa es el mismo defecto que la instrucción divergente de la ronda 92, un piso más abajo.

## 4 · El recuento, a coste cero

`examples/calidad-banco-v92.json` guarda los tokens de las **280** generaciones de la ronda 92.
`tokens >= max_tokens` es el corte, y es una señal **binaria**:

| brazo | n | truncadas | % | media | ¿comparable? |
| --- | ---: | ---: | ---: | ---: | --- |
| `con_instruccion` | 140 | 13 | **9,29 %** | 28,60 | sí |
| `sin_instruccion` | 140 | **139** | **99,29 %** | 95,97 | **no** |

La media del brazo sin instrucción (**95,97**) **es el tope**. No escribió menos porque fuera conciso:
escribió todo lo que le dejaron y se quedó a medias. El «ahorro de 67,37 tokens» del trade de la ronda
92 es el tamaño del **recorte**.

Con el umbral del 20 % del ADR 0199, ese brazo queda `no_comparable` y el trade no se puede re-emitir
tal cual: o se hace sobre la intersección, o se hace con un tope que no corte. Eso es la fase 3.

## 5 · El contrato nuevo

`examples/contrato-generacion-v93.json` declara los tres y sella los tres juntos:

| campo | valor |
| --- | --- |
| `instruccion` | la del sitio único, con `sha256_instruccion` y sus bytes |
| `max_tokens` | **256** (antes 96) |
| `plantilla` | `completion-crudo`, con su justificación escrita |
| `sha256_conjunto` | `cee0a9b10a94…`, sobre los tres canónicos |
| `truncamiento_de_la_ronda_92` | el recuento de arriba, con su `n` y su `comparable` |

El tope no es un número redondo elegido por comodidad: es **2,67 ×** el que truncó el 99,29 % de un
brazo, y la fase 3 lo puede desmentir midiendo. Si sigue truncando, se sube con el recuento delante.

## 6 · Lo que el binario no dice

`finish_reason` aparece **0 veces** en `crates/core/hecate-node/src/ingress.rs`. El binario no publica
por qué paró, y el arnés solo leía `respuesta["text"]`. El corte era invisible en **los dos extremos**
del cable. Añadirlo al binario cambia el contrato de la respuesta y merece su propio ADR; no se hace
aquí, y queda declarado.

## 7 · Presupuesto ejecutado

**0 de 419.** Toda la fase lee del árbol: código, volcados y documentos. Ni una generación.

## 8 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/build-contrato-v93.py
.venv/Scripts/python.exe scripts/cuenta-truncadas-v93.py
.venv/Scripts/python.exe scripts/check-fase.py 1
.venv/Scripts/python.exe scripts/check-rules.py --solo-contrato-tres-parametros
```
