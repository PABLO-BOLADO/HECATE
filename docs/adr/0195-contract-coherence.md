# ADR 0195 · Los ítems de un contrato se re-miden juntos, y el `throughput` con el protocolo de la latencia (R152, R153)

- **Fecha:** 2026-11-11
- **Estado:** Aceptado
- **Ronda:** 92 (fase 0)
- **Reglas:** R152, R153, R123, R137, R139, R136
- **Relacionado:** [0192](0192-one-generation-contract.md) (el contrato que cambia),
  [0190](0190-retired-instruments-charged.md) (la procedencia que quedó sin actualizar),
  [0186](0186-rules-must-govern.md) (un ítem que decide un umbral y no se mide)

## Contexto

Cuando cambia la longitud de la respuesta cambian **a la vez** seis ítems de la fórmula:
`latencia_p50`, `tokens_por_tarea`, `throughput`, `calidad_del_banco`, `capacidad_solo_tejido` y
`tareas_compuestas_resueltas`. Cobrar dos y dejar cuatro con el valor viejo **mezcla dos sistemas en
la misma suma**, que es el defecto que R123 persigue con los artefactos, aplicado a la generación.

Y hay un segundo defecto, medido en el baseline de esta ronda: **`throughput` lee
`examples/api-latency.json` de la ronda 77** —13 rondas de antigüedad bajo `RONDA_ACTUAL`— con estado
**0,2350**, peso 0,02 y margen **1,53**. Es el ítem que **decide si R38 se cumple**:

| escenario | puntos | capacidad | ¿R38 (70,92)? |
|---|---:|---:|---|
| solo `latencia_p50` + `tokens_por_tarea` | +7,05 | 70,51 | **no** (−0,41) |
| los dos + `throughput` a la mitad de su margen | +7,82 | 71,28 | **sí** (+0,36) |
| los dos + `throughput` completo | +8,58 | 72,04 | **sí** (+1,12) |

**Un ítem que decide un umbral de release no puede leerse de un artefacto de hace 13 rondas.**

## La decisión, en dos reglas

### R152 · Los ítems de un mismo contrato se re-miden juntos o no se cobra ninguno

1. **Cada ítem declara su `contrato_de_generacion`** —la instrucción, el `max_tokens` y la plantilla—
   en su `PROCEDENCIA`.
2. **Si dos ítems de la fórmula tienen contratos distintos, la cifra se marca `mixta`** y **no se
   publica como capacidad del sistema**. Se publican los dos sub-totales por contrato.
3. **Un cambio de contrato re-mide todos sus ítems en la misma ronda**, o **ninguno**. Se puede
   declarar `propuesta_con_ADR` para los que no dan tiempo, pero entonces esos ítems **conservan el
   valor del contrato viejo y se declaran `contrato_viejo`**; no se presentan como si fueran del nuevo.
4. **La suma de la capacidad solo se publica cuando todos los ítems comparten contrato**, o cuando los
   dos sub-totales están publicados con su composición.

### R153 · El `throughput` se mide con el protocolo de la latencia

1. **El mismo arnés, la misma sesión y el mismo protocolo que `latencia_p50`** (R139): 5 repeticiones,
   `--warmup 3`, mediana **y rango**, intercalado (R3), con la configuración del producto (R142).
2. **Se publica como `tareas_por_segundo` con su rango**, y su relación con los tokens es explícita:
   `throughput ≈ 1 / (tokens × ms_por_token + overhead)`.
3. **La identidad aritmética se comprueba.** Si el `throughput` medido no cuadra con la ley de latencia
   medida a **±15 %**, **no se cobra** y se publica la discrepancia. Un `throughput` que no cuadra con
   su propia latencia es dos mediciones de dos cosas distintas con el mismo nombre.

## Por qué ±15 % y no un número redondo

Porque la Δ mínima detectable de la latencia en este equipo es de **103,9 ms** (R139, ronda 91: 2 957,2
→ 779,2 ms con 5 repeticiones) y la ley ajustada tiene ordenada en el origen (`p50 = 521,2 + 84,58 ×
tokens`). Un 15 % de tolerancia absorbe el error de la ordenada sin absorber un cambio de régimen: un
`throughput` que se aparte más de un 15 % de la ley **no está midiendo la misma generación**.

## El coste que se declara

| concepto | puntos |
|---|---:|
| `throughput` a su meta | +1,53 |
| **pero solo si el `throughput` es del mismo contrato** | — |

Si la fase 5 mide el `throughput` con la instrucción y resulta que **no** cuadra con la ley de latencia,
**no se cobra**: la ronda se quedaría en `70,51` (ruta A) y **R38 no se cumpliría**. Eso se dice ahora y
no en el bloque de release, porque es la diferencia entre escribir una predicción y escribir un deseo.

## Lo que estas reglas **no** hacen

- **No obligan a re-medir `tareas_compuestas_resueltas`** dentro del presupuesto: son 244 generaciones
  (`V90-4`). Se declara `propuesta_con_ADR` y el ítem queda marcado `contrato_viejo` — R152.3 lo permite
  explícitamente, y por eso la cifra publicada tiene que llevar sus dos sub-totales.
- **No reabren R112** (composición por pasos, falsada dos veces). R14: una falsación no se re-mide.

## Consecuencias

- `compute-capacity.py --json` publica `contrato_de_generacion` por ítem y `contratos_distintos`.
- `check-rules.py --solo-contrato-coherente` (paso 131): falla si hay más de un contrato y la cifra se
  publica sin los sub-totales.
- `check-rules.py --solo-throughput-con-latencia` (paso 132): falla si el artefacto del `throughput` no
  es el mismo que el de la latencia.
- **T66 y T73 de esta ronda arreglan de paso la procedencia stale** que el baseline (§7.3) encontró:
  `latencia_p50` y `tokens_por_tarea` siguen declarando `ronda_de_medicion=51` y
  «generacion original de la v3.6.0, NO repetida» mientras su `fuente` es `latencia-v91.json` cobrado
  por el ADR 0190. Sin eso, `contrato_de_generacion` heredaría el mismo error.

## Condición de reapertura

Se reabre si el reparto por contratos produce sub-totales cuya suma no reconstruye la capacidad (un
error de aritmética en el reparto es peor que no repartir), o si un ítem demuestra medir lo mismo con
los dos contratos dentro de la Δ mínima — entonces no hay dos contratos y la regla sobra para ese ítem.

## Verificación

```bash
.venv/Scripts/python.exe scripts/check-rules.py --solo-contrato-coherente
.venv/Scripts/python.exe scripts/check-rules.py --solo-throughput-con-latencia
.venv/Scripts/python.exe scripts/compute-capacity.py --json | grep contratos_distintos
```
