# Capacidad y R38 · la cifra que no se mueve, y por qué eso es correcto

> **Reglas:** R11, R38, R86 · [ADR 0117](../adr/0117-release-v81.md) · **Ticket:** T63
>
> **Comando:** `.venv/Scripts/python.exe scripts/check-capacity-delta.py --json`

## 1 · La cifra

```json
{
  "capacidad_vigente": 74.41,
  "capacidad_con_umbrales_base": 67.5,
  "linea_base": 64.74,
  "linea_base_de": "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)",
  "delta_sistema": 2.76,
  "delta_definicion": 6.91,
  "minimo": 2.0,
  "cumple": true
}
```

**74,41 %, idéntica a `v4.3.0`.** Y **+2,76 contra `v4.1.0` ≥ +2,00: R38 cumple.**

## 2 · Por qué no se mueve, y por qué eso no es un fallo

La ronda 81 **no añadió una capacidad**. Cableó el bus, cambió el juez y reveló un segundo
`Specialist`. Las tres cosas son **ingeniería de medición y de coordinación**, y ninguna de las tres es
una tarea más que el sistema resuelva con el juez de la fórmula.

> **Un instrumento mejor no es una capacidad más.**

Si la cifra hubiera subido al cambiar de juez, eso sería **una bajada de exigencia disfrazada de
mejora**: el juez nuevo puntúa distinto, y sumar ese cambio al porcentaje sería cambiar la vara y
apuntarse el resultado. La cifra se calcula con la misma fórmula y los mismos umbrales que en `v4.3.0`,
y por eso da lo mismo.

## 3 · Contra qué se mide R38

R38 compara **contra el release de referencia (`v4.1.0`), no contra la ronda anterior.** Por eso el
release no depende de que la fórmula suba en esta ronda: depende de que el sistema siga estando 2,76
puntos por encima de la línea base con los mismos umbrales. Y sigue estándolo.

**Publicar la bajada si la hubiera (R11).** No la hay, y la ausencia también se publica: una cifra que
no se mueve es un dato, no un silencio.

## 4 · Lo que sí se movió, en los ejes

| | `v4.3.0` | `v4.4.0` |
| --- | ---: | ---: |
| solo-tejido / solo-router | 0 / 22 | **4 / 12** |
| `p` | 4,77e-07 **en contra** | 0,0768 |
| cobertura contra el router | 7,87× | **1,04×** |
| `Specialist` | 1 | **2** |
| capas en el camino | 0 de 5 | **3 de 5** |

**Los cuatro ejes miden cuánto de la superioridad se manifiesta; la capacidad mide cuántas tareas
resuelve el sistema.** Son preguntas distintas y esta ronda movió la primera sin tocar la segunda. Las
dos cifras viajan juntas en [`manifestacion-v81.md`](../benchmarks/manifestacion-v81.md) (R87).

## 5 · Lo que este documento **no** dice

- **No dice que la ronda no haya servido.** El eje de capacidad pasó de una pérdida significativa a una
  diferencia no significativa, y la cobertura de 7,87× a 1,04×.
- **No dice que el 74,41 % sea el techo.** Dice que esta ronda no lo movió.
- **No sugiere tocar los umbrales para moverlo.** Eso sería exactamente lo que R46 prohíbe.
