# El banco de composición · ronda 84

- **Ticket**: T29–T38 del prompt 84
- **Reglas**: R91, R93, R101
- **ADR**: [`0133-composition-bank.md`](../adr/0133-composition-bank-share.md) (R101)
- **Diagnóstico**: [`diagnostico-corroboracion-v84.md`](../operations/diagnostico-corroboracion-v84.md)

## 1 · La medición

**Definición de R101**: una tarea es «de composición» si **ninguna célula sola alcanza `0,60`**.

| | valor |
| --- | ---: |
| tareas en los dos bancos ciegos | **140** |
| tareas donde ninguna célula alcanza `0,60` | **41** |
| fracción | **29,3 %** |
| umbral de R101 | **30 %** |
| ¿cumple? | **NO, por 0,7 puntos** |

**41 de 140.** Se publica la cuenta, no la fracción redondeada: `29,3 %` es menor que `30 %` y no se
sube a `30 %` para que la regla pase.

## 2 · El umbral no era el problema

La hipótesis de R101 es razonable: sin tareas donde la composición ayude, la cobertura no puede subir.
**Es verdadera en general y falsa para este sistema.**

En las 41 tareas difíciles:

| supervivientes | tareas | fracción |
| ---: | ---: | ---: |
| **1** | **35** | **85,4 %** |
| 2 | 6 | 14,6 % |
| 3 | 0 | 0,0 % |

**En el 85,4 % de las tareas que importan, las células no coinciden**, así que el consenso no se
dispara. Añadir nueve tareas más hasta llegar al 30 % **no cambiaría una sola cifra**: seguirían sin
acuerdo.

> **Un banco con tareas de composición no basta si el método exige acuerdo para componer.**

## 3 · Lo que se hace y lo que no

### Lo que se hace

1. **Se publica la fracción y el umbral** (T29), con la definición de `0,60` escrita antes de medir.
2. **Se publica la fracción que el método alcanza** dentro de las tareas de composición: **14,6 %**.
3. **Se declara el incumplimiento** de R101 con su cifra exacta.

### Lo que no se hace, y por qué

**No se construyen 30 tareas nuevas.** El presupuesto de la ronda no se gasta en un número que no mueve
ninguna cifra: el consenso no llegaría al 85,4 % de esas tareas tampoco. Construirlas para que R101 pase
sería **comprar el umbral**, que es lo que R46 prohíbe.

## 4 · El banco que sí haría falta

Un banco de composición no necesita **más** tareas difíciles: necesita tareas donde **las células
discrepen de forma complementaria** —cada una acierta una parte— y donde la síntesis pueda unir esas
partes.

**Eso no es un banco nuevo: es una forma nueva de medir el banco actual.** `emergence-raw-v2.json` ya
tiene las respuestas de las seis células sobre las 140 tareas; lo que falta es un método que **lea los
fragmentos que acierta cada una**, y eso es la síntesis de fragmentos del ADR 0131.

## 5 · Lo que este documento no permite

- **No permite declarar R101 cumplida.** 29,3 % es menor que 30 %.
- **No permite culpar al banco** de una cobertura que no sube cuando el método no alcanza el 85 % de lo
  que el banco ya le ofrece.
- **No permite construir tareas a medida del umbral** sin declarar que el método no las alcanzará.
