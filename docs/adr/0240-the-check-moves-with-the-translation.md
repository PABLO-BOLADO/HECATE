# ADR 0240 · Translating a document the gate reads means touching its check in the same commit

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 99 (phase 1, and every lot that touches a document the gate reads)
- **Rules:** R123, R159, R170, R178, R182

## 1 · The decision

**A lot that translates a document whose text the gate looks for publishes `checks_tocados`, with the
path, the flag and `rojo_demostrado: true` for each.** And the **unique-flag count of `verify.sh` never
falls** below the floor the reach artifact publishes.

## 2 · Why: two outcomes, and the second one is the dangerous one

`scripts/check-rules.py` looks for **Spanish literals** through `_plano()`, which strips accents;
`scripts/check_metrics.py` compares **literal templates** over `README.md`, `STATUS.md`,
`docs/targets.md` and `docs/roadmap.md`. Translate any of those documents without touching its check and
there are two possible outcomes:

- **The gate goes red.** Loud, cheap, obvious. Someone fixes it.
- **The gate goes green having stopped looking.** A literal that the check greps for as a **failure
  condition** stops being found, the failure condition never fires, and the gate reports success while
  checking nothing. This is the worst of the two, and it is silent.

## 3 · The round reproduced it, on its own first document

Writing this round's budget, its table headers were translated to English — `generaciones` →
`generations`, `celulas` → `cells`, `estimado`/`real` → `estimated_min`/`actual_min` — and R124 went red
inside the minute:

```text
$ python scripts/check-rules.py --solo-presupuesto-generacion
  x regla 124: el presupuesto no tiene sus columnas
      celulas
      estimado
      real
```

That is the **benign** outcome, and it is worth keeping as the demonstration: it happened, it was seen,
it was fixed by **restoring the Spanish column names** — because they are gate literals, and §3.6 of the
round puts them next to the generation contract and the JSON keys in the list of things that are **not
translated**.

The other outcome did not happen here only because R124 checks the columns. A `grep` for a failure
string would have gone quiet.

## 4 · The floor, and why it is the count itself

The round added four rules, so the unique-flag count went from **58** to **62**. A floor written as 58
would let the next round lose those four without a word, so **the floor is what the tree has today**:
adding a rule raises it, losing one lowers it, and the gate says so.

```text
$ grep -oE 'regla_con_hueco +[a-z0-9-]+' scripts/verify.sh | sort -u | wc -l
62
```

## 5 · The proof that it bites

```text
$ python scripts/rojo-reglas-v99.py --solo R182
  . R182: verde -> rojo al romper `check tocado sin rojo demostrado` -> verde al restaurar
```

## 6 · What it does not do

It does not require every translated document to have a check. Most documents have none. It requires
that a document **whose text the gate looks for** cannot move without its check moving in the same
commit — and that the red is **demonstrated**, not asserted, because a red harness that breaks nothing
publishes "GREEN" and is believed (round 96's lesson).
