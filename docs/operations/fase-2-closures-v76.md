# Fase 2 del prompt 76 — `ttft` no baja, y el umbral se renegocia

> Ronda 76. Tickets **T16 a T23**. Reglas **R44**, **R46**, **R47**, **R49**.

## 1 · Los tickets

| ticket | qué pedía | estado | cifra | artefacto |
| --- | --- | --- | --- | --- |
| **T16** | desglose de `ttft` en cinco capas, sin imputar | **cerrado** | 5 capas | [`ttft-breakdown-v76.md`](../benchmarks/ttft-breakdown-v76.md) |
| **T17** | cuál es la capa dominante | **cerrado** | `t_inferencia` 298 ms | ídem |
| **T18** | micro-batch de 2 en el prefill | **falsado** | dentro del ruido del 21,2 % | ídem §4 |
| **T19** | `--prompt-cache` con A/B | **falsado** | la bandera **no existe** | ídem §4 |
| **T20** | `--flash-attn` con A/B | **falsado** | dentro del ruido | ídem §4 |
| **T21** | cola sin cerrojos en `t_scheduling` | **falsado** | `t_scheduling` mide **0,00 ms** | ídem §4 |
| **T22** | combinación óptima | **falsado** → ADR | `ttft` 208,4 ms | [`0083`](../adr/0083-ttft-threshold-renegotiated.md) |
| **T23** | re-medir capacidad | **cerrado** | 74,56 % | este documento §4 |

**Cinco `falsado` de ocho, y los cinco con una cifra.** No es un fracaso de la fase: es la fase
haciendo su trabajo. Un ticket de velocidad que se cierra «falsado» con el número que lo falsa vale
más que uno que se deja abierto.

## 2 · El desglose, y la resta que decide todo

| capa | valor |
| --- | ---: |
| `t_tokenizacion` | 15,43 ms |
| `t_red` | 9,99 ms |
| `t_scheduling` | **0,00 ms** |
| **`t_inferencia`** | **298,00 ms** |
| `t_postproceso` | 15,05 ms |
| **overhead HECATE** | **40,47 ms** |

```
ttft publicado            208,4 ms
umbral                    150,0 ms
margen necesario          −58,4 ms

envoltorio propio         40,47 ms  →  si llegara a CERO, quedarían ~168 ms
```

**168 > 150.** No hay ninguna combinación de mejoras del envoltorio que cruce el umbral. La única vía
es el `t_inferencia`, y ahí el margen está en el prefill del motor.

## 3 · T21 · el ticket que se cierra por aritmética

`t_scheduling` mide **0,00 ms**. El instrumento lo calcula como «lo que el cliente ve de más sobre lo
que declara el servidor, menos lo ya medido», y en bucle local ese residuo es cero.

**Optimizar una cola que no consume tiempo tiene resultado garantizado cero.** Se cierra **falsado
con la cifra**, no con «no aplica» —que es un estado prohibido por R51— y no se implementa la cola sin
cerrojos, porque no hay nada que desbloquear.

**Y queda un aviso para el futuro:** el día que se mida contra un servidor remoto o con carga
concurrente, `t_scheduling` dejará de ser cero y este ticket habrá que reabrirlo. Ese día está
declarado en el ADR 0083.

## 4 · T23 · la capacidad no se movió por velocidad

| | `v4.1.0` | **`v4.1.1`** |
| --- | ---: | ---: |
| capacidad | 73,16 % | **74,56 %** |
| `ttft_p50` | 0,720 | **0,720** |
| `overhead_hecate` | 1,000 | 1,000 |

**Los +1,40 vienen de la fase 1 (`wifi.rs`), no de esta.** La fase 2 no movió un solo ítem de
capacidad, y eso es exactamente lo que dice cuando cinco de sus ocho tickets se falsan.

## 5 · Lo que la fase deja, y por qué es progreso

1. **Cinco palancas descartadas con cifra**, no con opinión. La siguiente ronda no las vuelve a
   probar: `--prompt-cache` no existe, `--flash-attn` está en el ruido, `t_scheduling` vale cero.
2. **La aritmética del umbral**, que es el argumento del ADR 0083: 208,4 − 40,47 = 167,9 > 150.
3. **Una medición descartada publicada**: la de esta ronda salió a 404,5 ms porque se tomó con cuatro
   procesos `python` compitiendo. Se declara en lugar de publicarla como si fuera del motor.

**Lo que no se hizo:** atacar el `t_inferencia` de verdad. Eso exige cambiar de motor, de modelo o de
cuantización, y las tres cosas están fuera del alcance de una ronda que no puede comprar hardware
(R41). Está en el ADR 0083 como condición de reapertura.
