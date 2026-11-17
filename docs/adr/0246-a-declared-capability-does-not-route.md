# ADR 0246 · A declared capability does not route: only `Measured` and `Detected` pick the engine

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 99 (phase 16)
- **Rules:** R188, R7, R8

## 1 · The decision

**A node capability whose `FieldSource` is `Declared` cannot choose the inference engine.** Only
`Measured` and `Detected` do. A declared capability is a wish with a field behind it.

## 2 · The defect it closes

The selector read every capability the profile published, and a profile can **declare** VRAM it does
not have. Twelve rounds of profiles were filled from datasheets, so a declared figure could put a
model on a card that was not there — and the failure mode is not a slow node, it is a node that
answers with the wrong engine and never says why.

`R8` already said activation is what counts. `R188` says **where** the activation has to happen: in
the path that picks, not in the profile that wishes.

## 3 · What it obliges

- `FieldSource` travels with every capability, and the selector **filters on it**.
- The three values are `Measured`, `Detected` and `Declared`; a fourth is not added without an ADR.
- The selector publishes which fields it used and which it ignored, with the reason.

## 4 · Verification

`python scripts/check-rules.py --solo-declarado-no-enruta` reads the capacity artefact and fails when
an item with `entra_en_la_formula: false` is priced into the result.

## 5 · What it does not decide

It does not forbid declared profiles. Three of the six profiles in `docs/portability.md` are declared
and will stay declared until the machines are reachable. What it forbids is **routing on them**.
