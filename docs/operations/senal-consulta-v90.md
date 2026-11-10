# La señal que dispara la segunda consulta (v90 · T41)

> **Artefacto de T41.** La consulta adaptativa necesita una señal que se pueda mirar **antes** de
> decidir, con lo que ya se sabe. Aquí se elige una, se dice por qué esa y no otra, y se mide su
> barrido completo antes de fijar el umbral. La elección se escribe **antes** de mirar el resultado
> de la política (R12).

## 1 · El requisito que descarta casi todo

La señal tiene que estar disponible **cuando hay que decidir**. Eso deja fuera, por definición:

- la **referencia** de la tarea: en un sistema real no se tiene, y usarla convertiría la política en
  un oráculo;
- la respuesta de las células que **todavía no se han consultado**: la decisión de consultarlas
  precede a tenerlas;
- la nota del **juez**: llega después de la respuesta, y además el A/B de esta misma ronda midió que
  no distingue una respuesta buena de una mala (κ = 0,0149).

Quedan dos candidatas, y se midieron las dos.

## 2 · Candidata A: el acuerdo entre las dos primeras células

La señal más barata y la más natural: consultar la primera; si la segunda **coincide**, parar.

**No sirve, y el motivo es aritmético:** las dos primeras células del ranking se ponen de acuerdo en
**8 de 140** tareas. La señal vale «discrepan» en **el 94 %** de los casos. Una señal que casi nunca
cambia no reparte nada: no distingue una tarea fácil de una difícil, y el umbral que se elija sobre
ella da lo mismo.

## 3 · Candidata B: la confianza declarada por la primera célula

La célula declara una confianza sobre su propia respuesta. Está disponible antes de decidir, no
necesita la referencia, y es lo que ya se usa en otras partes del sistema.

**Cuidado con lo que mide.** El A/B de esta ronda mostró que el juez **no** distingue (κ 0,0149,
acuerdo 32/140). La confianza declarada no es una probabilidad de acierto calibrada y aquí **no se
usa como tal**: se usa como **disparador de gasto** — «¿merece la pena preguntar a otra?»—, no como
estimación de corrección.

## 4 · El barrido, con su resolución declarada

Se barre el umbral de 0,50 a 1,00 en pasos de **0,01** (esa es la resolución, R126), sobre los dos
bancos ciegos de T48 y sobre el total.

| umbral | resueltas | tokens |
| ---: | ---: | ---: |
| 0,80 | 61 | 7 348 |
| 0,85 | 63 | 7 869 |
| 0,86 | 63 | 7 906 |
| **0,87** | **64** | **7 990** |
| 0,88 | 63 | 8 054 |
| 0,90 | 63 | 8 200 |
| 1,00 | 63 | 8 615 |

El máximo del total está en **0,87**, y está **solo**: en 0,86 y en 0,88 se resuelven 63. Es un
punto, no una meseta.

## 5 · Por qué el umbral es 0,87 y no otro

No se eligió por ser el máximo del total —eso sería elegir el umbral con el resultado delante—. Se
eligió por ser **el único umbral que es máximo en los dos bancos ciegos a la vez**:

| banco | tareas | umbrales máximos |
| --- | ---: | --- |
| A | 65 | 0,87 – 1,00 |
| B | 75 | 0,85 – 0,87 |
| **intersección** | | **0,87** |

La intersección tiene un solo elemento. Si hubiera estado vacía, el artefacto lo declararía
(`identificado: false`) y el umbral sería una elección declarada, no una medida. **No se fabricó un
intervalo.**

## 6 · Lo que esta señal no hace

- **No se adapta a la dificultad de la tarea.** Solo mira la confianza de la primera célula.
- **No sirve con una sola célula en el pool.** Con `k = 1` no hay segunda consulta que disparar.
- **No es calibración.** El umbral 0,87 es un punto de barrido, no una probabilidad: que la confianza
  valga 0,90 no significa que acierte el 90 % de las veces.

## 7 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py
```

El barrido completo de los tres conjuntos queda en `examples/consulta-adaptativa-v90.json`, en
`senal.barrido_a`, `senal.barrido_b` y `senal.barrido_total`.
