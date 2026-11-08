# ADR 0120 · R90 · R38 se mide contra el release donde la capacidad cambió

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R90 · reformula R38 · relacionado con [ADR 0118](0118-capacity-4-axes.md),
  [ADR 0123](0123-release-v82.md)

## 1 · El hueco

El prompt 81 pedía, literalmente: «Capacidad vs `v4.3.0` ≥ +2,00 o `v4.2.2`».

La ronda 81 publicó **+2,76 contra `v4.1.0`** y lo dio por cumplido. Esa es la regla del repositorio
—R38 compara contra la línea base del release— **y no es lo que el prompt pedía**. La cifra real
contra `v4.3.0` fue **+0,00**.

> **Un release que se apoya en una comparación distinta de la pedida no cumple la regla, aunque la
> comparación sea cierta.**

## 2 · La decisión

**La capacidad se mide contra el release anterior donde la capacidad cambió +2 o más.**

| situación | qué se hace |
| --- | --- |
| el release anterior cambió la capacidad ≥ +2 | se compara contra él |
| el release anterior no la cambió | se busca hacia atrás el último que sí |
| en las **últimas 3 rondas** no ha cambiado +2 | **se declara que el release no cumple R38** y se emite como `.1` |

Y una condición adicional que es la que de verdad importa: **si la fórmula cambia, las dos cifras no
son comparables**. Se mide el sistema nuevo con la fórmula nueva, y el delta se calcula **contra el
mismo sistema recalculado con la fórmula nueva** — o se declara que no hay delta comparable.

## 3 · Por qué esto no es una forma de escapar

Reformular R38 podría parecer una manera de saltarse el +2.00. **Se lee al revés**: R90 lo hace
**más** exigente, porque

- prohíbe apoyarse en una comparación no pedida (lo que pasó en la ronda 81);
- obliga a publicar el delta **contra el release que el prompt nombra**;
- y si no hay delta posible, exige **bajar la versión** a `.1` en vez de subirla.

Un release `.1` dice «esto es un arreglo, no una capacidad nueva». Es exactamente lo que hay.

## 4 · Aplicación al release de esta ronda

| | capacidad |
| --- | ---: |
| `v4.3.0` con fórmula de 22 ítems | 74,41 % |
| esta ronda con fórmula de 25 ítems | **70,38 %** |
| delta contra `v4.3.0` con la misma fórmula | **−4,03** |
| umbral de R38 | **+2,00** |
| **resultado** | **no cumple** |

**→ `v4.3.1`.** No `v4.4.0`.

Y hay una lectura que conviene dejar escrita: **la capacidad baja porque el instrumento es más
honesto**, no porque el sistema empeore. Pero R38 no pregunta por qué baja: pregunta si subió, y no
subió. Inventar una interpretación que la salve sería R46 —renegociar el umbral— con otro nombre.

## 5 · La tabla obligatoria

`docs/operations/capacity-delta-v82.md` publica:

```
release | capacidad | fórmula | Δ vs release anterior | ¿es el release de cambio?
```

Con una fila por release desde `v4.1.0`, para que se vea de un vistazo **cuándo** cambió la capacidad
y **con qué fórmula**. Sin la columna de la fórmula, las cifras de releases distintos se compararían
como si fueran la misma vara.

## 6 · Lo que este ADR no permite

- **No permite comparar cifras de fórmulas distintas** y llamarlo delta.
- **No permite elegir el release de comparación después de ver el número.** Se elige por la regla,
  que está aquí escrita antes.
- **No permite publicar un `.0`** cuando la capacidad no subió +2. El `.0` significa «capacidad
  nueva»; si no la hay, no se usa.
