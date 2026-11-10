# Contraste de P5: se cumple, y por coste (v90 · T54)

> **Artefacto de T54.** P5 se escribió en el baseline de la ronda antes de medir nada
> (`docs/operations/prompt90-baseline.md`, §4). Aquí se contrasta tal y como se escribió.

## 1 · La predicción, literal

| | |
| --- | --- |
| **P5** | `cobertura_coste` sube de **0,441 a ≥ 0,55** re-derivado con el pool de 2 |
| criterio de falsación | Δ < 0,02 → el pool no cambia la cobertura y el cuello es otro |

## 2 · Lo medido

| | valor |
| --- | ---: |
| estado publicado (v86, `k = 3`) | 0,441031 |
| **estado re-derivado (`k = 2`)** | **0,671403** |
| Δ del estado | **+0,230372** |
| Δ de capacidad (peso 0,04) | **+0,9215 puntos** |
| ¿≥ 0,55? | **sí** |
| ¿Δ ≥ 0,02? | **sí**, once veces por encima |

**P5 se cumple, y con holgura.**

## 3 · De dónde viene la subida

| `k` | resueltas | tokens | tejido | estado |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 37 | 3 214 | 11,5121 | 0,8605 |
| **2** | **43** | **4 787** | **8,9827** | **0,6714** |
| 3 | 43 | 7 461 | 5,7633 | 0,4308 |
| 6 | 45 | 19 301 | 2,3315 | 0,1743 |

De `k = 3` a `k = 2` las **resueltas no cambian** (43 → 43) y los **tokens bajan 2 674 (−35,8 %)**.

**El 100 % de la subida es coste.** El tejido no resuelve ni una tarea más: resuelve las mismas
gastando menos. Eso es exactamente lo que el ítem mide —se llama `cobertura_coste` y divide por el
coste a propósito—, pero no es una mejora de aciertos y no se presenta como tal.

## 4 · Dos correcciones que empeoran la cifra, y por eso se aplican

**Primera: el denominador.** El `13,0678` que la fórmula leía no reproducía (§`router-remido-v90.md`).
Con el que reproduce (`13,3790`) el estado es **0,6714** en vez de 0,6874: **−0,0160**.

**Segunda: la curva completa.** Medir sólo `k = 2` y `k = 3` habría escondido que el máximo del eje
está en `k = 1` (0,8605). Publicarlo no mejora la cifra; la **relativiza**, y es obligatorio (R11).

Las dos correcciones van en la dirección de **bajar** el número publicado. Eso es lo que las hace
defendibles.

## 5 · Lo que P5 no prueba

- **No prueba que el sistema cubra más.** Cubre exactamente lo mismo: 43 tareas.
- **No prueba que `k = 2` sea el óptimo del eje.** No lo es: `k = 1` da 0,8605 con **6 tareas menos**
  resueltas. La elección de `k = 2` viene de la fase 4 y de otra magnitud (63 resueltas en el banco
  mixto frente a 59).
- **No prueba que el ítem esté bien construido.** Su curva es monótona en `k`: cuanto menos consulta,
  mejor puntúa. Está documentado en `banco-cobertura-v90.md` y corregirlo exige reabrir ADR 0118.

## 6 · El control negativo

Barajar la tarea con semilla 90, a cada tamaño:

| `k` | real | barajado | caída | desenlace |
| ---: | ---: | ---: | ---: | --- |
| 1 | 0,8605 | 0,0000 | 0,8605 | `efecto real` |
| **2** | **0,6714** | **0,0000** | **0,6714** | **`efecto real`** |
| 3 | 0,4308 | 0,0000 | 0,4308 | `efecto real` |
| 6 | 0,1743 | 0,0039 | 0,1704 | `efecto real` |

La señal cae a cero en los cuatro. Lo que el eje mide es la correspondencia entre respuesta y tarea.

Se ha vuelto a medir **en vez de heredar** el control de la ronda 86, que se hizo con `k = 3`:
copiarlo a un artefacto que declara `k = 2` sería un control que existe y no gobierna.

## 7 · Efecto sobre la cifra de la ronda

| fase | Δ aplicado a la fórmula | Δ medido y no aplicado |
| --- | ---: | ---: |
| 1–3 | 0,00 | −3,02 |
| 4 | 0,00 | — |
| **5** | **+0,92** | — |
| **balance tras cinco fases** | **+0,92** sobre 68,92 | −3,02 |

Queda **+0,92**, no −2,10. Las fases 1–3 **midieron** que tres ítems valen 3,02 puntos menos de lo que
la fórmula dice y **no los cobraron**: `examples/policies-ab-v39.json` no se ha tocado en toda la ronda,
así que `latencia_p50` sigue en 0,500, `tokens_por_tarea` en 0,743 y `calidad_del_banco` en 0,565 dentro
de la cuenta. Adoptarlos es `V90-1`, con su precio escrito.

Para llegar a R38 (+2,00) con la cifra que lee el operador haría falta +1,08 en las fases 6–7, y el
único ítem con ese margen es `tareas_compuestas_resueltas` (+3,88 de margen, condición 0,029 → 0,53).
Si las fases 6–7 no lo consiguen, se escribe el ADR de techo estructural (R46) **sin mover R38**.

## 8 · Estado de las predicciones

| # | predicción | estado |
| --- | --- | --- |
| P1 | `calidad_del_banco` ≥ 0,62 | **falsada** (0,5265) |
| P2 | p50 ≤ 2 400 ms | **falsada** (9 717,2 ms) |
| P3 | `tokens_por_tarea` ≥ 0,90 | **falsada** (0,4921) |
| P4 | adaptativa bate a `k = 3` | **se cumple**, y no distingue |
| **P5** | **`cobertura_coste` ≥ 0,55** | **se cumple** (0,6714) |
| P6 | capacidad ≥ +1,50 | pendiente (fase 7) |
| P7 | el traspaso repite 0 fases y salta 0 | pendiente |

## 9 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/build-eje-cobertura-v90.py
```
