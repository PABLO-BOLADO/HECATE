# Fase 0 de la ronda 75 · qué se cierra, qué se falsa y qué queda con ADR

> **T10 · R51.** Este documento es el acta de la fase bloqueante. El registro ejecutable está en
> `examples/round-closure-v75.json`, y `check-rules.py --solo-cierre` (paso 37) lo comprueba.
>
> **Recuento: 51 tickets · 8 `cerrado` · 2 `falsado` · 41 `propuesta_con_ADR` · 0 prohibidos.**

## 1 · Los ocho cerrados

| ticket | artefacto |
| --- | --- |
| T1 | `docs/operations/prompt75-baseline.md` |
| T2 | `docs/adr/0070-close-every-ticket.md` |
| T3 | `docs/adr/0071-thesis-interstice-sum.md` |
| T4 | `docs/adr/0072-profile-correction.md` |
| T5 | `docs/adr/0073-specialized-vs-multipotential.md` |
| T6 | `docs/adr/0074-hours-and-hardware-estimate.md` |
| T7 | `scripts/check-rules.py` (R51–R56) · `scripts/verify.sh` (pasos 37–42) |
| T10 | este documento |

## 2 · Los dos falsados, con su medición

### T8 · «cerrar los 12 hardware bloqueados»

**Falsado.** La premisa es falsa: `audit-tickets.py` da **4 abiertos en total**, no 12 hardware. Los
45 restantes están ya en `eliminado_con_ADR`.

```
$ python scripts/audit-tickets.py --solo-recuento
  cerrado 92 · falsado 10 · eliminado_con_ADR 45 · abierto_con_dueno 4 · huerfano 0
```

Los 4 abiertos —`P67-24`, `P67-25`, `P68-16`, `P68-20`— son todos de hardware o de la vía C, y ya
los cubre el [ADR 0061](../adr/0061-hardware-deferred.md). **No hay 12 que cerrar.**

### T9 · «cerrar los 13 pendientes reales de P73»

**Falsado.** Tampoco existen: el inventario tiene 151 tickets y **solo 4 abiertos**. Los «13» del
enunciado son el recuento de la ronda 73, que se cerró entonces. Lo que el enunciado llama «25
pendientes» es la suma de dos cifras que ya no son ciertas.

## 3 · Los 41 con ADR

Agrupados en siete bloques, con los cinco campos cada uno, en el
[ADR 0075](../adr/0075-remaining-tickets-v75.md):

| bloque | tickets | coste | ticket siguiente |
| --- | --- | ---: | --- |
| Corrección de perfiles (R53) | T11–T16 | 12 h | T11 |
| Frontera de Pareto (R52) | T17–T21 | 10 h | T17 |
| `E1`, cuarto transporte | T22–T27 | 20 h | T23 |
| Velocidad: `ttft` y cascada | T28–T33 | 16 h | T28 |
| Especializado vs multipotencial (R54) | T34–T41 | 24 h | T34 |
| Validación | T42–T47 | 8 h | T42 |
| Release | T48–T51 | 4 h | T48 |

## 4 · Las cinco cifras del enunciado que no se sostienen

Publicadas en el baseline, y repetidas aquí porque cambian el plan de la ronda:

| enunciado | medido | consecuencia |
| --- | --- | --- |
| 25 tickets pendientes (12 HW + 13 reales) | **4 abiertos**, todos HW/vía C | T8 y T9 se falsan |
| cascada 20,01 tok, «20,5 alcanzable» | **0,60 exige 20,8 tok** | T33 pide un umbral imposible; ya renegociado a 25,0 |
| `expert-profiles-v4.json` a recalcular | **no existe** | T11 lo **crea**, no lo corrige |
| `verify.sh` 31 pasos | **36** (42 tras esta ronda) | los pasos son 37–42, no 32–37 |
| 1 310 tests de Rust | **1 333** | cosmético, pero se publica |

## 5 · Lo que esta fase **no** ha hecho

- **No** ha cerrado los 41 restantes: están con ADR porque necesitan cómputo o escritura de código
  que no cabe en el presupuesto de una sesión, y R51 permite exactamente esta salida **siempre que
  el ADR lleve los cinco campos**, cosa que el paso 37 verifica.
- **No** ha movido la capacidad: sigue en 70,28 (64,74 de sistema). La R38 sigue en **+0,00**.

**Lo que sí ha hecho es dejar de mentir sobre el punto de partida**, que es lo único que permite que
la próxima ronda mida algo de verdad.
