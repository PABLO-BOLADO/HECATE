---
id: 0265
title: The formula reads the round from the tree, not from a constant
status: accepted
date: 2026-11-19
round: 103
rules: [R11, R123, R159, R211]
supersedes: null
superseded_by: null
---

# 0265 · The formula reads the round from the tree, not from a constant

## The mechanism, in the title (R169)

**`scripts/compute-capacity.py` carried `RONDA_ACTUAL = 94` written by hand while the tree was at
`v4.3.20`, round 103.** One constant answered two different questions — which artifact to read, and
how old an item is — so when the tree advanced nine rounds and the constant did not, every item
measured in round 94 published `antiguedad: 0`: **nine rounds short**, in the direction that hides
old sources.

The mechanism now: **two constants where there was one.**

- `RONDA_DE_LA_MEDICION = 94` — the round the contract artifacts come from. Pinned on purpose:
  `calidad-banco-v94-analisis.json` and `throughput-v94.json` describe the round-94 contract, and
  R123 says a superseded artifact is marked, not deleted. It moves only when a new measurement lands.
- `RONDA_VIGENTE` — **derived** from `examples/ronda-vigente.json`, written by
  `scripts/ronda-vigente.py` from `Cargo.toml` and the release-decision ADR that names that exact
  version. `None` when it cannot be derived; then `antiguedad` is `0` and the JSON says
  `antiguedad_conocida: false`, so nothing falls back to a stale number.

## The before and the after, with the command

```
$ grep -nE 'RONDA_ACTUAL\s*=\s*[0-9]' scripts/compute-capacity.py     (before)
302: RONDA_ACTUAL = 94

$ grep -nE 'RONDA_ACTUAL\s*=\s*[0-9]' scripts/compute-capacity.py     (after)
            (no output)

$ python scripts/compute-capacity.py --json     (before)
"capacidad": 70.44, "ronda_actual": 94

$ python scripts/compute-capacity.py --json     (after)
"capacidad": 70.44, "ronda_actual": 103, "ronda": 94
```

## Why the figure did not move, and why that is the point

Comparing the 25 items against the frozen opening artifact on `estado`, `aporta`, `margen` and
`fuente`: **0 of 25 changed.** Capacity is **70,44** on both sides, weight sum **1,00**
(`docs/operations/reloj-de-la-formula-v103.md`).

`antiguedad` and `stale` do not enter the capacity sum; they only feed `margen_por_antiguedad`. That
is exactly why the constant could be wrong for nine rounds without any figure looking wrong — **a
number no total depends on is a number nobody checks.**

The consequence is published rather than softened: with `ANTIGUEDAD_STALE = 3`, **all 25 items are
now `stale`**, because the freshest measurement (round 94) is nine rounds old. The previous reading,
where eight items looked fresh, was an artifact of the stopped clock.

## The cost

**0 generations.** This is instrumentation: no model was called, nothing was re-measured. The round
declares 40 generations and spends all of them in T43, the `confianza` probe, which is a different
question.

## What the gate does with it

Rule **R211** (step 191) refuses the literal, demands `examples/ronda-vigente.json` with a positive
round whose version equals `Cargo.toml`, demands that round has a ledger, demands
`compute-capacity.py --json` publishes the same `ronda_actual`, and refuses any item whose
`ronda_de_medicion` is later than the current round — naming the item and both figures.

Demonstrated red: forcing `ronda-vigente.json` to `40` turns step 191 red with

```
calidad_del_banco: medido en la ronda 94 y la ronda vigente es 40 (antiguedad 0)
falta rounds/v40/ledger.json
```

and green again on restore.

## The same read governs `check-fase.py` (R211.4)

`check-fase.py` already derived its rounds from `rounds/v<N>/ledger.json` with no hardcoded round;
it now puts the round from `examples/ronda-vigente.json` **at the head** when that round has a
ledger, so the validator and the formula read the same file.

## If this decision is wrong

If a later round changes the contract (a new `calidad-banco-v<N>-analisis.json`), the fix is to move
`RONDA_DE_LA_MEDICION` to that round **in the same commit that lands the artifact**, and R159
(`--solo-contrato-de-la-ronda`) turns red if it does not. Reopening this ADR is not needed for that:
it is the constant doing exactly what it was pinned to do.
