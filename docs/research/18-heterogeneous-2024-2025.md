# Eje heterogéneo 2024-2025 · 5 papers verificados, Splitwise ya estaba

> Ticket 4 del prompt 66. El prompt pedía `17-heterogeneous-2024-2025.md`; ese número lo ocupa el
> eje de KV cache, así que éste es el **18**.

## 1 · La tabla

| paper | arXiv | fecha | contribución | aplic. | coste | hipótesis falsable | criterio de falsación |
| --- | --- | --- | --- | ---: | :-: | --- | --- |
| **HexGen** | `2311.11514` | 2023-11-20 | inferencia sobre GPUs heterogéneas entre centros de datos | 2 | L | el reparto asimétrico reduce el coste >30 % | **no medible**: sin GPUs heterogéneas |
| **DistServe** | `2401.09670` | 2024-01-18 | separa prefill y decode en recursos distintos | 2 | L | separar fases mejora el *goodput* >2× | exige dos grupos de recursos |
| **Splitwise** | `2311.18677` | 2023-11-30 | *phase splitting* con máquinas distintas por fase | **IMPLEMENTADO** | — | — | — |
| **Sarathi-Serve** | `2403.02310` | 2024-03-04 | *chunked prefill* con batching que mezcla prefill y decode | 3 | M | trocear el prefill reduce la cola p95 >20 % | exige prefill real |
| **Mooncake** | `2407.00079` | 2024-06-24 | arquitectura centrada en KV cache con clústeres separados | 1 | L | el acierto de caché de KV reduce coste >40 % | exige clúster real y KV entre nodos |

Cinco de cinco verifican. El criterio de salida del ticket (≥3) se cumple.

## 2 · Splitwise es el control, y se respetó

El prompt 66 lo advirtió: «si el agente lo hubiera reimplementado, sería el tercer caso de
reimplementación en seis prompts». No se ha reimplementado. Está donde estaba:

```console
$ git grep -n -i "splitwise" -- crates
crates/core/mesh-scheduler/src/partition.rs:  …  // ADR 0003, reparto por fase
```

Y la comprobación de que sigue en el camino es el paso 10 de `verify.sh` (`cargo test --workspace`),
no una afirmación de este documento.

## 3 · Por qué el eje entero está bloqueado, y no es una excusa

Los cinco papers resuelven **un problema que HECATE no tiene todavía**: repartir trabajo entre
máquinas con capacidades distintas. Los cinco criterios de falsación que ellos mismos declaran piden
lo que aquí no hay:

- **HexGen** pide GPUs de distinta potencia. El `portability-matrix.md` tiene ARM64 al **0 %**.
- **DistServe** y **Splitwise** piden dos grupos de recursos. Splitwise se implementó con la
  abstracción de fases, sin hardware que la ejercite; el ADR 0003 lo declara.
- **Sarathi-Serve** pide prefill real. `llama-server` lo hace, pero no se le puede trocear desde el
  plano de control.
- **Mooncake** pide un clúster con KV cache compartida. No hay segunda máquina física.

Es el mismo bloqueo de siempre, y por eso el progreso real tiene la Fase 2 al **0,0 %** con el 35 %
del peso: **cuatro ceros medidos**, no cuatro «pendientes». Un eje de investigación que no se puede
medir no se convierte en un híbrido por escribirlo.

## 4 · Lo único que este eje aporta al prompt 66

Un control negativo, y no es poco: **si un híbrido de Fase 2 hubiera necesitado heterogeneidad, se
habría falsado en el diseño y no en la medición**. El ticket 6 elige entre los papers con
aplicabilidad ≥3 y un criterio de falsación alcanzable; aquí no hay ninguno, y decirlo ahorra una
semana.

## 5 · Lo que este documento NO dice

- **No dice que Splitwise esté mal implementado.** Dice que existe y no se ha tocado, que es lo que
  el ticket pedía verificar.
- **No mide el reparto por fase.** Sin dos máquinas, el `p50` de una fase no se puede separar del
  otro.
- **No descarta estos papers para la `v5.0`**, donde el hardware deja de estar bloqueado por
  definición.
