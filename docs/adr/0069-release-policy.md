# ADR 0069 · Política de release de la ronda: qué versión se emite y por qué

- **Estado:** aceptado
- **Fecha:** 2026-11-06
- **Cumple:** [Regla 28](0040-non-negotiable-rules.md) · el release se emite con el backlog
  gestionado, no con una vía cumplida.
- **Sustituye a:** la política implícita de los ADR 0052, 0056, 0058, 0060, 0064 y 0065, que decidían
  caso por caso.

## 1 · El defecto que este ADR corrige

Seis releases seguidos decidieron su número **después** de ver el resultado. Eso permitió dos cosas
que no deberían haber sido posibles:

1. **La `v4.1.0` se decidió y nunca se emitió.** El [ADR 0065](0065-r38-met-v410.md) dice «se emite
   `v4.1.0`»; `git describe` el 2026-11-06 devuelve `v4.0.3-8-g90cea82`, `Cargo.toml` dice `4.0.3` y
   el `CHANGELOG` no tiene la sección. **Una decisión escrita no es un release.**
2. **El número se elegía por la cifra, no por el trabajo.** Con la capacidad como única condición, un
   release que sube 2 puntos por renegociar umbrales habría sido `minor`, igual que uno que sube 2
   puntos por arreglar el motor.

La política se fija **antes** de medir, y el número deja de ser una opinión sobre el resultado.

## 2 · Las tres condiciones de la ronda

| # | condición | cómo se comprueba |
| --- | --- | --- |
| **C1** | capacidad de **sistema** ≥ 70 % | `python scripts/check-capacity-delta.py` (umbrales de la `v4.1.0`) |
| **C2** | `E1` cerrado: `interfaces_de_primera` ≥ 0,60 | `python scripts/compute-capacity.py` |
| **C3** | `ttft` < 150 ms **y** cascada ≤ 25,0 tokens con nota ≥ 0,60 | `examples/api-latency.json`, `examples/cascada-frontera.json` |

**C1 se mide con los umbrales de la `v4.1.0`**, no con los del ADR 0066. Es la lección de esta misma
ronda: renegociar un umbral sube la cifra **sin que el binario responda distinto**, y un release que
se numerase por esa cifra estaría premiando la definición, no el producto.

## 3 · La regla

| si… | entonces | por qué |
| --- | --- | --- |
| C1 **y** C2 **y** C3 | **`v4.2.0`** | tres capacidades nuevas demostradas: es un minor de verdad |
| ≥ 32 de 48 tickets cerrados y falla alguna condición | **`v4.1.1`** | trabajo real, pero ninguna capacidad nueva completa |
| < 32 de 48 tickets cerrados **o** `E1` sin cerrar | **`v4.0.4`** | parche: instrumentos y deuda, sin capacidad nueva |

**El corte de 32 es aritmético, no estético:** 32 de 48 son dos tercios. Por debajo de dos tercios de
los tickets, la ronda no ha hecho ni siquiera la mayor parte de lo que se propuso, y llamar `minor` a
eso es contar la intención como resultado.

**`E1` sin cerrar bloquea el `minor` aunque el resto esté cerrado**, porque `interfaces_de_primera` es
el único ítem de la tabla que **solo depende de escribir software** y el de mayor peso recuperable
(0,07). Un `minor` que no mueve el cuello de botella que el propio plan señala es un cambio de nombre.

## 4 · El caso de la `v4.1.0` que nunca existió

Este ADR no la crea retroactivamente, y la razón importa: **una etiqueta puesta hoy sobre un commit de
ayer afirmaría que ese commit pasó la puerta de hoy**, y no lo hizo — la puerta de entonces tenía 30
pasos, no 36, y no comprobaba R46–R50.

Lo que sí se hace es **declararlo** en el `CHANGELOG` y en este ADR, que es lo que la Regla 11 pide: la
cifra que se publicó sigue siendo válida (64,74 % se midió), lo que no existió es el objeto «release».
La etiqueta que se cree en esta ronda será la de **esta** ronda, sobre el commit que sí pasa la puerta
de 36 pasos.

Queda así un hueco declarado entre `v4.0.3` y la siguiente etiqueta, y el hueco está escrito. Un hueco
documentado es una decisión; uno silencioso es un olvido.

## 5 · Lo que este ADR **no** hace

- **No** cambia las once reglas del ADR 0040 ni las cinco del ADR 0068.
- **No** relaja la R38: sigue exigiendo +2,00 puntos **de sistema** por release. La política decide el
  número; la R38 decide si hay release.
- **No** autoriza a emitir con el árbol sucio ni con la puerta en rojo. `tag-release.sh` sigue
  negándose, y sus cuatro condiciones no se tocan.

## 6 · Comprobación

```text
$ python scripts/check-capacity-delta.py
  delta del SISTEMA     +0.00 puntos  (minimo 2.00)
  delta de DEFINICION   +5.54 puntos  (no cuenta para R38)
  NO cumple: faltan 2.00 puntos de sistema.

$ bash scripts/tag-release.sh --check
  (se niega: la versión de Cargo.toml no tiene sección en el CHANGELOG)
```

Con el estado del 2026-11-06: C1 **no** (0,00 de sistema), C2 **no** (`interfaces_de_primera` 0,40) y
C3 **no** (`ttft` 211,7 ms). La ronda emite **`v4.0.4`** salvo que las fases 1 y 2 se completen.
