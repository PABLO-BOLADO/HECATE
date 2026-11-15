# ADR 0131 · R99 · La corroboración ya distingue; lo que falla es cuándo se dispara

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R75, R93, R97, R99
- **Corrige la premisa de**: el enunciado de la ronda 84
- **Ticket**: T2 de la ronda 84

## 1 · La afirmación que se corrige

La ronda 84 abrió con este diagnóstico:

> «Componer sube el eje con los mismos 41 aciertos y los mismos 7 461 tokens. […] **corrobora el error
> igual que el acierto.** […] **La síntesis amplifica la varianza, no la señal.**»

**La primera mitad es cierta: la cobertura no sube.** La segunda **no se sostiene al medirla**.

## 2 · La medición

`consenso_numerico` sobre las 140 tareas de los dos bancos ciegos, partidas por dificultad —«difícil» =
ninguna célula sola alcanza `0,60`, la definición de R101—:

| grupo | tareas | componen | de las que componen, aciertan |
| --- | ---: | ---: | ---: |
| difíciles | 41 | **6 (14,6 %)** | **0 (0,0 %)** |
| fáciles | 99 | 38 (38,4 %) | **33 (86,8 %)** |
| **total** | **140** | **44** | **33 → 75,0 %** |

**Cuando la composición se dispara, acierta el 75 %.** No corrobora el error igual que el acierto: lo
corrobora **una de cada cuatro veces**.

## 3 · El defecto real, con su aritmética

$$\text{compone} \iff \exists\, \text{clase} \ge 2 \quad\Longrightarrow\quad \text{tarea fácil}$$

**El consenso exige acuerdo, y el acuerdo correlaciona con la facilidad.** En las tareas difíciles el
reparto es:

| supervivientes | tareas difíciles | fracción |
| ---: | ---: | ---: |
| 1 | **35** | **85,4 %** |
| 2 | 6 | 14,6 % |
| 3 | 0 | 0,0 % |

**En el 85,4 % de las tareas que importan la composición no llega a ejecutarse.** No compone mal: **no
llega**. Es un sesgo de selección estructural, no un defecto de la ponderación ni del juez.

## 4 · La regla, con la forma que se adopta

**R99 · Una agregación no puede exigir acuerdo para actuar donde el desacuerdo es la señal.**

La regla obliga a tres cosas, y sólo una es la que el enunciado pedía:

1. **La agregación declara su sesgo de selección**: qué fracción de las tareas difíciles alcanza a
   tocar. **Si es menor que la fracción de las fáciles, hay sesgo y se publica con las dos cifras.**
2. **La verificación factual** ya existe y se mide por tipo (R100); no se re-implementa.
3. **La ponderación por confianza** sólo se adopta **si mueve el acierto en alguna franja**. Medido:
   baja `+0`, media `+1`, alta `−1` tareas sobre 140 — **no se adopta**, y se publica que no mueve.

**Lo que R99 prohíbe**: publicar una subida del eje de coherencia como si fuera una mejora de la
cobertura cuando la composición sólo actúa en el 14,6 % de las tareas donde hace falta.

## 5 · La palanca que sí puede mover la cobertura

**Síntesis de fragmentos**: no votar la respuesta entera, sino combinar los trozos en que cada célula
acierta. Actúa donde **no hay acuerdo**, que es exactamente donde el consenso no llega.

Queda declarada como `propuesta_con_ADR` con su coste (M, 14–18 h) y su condición de desbloqueo:
`solo_tejido > solo_router` en el banco 1 con `p < 0,05`. **No se implementa en esta ronda** porque
requiere una generación de síntesis por tarea y el presupuesto de la ronda se agota en la medición.

## 6 · Lo que este ADR no permite

- **No permite borrar la cifra del 75 %.** Es la que corrige el diagnóstico y queda publicada.
- **No permite llamar «amplifica la varianza» a un método que acierta el 75 % de las veces que actúa.**
- **No permite adoptar la ponderación por confianza** sin enseñar la franja en la que mejora. No hay
  ninguna.
