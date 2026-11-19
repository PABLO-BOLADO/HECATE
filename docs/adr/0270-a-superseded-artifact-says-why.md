# 0270 · A superseded artifact without a written reason is red

> **Status:** accepted · **Round:** 103 · **Rule:** R217 · **Gate step:** 197 · **Generations:** 0

## 1 · The defect, with its output

```bash
python scripts/compute-capacity.py --json | grep -A3 '"superados"'
```

```text
"superados": [
  {
    "artefacto": "examples/eje-cobertura-v90.json",
    "motivo": "(sin motivo escrito)",
    "estado_que_dejo": 0.671403
  }
]
```

The formula read `superado_motivo` from the superseded artifact, did not find it, and printed a
**sentinel** in the place where a reason belongs. Two artifacts were in that state:
`eje-cobertura-v90.json` and `eje-capacidad-v87.json`.

**Empty traceability reads as «nothing happened»**, which is the opposite of what happened: v90 was
superseded because v91 covers the whole 140-task bank instead of 80, and v87 because v95 measures
over 140 instead of the 8 of its own sealed bank. Both facts were knowable and neither was written
where the formula looks.

## 2 · The decision

**Every `examples/eje-*.json` that declares `superado_por` declares `superado_motivo`**, a sentence
with its figure or its ADR. The literal `(sin motivo escrito)` is red, because it is the reader's
sentinel and not a reason.

The two reasons published now:

| artifact | superseded by | reason |
| --- | --- | --- |
| `eje-cobertura-v90.json` | `eje-cobertura-v91.json` | covers 80 tasks; v91 covers the 140 of the canonical bank with the denominator declared before measuring. The state does not change (0,6714): it is superseded **by coverage, not by figure**. ADR 0149, R179. |
| `eje-capacidad-v87.json` | `eje-capacidad-v95.json` | measured on 80 tasks (blind bank 1 only); 140 have been available since round 79, and over 140 it gives 0,5000 with `p = 1,0`. ADR 0211. |

**`eje-capacidad-v87.json` already had the sentence** in `por_que_superado`, under a different name.
The fix copies it into the field the formula reads. That is *adding a declaration*, not rewriting a
dated measurement, so R123 is respected: the artifact still says exactly what it measured.

## 3 · Why the check has two clauses

Step 197 does two different things, and both matter:

1. **Censuses** every `eje-*.json` carrying `superado_por` and requires a reason.
2. **Recomputes the formula** and requires the sentinel not to appear anywhere in its output.

The second is what makes the rule a measurement of the *product* rather than of a field. If a
superseded artifact lives outside `examples/eje-*.json` — or if the reader stops reading
`superado_motivo` — the census stays green and the recomputation goes red. Demonstrated:

```text
x regla 217: un artefacto superado no dice por que
    `examples/eje-cobertura-v90.json` publica el centinela `(sin motivo escrito)` como motivo
    la formula sigue publicando `(sin motivo escrito)`: hay un artefacto superado que el censo no
    vio, o el lector no lee `superado_motivo`
```

Green on restore, with «5 artefactos superados, todos con su motivo escrito».

## 4 · What this closes for the round

With R217 the seven rules of the round — **R211 to R217** — have each been shown red on the defect
they target before being left green. **Prediction P6 said 7 of 7 and is fulfilled.**

## 5 · What does not change

- **Capacity is unchanged at 70,43.** The superseded artifacts contribute nothing to the sum: they
  are history.
- **No weight moves**, and nothing is redistributed (R121).
- **The dated artifacts keep their measurements.** Only a missing declaration was added.

## 6 · Cost

**0 generations.** The check reads five JSON files and recomputes a formula that reads files already
on disk.
