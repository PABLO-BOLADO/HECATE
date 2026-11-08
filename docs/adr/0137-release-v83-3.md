# ADR 0137 · Release de la ronda 85: `v4.3.3`

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 85
- **Reglas**: R2, R4, R11, R38, R86

## La decisión

La ronda 85 se publica como **`v4.3.3`**, no como `v4.4.0`.

## Por qué, con las tres cifras

R38 exige **Δ ≥ +2,00** frente al release anterior. `check-capacity.py` da **70,38**, el mismo valor
que `v4.3.2`. Δ = **0,00**.

| cifra | valor | ¿cuenta para R38? |
| --- | ---: | --- |
| capacidad de esta ronda | **70,38** | sí |
| capacidad de `v4.3.2` | **70,38** | sí |
| **Δ** | **0,00** | **no cumple** |
| proyección con el eje recableado | 70,50 | **no** — es una proyección |

## Por qué la palanca no entra en la fórmula

La ronda 85 mide una palanca que **funciona** (+6 tareas sobre 140, `p = 0,0352`, potencia 0,989, y
el efecto vive en los dos bancos). Y **no la recablea** en la fórmula de capacidad.

El motivo no es prudencia: es que **medir y calificar en la misma ronda es exactamente el defecto que
R38 existe para impedir**. Un sistema que sube su nota con una palanca que él mismo acaba de medir no
ha demostrado nada — ha movido el instrumento. La fórmula se recablea en la ronda 86, con la palanca
ya congelada, y entonces el Δ se podrá leer.

Esto es la lección del prompt 62 aplicada al revés: allí el bar estaba en el código y no en los
documentos; aquí la palanca está en el código y **todavía no** en la fórmula, y ese hueco se declara
en vez de rellenarse.

## Qué viaja en `v4.3.3`

| artefacto | qué es |
| --- | --- |
| `python/hecate/runtime/agregacion.py` | `fusion_conclusion` + `sintesis_por_tipo` + `TIPOS_INDIVISIBLES` |
| `scripts/measure-fragmentos-v85.py` | el medidor, con los cuatro controles |
| `examples/fragmentos-v85.json` | las cifras, con el desglose por banco y por tipo |
| `docs/adr/0136-synthesis-by-type.md` | la decisión |
| `docs/benchmarks/fragmentos-v85.md` | la medición |
| pasos 86–88 del gate | R105, R106, R107 |

## Versionado

`Cargo.toml`, `CITATION.cff`, `pyproject.toml`, `examples/metrics.json` y `CHANGELOG.md` suben a
**`4.3.3`**. El siguiente declarado sigue siendo `4.4.0`, que es donde el Δ tiene que cruzar +2,00.

## Lo que esta decisión **no** dice

- No dice que la tesis se haya demostrado. La cobertura sigue en **4,90** frente a **13,07** del
  router: el tejido gana **coherencia** y pierde **cobertura**, y las dos cosas son ciertas.
- No cierra la versatilidad: 0 categorías de 2, porque el pool tiene un solo `Specialist` y el
  segundo está bloqueado por hardware (R85, ADR 0113).
- No cierra la capacidad sola-tejido: 4 de 9 tareas discordantes, `p = 1,0000`.
