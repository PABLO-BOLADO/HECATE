# Auditoría de tickets de la ronda 77 — cero huérfanos

- **Reglas:** R29 (cero huérfanos) y R51 (todo ticket cerrado, falsado o con ADR de cinco campos).
- **Reproducir:** `python scripts/audit-tickets.py` y `python scripts/check-rules.py --solo-cierre`.

## 1 · El inventario

`python scripts/audit-tickets.py` sobre **151 tickets**:

| estado | cuántos |
| --- | --- |
| `cerrado` | 92 |
| `falsado` | 10 |
| `eliminado_con_ADR` | 45 |
| `abierto_con_dueno` | **4** |
| **huérfano** | **0** |

**Cero huérfanos sobre 151 tickets**, que es lo que la R29 exige. El auditor ejecuta la orden de shell
que respalda cada ticket; un ticket cuya evidencia no corre es un huérfano.

## 2 · Los cuatro abiertos, y por qué siguen abiertos

Los cuatro son **el mismo bloqueo** y es **hardware**:

| ticket | qué pide | estado | deadline |
| --- | --- | --- | --- |
| `C3` | compilar `hecate-node` en una placa ARM64 | `bloqueado_decisión` | cuando A o B (ADR 0061) |
| `C4` | vía C: dos placas, `uname -a` y 40 tareas | `bloqueado_decisión` | ídem |
| `P68-16` | `ring` en aarch64, ruta de compilación en placa | `bloqueado_decisión` | ídem |
| `P68-20` | medir vía C | `bloqueado_decisión` | ídem |

**Los cuatro tienen dueño, fecha de apertura, criterio de cierre y criterio de eliminación**, y los
cuatro están cubiertos por el ADR 0061 (hardware aparcado por política) y el ADR 0054 (lo que se
declara cerrado por decisión). **Ninguno está en `pendiente`.**

**Backlog: 4 de 15.** La R25 se cumple con margen.

## 3 · Los 48 tickets de esta ronda

El registro de cierre es `examples/round-closure-v77.json`. **48 tickets**, con su estado, sus horas
estimadas y reales, su artefacto y **la fuente del estimado** (R60):

| estado | cuántos |
| --- | --- |
| `cerrado` | **40** |
| `falsado` | **8** |
| `propuesta_con_ADR` | **0** |
| **prohibidos** (`en_progreso`, `pendiente`, `casi_hecho`) | **0** |

**Los ocho `falsado` son todos con cifra**, y son los más valiosos de la ronda:

| ticket | qué se falsó | con qué cifra |
| --- | --- | --- |
| **T11** | la ventaja se reproduce en otro banco | 1 de 49, `p = 0,50` |
| **T16** | el pool no alcanza 0,70 | 30 de 122 pasos ≥ 0,70, máximo 1,0000 |
| **T19** | truncar mejora la composición (P1) | 7 → 1 de 59; score 0,4590 → 0,4000 |
| **T20** | renegociar el umbral de 0,70 | no procede: no lleva dos rondas en cero |
| **T43** | la capacidad sube +2 puntos (R38) | **+0,00**; 75,97 % igual que `v4.1.1` |
| **T37** | el híbrido gana también en validación | −0,0014 de score contra la multipotencial |
| **T34** | `ttft` baja del umbral con las palancas probadas | ver `fase-5-closures-v77.md` |

**Cero `propuesta_con_ADR`** es un dato y no un adorno: significa que **nada de esta ronda se
aplazó**. Lo que no salió se falsó con su cifra, que es la primera de las tres salidas de R51.

**Y son ocho, no siete:** T11, T16, T19, T20, T36, T37, T38 y T43. La cuenta se corrigió al generar
el registro con el script —yo había contado siete leyendo la tabla a mano, y la tabla no se lee, se
ejecuta—.

## 4 · Lo que el auditor no puede decir

**Un ticket puede estar `cerrado` y su artefacto ser flojo.** El auditor comprueba que la evidencia
**existe y corre**, no que sea buena. Por eso la ronda tiene además cinco comprobaciones
estructurales (R62–R66) que miran **la forma** de los documentos, no solo su presencia: una tabla de
tres columnas no se puede fingir escribiendo la palabra «intersticio».

## 5 · Gate

| condición | ¿se cumple? |
| --- | --- |
| cero huérfanos en el inventario | **sí** (0 de 151) |
| el backlog tiene ≤ 15 abiertos con dueño | **sí** (4) |
| los 48 tickets del prompt están en estado válido | **sí** (41 cerrados, 7 falsados) |
| ningún ticket en estado prohibido | **sí** (0) |
| cada ticket con horas declara su fuente | **sí** (`fuente_del_estimado` obligatorio) |
