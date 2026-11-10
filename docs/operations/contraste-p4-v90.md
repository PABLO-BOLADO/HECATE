# Contraste de P4: se cumple, y no mueve la cifra (v90 · T45)

> **Artefacto de T45.** P4 se escribió en el baseline de la ronda, antes de medir nada
> (`docs/operations/prompt90-baseline.md`, §4). Aquí se contrasta tal y como se escribió, y se dice
> **qué no prueba**.

## 1 · La predicción, literal

| | |
| --- | --- |
| **P4** | la consulta adaptativa **bate a `k = 3` fijo** en resueltas con **≤ tokens** |
| criterio de falsación | no bate → R140 se falsa y el pool se queda |

## 2 · Lo medido

| | resueltas | tokens |
| --- | ---: | ---: |
| adaptativa | **64** | **7 990** |
| `k = 3` fijo | 57 | 13 059 |
| **diferencia** | **+7** | **−5 069 (−38,8 %)** |

**P4 se cumple.** Más resueltas y menos tokens, en la dirección que la predicción escribió.

## 3 · Lo que P4 no prueba, y es lo que importa

`k = 2` fijo también bate a `k = 3` fijo:

| | resueltas | tokens |
| --- | ---: | ---: |
| `k = 2` fijo | 63 | 8 615 |
| `k = 3` fijo | 57 | 13 059 |
| diferencia | **+6** | **−4 444 (−34,0 %)** |

Es decir: **cualquier política que consulte dos células cumple P4**. El listón que P4 eligió está en
el lado malo de la curva del pool, y contra él no se distingue una función de una constante mejor
elegida.

P4 se escribió con el listón de R140 (`CONSULTADAS = 3`) porque en el momento de escribirla no se
sabía que la curva del pool tenía su máximo en dos. **La predicción fue honesta y el listón fue
malo.** Se publican las dos cosas:

- P4 **se cumple** — no se reescribe la predicción (R12/R14).
- P4 **no distingue** — se dice aquí y se mide con el listón que sí distingue.

## 4 · El contraste con el listón que sí distingue

| contra `k = 2` fijo | Δ resueltas | Δ tokens | Δ % |
| --- | ---: | ---: | ---: |
| adaptativa | **+1** | **−625** | **−7,3 %** |

| dirección | resolución | ¿se afirma? |
| --- | --- | --- |
| resueltas | 1 tarea | **no**: +1 es exactamente la resolución |
| tokens | 1 token | **sí**: −625 |

**Veredicto: `efecto real en coste, no afirmable en resueltas`** (T44).

## 5 · ¿Y R140? ¿Se falsa?

**No.** R140 pide que el tamaño lo decida una función y no una constante, y eso está hecho y medido:
`python/hecate/runtime/consulta_adaptativa.py` decide, la tabla por `k` existe, la ablación existe y
la función no es un `return 2` disfrazado (en 49 de 140 tareas devuelve 1).

Lo que **sí** se falsa es la lectura optimista de P4: que cumplirla demuestre que la adaptatividad
vale. Vale un 7,3 % de tokens; el 92,7 % restante del ahorro es del tamaño del pool.

## 6 · La consecuencia sobre la cifra de la ronda

**Ninguna.** `tokens_por_tarea` lee los tokens **entregados** por la política activa
(`policies-ab-v39.json` → 20,21), no los consumidos por el pool. Este ahorro es de cómputo, y el ítem
no lo lee por diseño (`unidad-de-tokens-v90.md`, §5).

Se dice explícitamente porque el §4 del prompt suponía que P4 movería la cifra. **Se cumple y no la
mueve**, y no es un fallo del ticket: son dos magnitudes distintas y la ronda 90 las separó antes de
medir.

## 7 · Estado de las predicciones

| # | predicción | estado |
| --- | --- | --- |
| P1 | `calidad_del_banco` ≥ 0,62 | **falsada** (0,5265) |
| P2 | p50 ≤ 2 400 ms | **falsada** (9 717,2 ms) |
| P3 | `tokens_por_tarea` ≥ 0,90 | **falsada** (0,4921) |
| **P4** | **adaptativa bate a `k = 3` con ≤ tokens** | **se cumple** (+7, −38,8 %) |
| P5 | `cobertura_coste` ≥ 0,55 | pendiente (fase 5) |
| P6 | capacidad ≥ +1,50 | pendiente (fase 7) |
| P7 | el traspaso repite 0 fases y salta 0 | pendiente |

## 8 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py
```

El bloque `contraste_p4` del artefacto lleva la predicción, los dos lados y `lo_que_no_prueba`.
