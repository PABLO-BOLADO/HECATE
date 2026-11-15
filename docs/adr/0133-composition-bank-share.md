# ADR 0133 · R101 · El banco tiene un 29,3 % de tareas de composición, y el umbral no era el problema

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R91, R93, R101
- **Ticket**: T4 de la ronda 84

## 1 · La definición, y su medición

**R101**: una tarea es «de composición» si **ninguna célula sola alcanza `0,60`** y dos células distintas
podrían alcanzarlo entre ellas.

| | valor |
| --- | ---: |
| tareas en los dos bancos ciegos | 140 |
| tareas donde ninguna célula alcanza `0,60` | **41** |
| fracción | **29,3 %** |
| umbral de R101 | **30 %** |
| ¿cumple? | **NO, por 0,7 puntos** |

**El banco está a una tarea de cumplir.** Y hay que decirlo con esas palabras: 41 de 140.

## 2 · Y el umbral no habría cambiado nada

La hipótesis de R101 es: «si el banco no tiene tareas donde la composición ayude, la cobertura no
puede mejorar». **Es verdadera en general, y falsa para este sistema concreto.**

En las 41 tareas difíciles, el reparto de supervivientes es:

| supervivientes | tareas | fracción |
| ---: | ---: | ---: |
| 1 | **35** | **85,4 %** |
| 2 | 6 | 14,6 % |
| 3 | 0 | 0,0 % |

**En el 85,4 % no hay acuerdo, así que el consenso no se dispara.** Llegar al 30 % añadiendo nueve
tareas más de composición no cambiaría ni una: seguirían sin acuerdo y la composición seguiría sin
actuar.

> **Un banco con tareas de composición no basta si el método exige acuerdo para componer.** Ese es el
> hallazgo, y es más útil que el umbral.

## 3 · La regla

**R101 · El banco declara cuántas tareas necesitan composición, y el método declara cuántas alcanza.**

1. **Se publica la fracción de tareas donde ninguna célula sola llega al umbral** —aquí, **29,3 %**—,
   con el umbral de `0,60` escrito antes de medir.
2. **Se publica la fracción de esas tareas que el método alcanza a tocar** —aquí, **14,6 %**—.
3. **Si (2) es menor que (1) a la mitad, el cuello es el método y no el banco**, y se nombra como tal.

**El umbral del 30 % se mantiene.** No se baja a 29 para que la ronda cumpla: una regla que se ajusta
al resultado deja de ser una regla.

## 4 · Lo que este ADR no permite

- **No permite declarar R101 cumplida.** 29,3 % es menor que 30 %.
- **No permite construir 30 tareas nuevas para llegar al umbral** sin declarar que el consenso no las
  alcanzará: sería gastar el presupuesto de la ronda en un número que no mueve ninguna cifra.
- **No permite culpar al banco** de una cobertura que no sube cuando el método no llega al 85 % de lo
  que el banco ya le ofrece.
