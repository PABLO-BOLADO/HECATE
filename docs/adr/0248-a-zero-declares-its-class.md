# ADR 0248 · A zero declares its class: `por_construccion`, `retirado_por_su_control`, `medido_y_cero`

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 100 (phase 2)
- **Rules:** R190, R121, R168

## 1 · The decision

**Every formula item at `0,0000` publishes `clase_del_cero`, and a zero that cannot move is excluded
from every collectable ceiling and named.** The three classes are:

| class | meaning | may it be collected? |
| --- | --- | --- |
| `por_construccion` | the numerator is zero by design | no, without a new bench |
| `retirado_por_su_control` | the negative control refuses the signal (`R121`) | no, and its weight is **not** redistributed |
| `medido_y_cero` | measured, and it came out zero | **yes**, and it is the only one |

## 2 · The defect it closes

The board published **three zeros that look identical** in a table and mean three different things:
`cobertura_coste` (4,00 of margin that does not exist), `coherencia` (3,00 withdrawn by its control)
and `versatilidad` (2,00 that can be collected). Added up they made **7,00 points of false ceiling**,
and the only zero that can move was the smallest of the three.

**Ten rounds were spent looking at a table where the collectable item and the impossible ones were
printed in the same typeface.**

## 3 · What it obliges

- The artefact publishes `techo_total`, `margen_excluido`, `excluidos_del_techo` and
  `techo_alcanzable`, with the excluded ones **named**.
- A `retirado_por_su_control` item contributes **0** and its weight does **not** move to the others.
- The class is written before the round that measures it, not after seeing the result.

## 4 · Verification

`python scripts/auditoria-v100.py --ceros` and
`python scripts/check-rules.py --solo-clase-del-cero`. The check was demonstrated red by removing the
class from one zero and watching it fail.

## 5 · The measured result

Round 100 published: gross ceiling **29,56**, excluded **7,00** (`cobertura_coste` 4,00 +
`coherencia` 3,00), collectable **22,56**. The collectable ceiling is 23 % smaller than the one the
previous round published.
