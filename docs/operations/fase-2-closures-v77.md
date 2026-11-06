# Cierre de la fase 2 · la banda 0,70, atacada por causa

- **Tickets:** T15 a T21. **Estado: 6 cerrados, 1 sustituido.**
- **La cifra que decide:** holgura mediana **−0,1619**; componer resta en **51 de 61** tareas; y
  **P1 falsada**.

## 1 · Los siete tickets

| ticket | qué se hizo | artefacto | veredicto |
| --- | --- | --- | --- |
| **T15** | H1 · ¿el banco es componible a 0,70? | `banda-070-causa-v77.md` §1 | **cerrado** — parcialmente cierta |
| **T16** | H2 · ¿el pool alcanza 0,70? | `banda-070-causa-v77.md` §2 | **cerrado** — **falsa** |
| **T17** | H3 · ¿la coordinación compone? | `banda-070-causa-v77.md` §3 | **cerrado** — **cierta, es la causa** |
| **T18** | decisión: ¿es alcanzable? | `banda-070-causa-v77.md` §6 | **cerrado** — alcanzable, con la política actual no |
| **T19** | implementar la mejora | `banda-070-causa-v77.md` §5.1 | **cerrado** — P1 ejecutada y **falsada** |
| **T20** | renegociar con ADR si no es alcanzable | — | **no procede**: no está en cero, no toca renegociar |
| **T21** | consolidación | este documento | **cerrado** |

**T20 se cierra sin ADR** porque su condición —«si no es alcanzable»— **no se cumple**: el tejido
alcanza 0,7493 en una tarea y hay **30 de 122 pasos** con la mejor célula por encima de 0,70. El
umbral es alcanzable; lo que no funciona es la política de composición. **Renegociar el umbral aquí
sería bajar el listón para tapar un cuello identificado**, que es lo que la R46 prohíbe.

## 2 · Las tres hipótesis, con su resultado

| hipótesis | predicción del ADR 0088 | resultado medido | veredicto |
| --- | --- | --- | --- |
| **H1** banco no componible a 0,70 | ≥ 2 de 5 a 0,70 | **1 de 61**; 6 en [0,60, 0,70); máximo 0,7493 | parcialmente cierta |
| **H2** pool no alcanza | ninguna célula a 0,60 | **30 de 122 pasos** ≥ 0,70; máximo **1,0000** | **falsa** |
| **H3** coordinación no compone | el pool llega y el tejido no | resta en **51 de 61**; mediana **−0,1619** | **cierta** |

**El orden barato-primero del ADR 0088 se justificó solo:** H2 costó una consulta a un JSON ya
existente y **falsó la hipótesis más pesimista** —la que habría cerrado la ronda diciendo «no hay
material»—. Si se hubiera empezado por H3, se habría atribuido el fallo a la coordinación sin saber
que el pool sí tenía material.

## 3 · P1, ejecutada y falsada — la parte que más importa

**El razonamiento:** las respuestas miden **8,72×** más que las referencias (mediana 72 caracteres
frente a 15). Si el relleno diluye la señal, truncar debería mejorar.

**La medición, sobre el mismo banco de 61:**

| | sin truncar | **truncado a 40** |
| --- | --- | --- |
| tejido resuelve | **7 de 61** | 1 de 59 |
| score híbrido | **0,4590** | 0,4000 |
| score multipotencial | 0,4190 | 0,3586 |

**Truncar empeora.** La diferencia entre híbrido y multipotencial se mantiene (+0,0400 → +0,0414),
lo que dice que **la ventaja no viene de la longitud**.

**La lección, que es la de la ronda:** una explicación **plausible del mecanismo** no es una
medición. La de P1 lo era —y era falsa—. Se ejecutó por ser la más barata; costó una corrida de 8
minutos y evitó que la ronda 78 empezara por ahí.

## 4 · Lo que la fase 2 deja medido

1. **La causa está identificada:** la política de concatenación resta en el 84 % de las tareas.
2. **El pool no es el cuello:** tiene material de 0,70 en 30 pasos y de 1,00 de máximo.
3. **El banco no está en cero estructural:** una tarea supera 0,70.
4. **La explicación del relleno es falsa**, con la cifra delante.
5. **La banda 0,70 no se renegocia**: no lleva dos rondas en cero (la 76 dio 0 de 40 y esta 1 de 61).

## 5 · Gate de la fase

| condición | ¿se cumple? |
| --- | --- |
| las tres hipótesis tienen umbral escrito antes de medir | **sí** (ADR 0088 §2) |
| se ejecutó la más barata primero | **sí** (H1, luego H2, luego H3) |
| cada hipótesis tiene resultado | **sí** |
| la causa está identificada o hay propuesta con ADR | **sí**, identificada |
| no se re-midió igual | **sí**: bancos y política distintos, con causa declarada |
