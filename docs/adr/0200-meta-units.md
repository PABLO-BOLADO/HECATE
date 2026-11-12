# ADR 0200 · La meta declara su unidad: `tokens/s` no es `tareas/s` (R155)

- **Fecha:** 2026-11-19
- **Ronda:** 93
- **Estado:** aceptado
- **Corrige:** el ítem `throughput` de `scripts/compute-capacity.py`

## Contexto

El ítem `throughput` de la fórmula divide el estado medido entre una constante de módulo:

```python
# scripts/compute-capacity.py · estado de la ronda 92
META_THROUGHPUT_T_S = 40.0
estado = throughput_tareas_por_s / META_THROUGHPUT_T_S
```

La constante se llama `_T_S` y **no dice de qué**. Y no es que falte el nombre: es que la cifra que
se le pasa al numerador y la que representa el denominador **no son la misma magnitud**.

| | valor | unidad |
| --- | ---: | --- |
| lo que el ítem cargaba (`throughput-v92.json`) | 0,5534 | **tareas** por segundo |
| lo que representa la meta de 40 | 40 | **tokens** por segundo |
| estado cargado | 0,5534 / 40 = **0,013835** | cociente entre magnitudes distintas |

Un cociente entre unidades distintas no es una razón de avance. El ítem venía puntuando **el 0,07 %**
de un sistema que estaba al **43,2 %** de su meta: una subestimación de un factor de **31,25**.

## De dónde sale el factor

No es un número elegido: es **cuántos tokens cuesta una tarea**, que es lo que convierte tareas/s en
tokens/s.

```
examples/throughput-v92.json
  tokens_totales = 626
  muestras       = 20          → 31,3 tokens/tarea

0,5534 tareas/s × 31,25 tokens/tarea = 17,2919 tokens/s
```

Y ese `17,2919` es exactamente lo que el propio artefacto publica como
`throughput_medido_t_s: 17.2919`. La identidad cierra: el numerador que faltaba estaba en el mismo
fichero que el ítem leía, en un campo que el ítem no abría.

## Una corrección al enunciado del prompt

El prompt de la ronda cita **`17,2259`** como «lo que mide `throughput-v92.json`». Al comprobarlo,
`17,2259` es **una corrida** de las cinco y el artefacto publica el **agregado**:

| fuente | tokens/s | estado del ítem |
| --- | ---: | ---: |
| una corrida suelta | 17,2259 | 0,430648 |
| **el agregado del artefacto** | **17,2919** | **0,432298** |

Se usa el agregado, porque es lo que el artefacto declara como su medida y porque elegir una corrida
después de ver las cinco es exactamente el defecto de la ronda 80. La diferencia entre las dos
lecturas es 0,0017 de capacidad: no cambia ninguna decisión, y por eso se publica en vez de ignorarse.

## Decisión

1. La constante pasa a llamarse **`META_THROUGHPUT_TOKENS_S`**. Un nombre con unidad no es
   cosmética: `_T_S` admitía las dos lecturas y por eso nadie vio el error durante cinco rondas.
2. El estado del ítem se calcula con la **misma unidad** en numerador y denominador:
   `tokens_por_s / META_THROUGHPUT_TOKENS_S`.
3. `compute-capacity.py --json` publica un campo **`unidad`** en cada ítem. Un ítem sin unidad es un
   ítem que no se puede comprobar, y el paso 134 lo pone en rojo.
4. `examples/throughput-v93.json` declara la conversión completa: `unidad_del_item`,
   `unidad_de_la_meta` y `factor_tokens_por_tarea`, para que la identidad se pueda recalcular desde el
   artefacto y no desde este ADR.

## La cifra

| | |
| --- | ---: |
| estado cargado (unidades mezcladas) | 0,013835 |
| estado correcto (tokens/s sobre tokens/s) | **0,432298** |
| **Δ = (0,432298 − 0,013835) × 0,02 × 100** | **+0,8369** |

Ganancia que no viene de que el sistema haya mejorado: viene de que el instrumento dejó de dividir
peras entre manzanas. Es la misma clase de corrección que la ronda 87 hizo con los ejes y por el mismo
motivo —**el instrumento dejó de mentir**—, y por eso se publica la subida entera con su causa
nombrada al lado.

## Consecuencias

- El paso **134** de `verify.sh` exige el nombre con unidad, cero ítems sin `unidad` en `--json`, y el
  artefacto de conversión. Probado a la inversa: con el nombre viejo en su sitio, rojo.
- Un ítem nuevo entra en la fórmula con su unidad declarada o no entra. La lista de seis ítems que hoy
  no la declaran (`calidad_del_banco`, `acierto_del_banco`, `tareas_compuestas_resueltas`,
  `tests_en_verde`, `supervivencia_al_fallo`, `estabilidad_de_la_politica`,
  `interfaces_de_primera`) queda nombrada aquí: son adimensionales o cuentan cosas, y su unidad es
  «ninguna», que también se declara.
- La capacidad pasa de 68,23 a **69,07** con esta sola corrección, antes de tocar nada del producto.
