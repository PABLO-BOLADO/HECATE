# ADR 0182 · Release de la ronda 90: `v4.3.8`, no `v4.4.0`

- **Fecha:** 2026-11-10
- **Estado:** Aceptado
- **Ronda:** 90
- **Relacionado:** [0159](0159-release-decision.md) (la decisión de la ronda 88), [0173](0173-release-decision.md),
  [0181](0181-techo-estructural.md), [0040](0040-non-negotiable-rules.md) (R28, R38)

## Contexto

La ronda 90 cierra con **69,85** sobre una base de **68,92**: **Δ = +0,93**. R38 exige **≥ +2,00** para
emitir un minor, y **no se alcanza**. El ADR 0181 declara el techo estructural y **no mueve el umbral**.

Queda decidir **qué se emite**. Las opciones son tres: `v4.4.0`, `v4.3.8` o nada.

## La decisión

> **Se emite `v4.3.8`.** No se emite `v4.4.0`.

| | |
| --- | --- |
| versión | **`v4.3.8`** |
| tipo | **patch** |
| capacidad | 68,92 → **69,85** (**+0,93**) |
| ¿cumple R38? | **no** (faltan 1,07) |
| ¿lo permite R28? | **sí**: release con el backlog gestionado |

## Por qué `v4.3.8` y no `v4.4.0`

**Porque el cambio no es de capacidad.** `v4.4.0` significaría «el sistema ha subido un minor de
capacidad», y esa afirmación sería falsa: ha subido 0,93 sobre un umbral de 2,00.

**Porque la ronda sí produce cambios que el operador necesita.** Un patch con contenido real no es un
trámite: la ronda **mide** tres instrumentos que mentían y publica su valor real, añade siete reglas a
la puerta, recablea `cobertura_coste` con un denominador que **reproduce** y deja el pool de 2 medido y
con ablación. Eso cambia el producto que el operador ejecuta, aunque la cifra no suba un minor.

**Y cobrar los tres instrumentos corregidos no entra en este release.** Adoptarlos costaría **−3,02** y
no se hace: es `V90-1`, con su precio escrito. La `v4.3.8` publica el valor real de los tres y sigue
leyendo el viejo, y lo dice — que es distinto de publicar el viejo sin decirlo.

**Porque la alternativa «no emitir nada» deja la corrección del instrumento sin versión**, y entonces la
cifra de la `v4.3.7` sigue siendo la única publicada, con un `cobertura_coste` medido con tres células y
un denominador que no reproduce. Publicar la corrección es parte de la corrección.

## Qué entra en `v4.3.8`

| cambio | efecto |
| --- | --- |
| `cobertura_coste` recableado a `eje-cobertura-v90.json` | 0,441031 → **0,671403**; +0,92 puntos |
| el denominador re-medido | 13,0678 → **13,3790**, el que **reproduce** |
| siete reglas nuevas en la puerta (R135–R141) | la puerta pasa a **120 pasos** |
| el pool de 2 con roles y su robustez simulada | `examples/pool-v90.json` |
| la consulta adaptativa en `hecate.runtime` | `tamano_de_consulta`, umbral 0,87, techo 2 |
| los tres items re-medidos, con su valor publicado | `calidad_del_banco` 0,5265 - `latencia_p50` 0,1472 - `tokens_por_tarea` 0,4921; **cobrarlos cuesta -3,02 y no se cobra** (`V90-1`) |
| el tablero ordenado por margen × antigüedad | `docs/operations/tablero-v90.md` |

## Qué **no** entra, y por qué

| no entra | por qué |
| --- | --- |
| R38 cumplido | no se alcanza; ADR 0181 |
| hardware | se recomienda **esperar**: la condición A del ADR 0061 está en 2 de 4 (T69–T72) |
| `calidad_del_banco` recableado | cuesta −0,154 y cambiar la base a mitad rompe la comparabilidad (`V90-1`) |
| `capacidad_solo_tejido` re-derivado | su delta es un paso de la resolución y `p` pasa a 1,0 (`V90-2`) |
| el sesgo de `cobertura_coste` corregido | exige reabrir ADR 0118 (`V90-3`) |
| el banco compuesto re-medido | son generaciones, fuera de presupuesto (`V90-4`) |
| las 21 etiquetas humanas | las pone una persona (R125) |

## Por qué no se emite `v4.4.0` «con una nota»

Se podría argumentar que el cambio es sustancial en calidad del instrumento y que la versión debería
reflejarlo. **No se hace**, y la razón es la misma que en la ronda 88 (ADR 0159): la versión es una
**afirmación sobre la capacidad**, y usar el número de versión para premiar trabajo que no mueve la
cifra convierte el número de versión en otra cosa. La ronda 88 ya emitió `v4.3.6` con Δ 0,00 por este
mismo motivo; la 90 emite `v4.3.8` con Δ +0,93 y por el mismo motivo.

## Consecuencias

- **`Cargo.toml` pasa a `4.3.8`** y los cinco documentos que citan la versión se sincronizan con
  `sync_metrics.py`.
- **La etiqueta `v4.3.8` exige `verify.sh` en verde sobre el commit publicado** (R109/R122). No se
  etiqueta sin volver a pasarla.
- **La `v3.9.0-rc1` se etiquetó sin hacerlo** y dejó cuatro tests rojos en `main`; ese es exactamente el
  error que esta condición evita.
- **El siguiente minor sigue exigiendo +2,00 desde 68,92.**

## Verificación

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py       # 69.85
.venv/Scripts/python.exe scripts/check_versions.py         # una sola versión en todo el árbol
bash scripts/verify.sh                                     # 120/120 antes de etiquetar
bash scripts/tag-release.sh v4.3.8                         # se niega si algo no cuadra
```
