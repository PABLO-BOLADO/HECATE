# El banco ciego 1 · no existe todavía, y por eso el eje 1 no puede declarar `manifiesta`

> **Estado:** **no construido**. Este documento no mide nada: declara qué falta, por qué falta y qué
> habría que hacer para tenerlo.
>
> Regla: **R91** ([ADR 0121](../../adr/0121-blind-banks-v82.md)).

## 1 · Lo que se pide

Un banco de **80 tareas**, de **fuente distinta** al banco 2, **sellado con `sha256` antes de medir**.

## 2 · Lo que hay hoy

| | |
| --- | --- |
| banco | `examples/judge-tasks.json` |
| tareas | **140** |
| sellado | **no** |
| fuente | la misma que los siete bancos anteriores |
| relación con los otros bancos | **superconjunto** |

Los siete bancos del proyecto eran superconjuntos unos de otros (`40 ⊆ 61 ⊆ 76`, `49 ⊆ 68`). No había
ni una réplica independiente, y «confirmar» era confirmar lo ya confirmado.

## 3 · Por qué eso **no** invalida la cifra de 4 de 16

Es importante separar dos cosas:

- **La cifra es válida como medida.** 4 tareas gana el tejido que el router no, sobre 140, con
  `p = 0,0768`. Eso está medido y se sostiene.
- **La cifra no puede declararse `manifiesta`.** R91 exige un banco sellado para el nivel
  `manifiesta`, y este banco se construyó conociendo el resultado.

Es exactamente la distinción de R82: el nivel no es un juicio sobre el número, es un juicio sobre
**cuánto se puede afirmar con él**.

## 4 · Cómo se construiría

1. **Fuente distinta** al banco del `judge-tasks.json`: otro generador, otro dominio, otras
   instrucciones. No una copia con tareas nuevas del mismo tipo.
2. **80 tareas** seleccionadas **antes** de mirar ningún resultado.
3. **`sha256` del fichero completo**, escrito en `examples/ciego-1-v82.json` como `sello`.
4. El script de medición **se niega a correr** si el `sha256` del banco no cuadra con el sello.
5. La medición **cita el sello** en su artefacto. Si cita otro, se midió otro banco.
6. Solo entonces se mira qué da.

## 5 · Por qué este documento existe aunque no haya banco

Porque el silencio es lo que permitió que la ronda 81 cerrara diciendo «cerrado» con 23 documentos
sin escribir. **Un artefacto que falta y que nadie nombra es un hueco que parece cumplido.**

`check-rules.py --solo-bancos-ciegos` **falla** mientras este banco no exista. Ese rojo es el estado
correcto del proyecto: no hay banco ciego, y no se puede declarar `manifiesta`.

## 6 · Cómo se comprobará el día que exista

```bash
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
jq '.sello, .fuente, .tareas' examples/ciego-1-v82.json
sha256sum examples/judge-tasks-ciego-1.json   # debe coincidir con .sello
```
