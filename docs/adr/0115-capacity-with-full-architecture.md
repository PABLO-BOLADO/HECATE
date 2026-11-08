# ADR 0115 · R86 · El eje de capacidad se mide con la arquitectura completa

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R86 · relacionado con [ADR 0111](0111-superiority-by-construction.md),
  [ADR 0112](0112-cell-bus-in-ingress.md), [ADR 0113](0113-multi-component-judge.md),
  [ADR 0114](0114-pool-two-specialists.md)

## 1 · Por qué la cifra de la ronda 80 no es la medición de la premisa

La ronda 80 publicó **0 solo-tejido / 22 solo-router** con `p = 4,77e-07` y ese número es correcto.
**Lo que no es correcto es leerlo como «el tejido no puede ganar»**, por tres razones que se pueden
enumerar:

| # | la medición de la ronda 80 | la arquitectura que la premisa describe |
| --- | --- | --- |
| 1 | el bus **no está** en el camino HTTP (T54) | la coordinación **es** el camino |
| 2 | el juez **no distingue** acuerdo de corrección | el juez **tiene que distinguirlos** (R84) |
| 3 | el pool tiene **1** `Specialist` | el pool es **variable por naturaleza** y su diversidad es la suma |

Un sistema que **paga** cinco capas y **no las usa** no es el tejido: es un router con sobrecoste.
Medir la premisa con ese sistema y publicar el resultado sería medir el instrumento, no el objeto.

**La cifra no se retira: se reinterpreta.** Sigue en
[`manifestacion-v80.md`](../benchmarks/manifestacion-v80.md) y sigue siendo el nivel
`manifiesta parcial` del eje con cuello `juez`. Lo que cambia es que **no cierra la pregunta**.

## 2 · La decisión

**El eje de capacidad de la ronda 81 se mide después de R83, R84 y R85, y no antes.**

El orden no es una preferencia de estilo; es la condición de validez:

```
R83 → el bus dentro del camino HTTP
  ↓
R84 → el juez que distingue acuerdo de corrección
  ↓
R85 → el pool con dos Specialist de nicho distinto
  ↓
R86 → medir capacidad
```

Medir antes de cualquiera de las tres es medir otra cosa, y la ronda 80 ya demostró cuál: **un
router**.

## 3 · Los tres desenlaces, y todos son un resultado

| desenlace | lectura | qué se publica |
| --- | --- | --- |
| `solo-tejido > 0` con `p < 0,05` | **el eje manifiesta** | la cifra, el `p` y las tareas ganadoras por tipo |
| `solo-tejido = 0` pero `solo-router < 22` | **manifiesta parcial** | la bajada del daño y el cuello que queda |
| `solo-router = 22` todavía | **no manifiesta** | diagnóstico obligatorio: ¿el bus no corre, el pool no aporta o el juez no ve? |

**El tercer caso no autoriza a cerrar la línea.** R82 y R87 prohíben el veredicto `artefacto`. Lo que
obliga es a **nombrar cuál de los tres cuellos queda** y escribir el plan. Es la diferencia entre
«no funciona» —una conclusión— y «no se manifiesta por X» —un diagnóstico con dueño.

## 4 · Cómo se evita el autoengaño

El riesgo evidente de esta ronda es **medir hasta que salga**. Tres defensas, declaradas antes de
medir:

1. **El banco está sellado** antes de la medición (R72), con su `sha256` y la fecha del sello
   anterior a la de la corrida. Los dos bancos ciegos de la ronda 79 no se reutilizan: son de otro
   sistema (R14).
2. **El control negativo va en la misma tabla** y se publica aunque empate. Si barajar los `requires`
   iguala la señal, lo que se mide no es la señal (ADR 0104).
3. **El denominador se declara aquí** (R79): la cobertura se divide por el cómputo **total**, no por
   el de las tareas resueltas. Es la trampa que ya invirtió una conclusión dos veces.

## 5 · Qué NO se hace en esta ronda

- **No se re-mide la tesis del banco de 140** (R58): ese banco ya dio lo que tenía que dar.
- **No se rebaja el umbral de resuelta** (0,70) ni el de capacidad (ninguno: `p < 0,05`).
- **No se declara capacidad global nueva.** La fórmula puede no moverse, y no moverse no es fallar:
  un instrumento mejor no es una capacidad más.
- **No se toca el hardware.** Sigue al 0 %.

## 6 · Lo que este ADR arriesga, dicho en voz alta

Si con el bus cableado, dos `Specialist` y el juez de tres componentes el eje **sigue en 0/22**, la
lectura sería que **el tejido consulta tres células y ninguna aporta lo que la cuarta sabe** — un
problema de **agregación**, no de comunicación ni de premisa. Sería el cuarto cuello, y también
tendría nombre y plan.

Lo que no sería, en ningún caso, es que la premisa sea falsa. Esa discusión la cerró el ADR 0111.
