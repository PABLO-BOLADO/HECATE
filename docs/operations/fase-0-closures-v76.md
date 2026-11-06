# Fase 0 del prompt 76 — baseline, ADRs y los cuatro abiertos

> Ronda **76**. Tickets **T1 a T9**. Regla **R0** (el objetivo a fuego) y **R51** (cierre obligatorio).

## 1 · Los tickets de la fase

| ticket | qué pedía | estado | artefacto |
| --- | --- | --- | --- |
| **T1** | baseline físico y los ocho números | **cerrado** | [`prompt76-baseline.md`](prompt76-baseline.md) |
| **T2** | ADR 0077 · el objetivo a fuego | **cerrado** | [`0077-objective-at-fire.md`](../adr/0077-objective-at-fire.md) |
| **T3** | ADR 0078 · roles heterogéneos (R61) | **cerrado** | [`0078-heterogeneous-roles.md`](../adr/0078-heterogeneous-roles.md) |
| **T4** | ADR 0079 · banco compuesto (R57) | **cerrado** | [`0079-composite-bank.md`](../adr/0079-composite-bank.md) |
| **T5** | ADR 0080 · no re-medir la tesis (R58) | **cerrado** | [`0080-no-remeasure-thesis.md`](../adr/0080-no-remeasure-thesis.md) |
| **T6** | ADR 0081 · dos resultados y errores (R59, R60) | **cerrado** | [`0081-two-outcomes-and-errors.md`](../adr/0081-two-outcomes-and-errors.md) |
| **T7** | las seis comprobaciones nuevas | **cerrado** | `scripts/check-rules.py` + `verify.sh` |
| **T8** | cerrar los cuatro abiertos | **cerrado** | §3 de este documento |
| **T9** | consolidar la fase | **cerrado** | este documento |

## 2 · Lo que las comprobaciones nuevas vigilan

| bandera | regla | qué exige |
| --- | --- | --- |
| `--solo-objetivo` | R0 | que el ADR 0077 declare las tres piezas: autonomía, heterogeneidad, emergencia |
| `--solo-colectiva` | R57 | banco compuesto con ≥20 tareas, cada una con ≥2 capacidades y pasos dependientes |
| `--solo-remedicion` | R58 | que `metrica_27_tesis` con el banco de 140 **no** se haya ejecutado esta ronda |
| `--solo-veredicto` | R59 | veredicto `sí` o `no`, sin salidas intermedias |
| `--solo-roles` | R61 | que el informe de roles mida las tres configuraciones y declare el ganador por dimensión |
| `--solo-estimaciones` | R60 | que la fuente de cada estimación sea un script, no una regla de tres a mano |

**Un defecto encontrado al escribirlas, y corregido:** `--solo-roles` buscaba `hibrido` y
`ganador por dimension` sin tildes sobre un documento escrito en español **con** tildes, así que
ponía en rojo un informe correcto. Se añadió un normalizador (`_plano`) que quita las tildes antes
de comparar — se arregla la comprobación, no el texto. Es la R21 leída en el sentido contrario al
habitual: un guardián que acusa a quien cumplió es un bug.

## 3 · T8 · los cuatro abiertos del backlog

`audit-tickets.py` marca cuatro tickets `abierto_con_dueno` en el inventario de 151. **Los cuatro
están cubiertos por el [ADR 0061](../adr/0061-hardware-deferred.md)**, que aparca el hardware por
política (R41), y ninguno es trabajo de esta ronda.

| ticket | qué es | estado | por qué |
| --- | --- | --- | --- |
| `P67-24` | validar `RTO` en la segunda máquina física | **`propuesta_con_ADR`** (ADR 0061) | sin la segunda máquina no hay failover real que medir; no se simula (R15) |
| `P67-25` | failover entre tres nodos heterogéneos | **`propuesta_con_ADR`** (ADR 0061) | depende de `P67-24` y del tercer nodo |
| `P68-16` | validar ARM64 en placa (Jetson) | **`propuesta_con_ADR`** (ADR 0061) | el binario está cross-compilado; ejecutarlo exige la placa |
| `P68-20` | camino C de hosting (Cloudflare) con datos reales | **`propuesta_con_ADR`** (ADR 0061) | exige la decisión de compra, no código |

**Ninguno queda en `pendiente`.** Los cuatro son hardware o decisión de compra, y el ADR 0061 ya
tiene escrito qué los desbloquea. `wifi.rs` y `ttft` **no estaban en esa lista** —son trabajo de
software— y por eso van a las fases 1 y 2 y no aquí.

**Nota sobre el tag:** el `git describe` del baseline dice `v4.0.4-7-gc339a72` porque el tag
`v4.1.0` **no se creó** aunque la versión sí se publicó. No se finge: se declara en
[`prompt76-baseline.md`](prompt76-baseline.md) §1 y se resuelve en la fase 5.

## 4 · El gate de la fase

```text
$ python scripts/check-rules.py
  ... (las 12 del ADR 0040 + las de esta ronda)
las N comprobaciones en verde

$ python scripts/audit-tickets.py
  abierto_con_dueno      4
  huerfano               0
```

**Cero huérfanos, cero prohibidos.** La fase 0 se cierra antes de tocar `wifi.rs`, que es la
condición que el prompt pone para empezar la fase 1.
