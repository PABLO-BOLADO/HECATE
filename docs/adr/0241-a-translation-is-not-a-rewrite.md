# ADR 0241 · A translation is not a rewrite: the numeric multiset is identical and it is published

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 99 (phase 1, and every lot of phases 2–8)
- **Rules:** R123, R170, R183

## 1 · The decision

**A closed lot publishes `numeros_distintos` and `apariciones` for the original and for the translation,
`multiconjunto_identico: true`, and the command that extracted them.** If the multiset differs, the lot
is **reverted** and the reason is published.

## 2 · Why the diff is not enough

The diff of a translation is enormous and it **hides changes of figure**. A translated paragraph and a
paragraph whose `69,27` became `69,72` look the same size in a `git diff`, and `git diff -w` on a
translated document is useless because **every line changed anyway**.

So the comparison is not of text: it is of the **multiset of numbers**. `12 409` and `12 490` are both
"a number where the original had a number", and only the multiset tells them apart.

| comparison | what it catches | what it misses |
| --- | --- | --- |
| `git diff` | nothing, on a translated file | everything |
| `git diff -w` | nothing | everything |
| **the numeric multiset** | a digit that moved | a word that moved |
| the prose check (R170) | Spanish left in English | a number that moved |

**The two checks are complementary and neither replaces the other**: R170 catches Spanish that was not
translated, R183 catches a figure that was translated too faithfully.

## 3 · Three numbers, not one boolean

The round-98 machinery (`_problemas_de_un_lote()`) already demanded `numeros_antes == numeros_despues`
and `multiconjunto_identico: true`. What was missing is that the round **publishes the multiset**, not
just the verdict:

- `numeros_distintos` — how many different numbers the document has;
- `apariciones` — how many times numbers appear in total;
- `multiconjunto_identico` — whether the two multisets are the same.

A boolean alone is a claim. The three numbers are a measurement, and they say **which** document was
compared and with what.

## 4 · The command travels

A multiset nobody can recompute is a claim, and this repository has already paid for a seal that could
not be reproduced (round 98's creative bank needed `separators=(",", ":")` before its `sha256` matched
the published value). So each lot declares the **literal command** that produced its numbers, for the
original (`git show HEAD:<path>`) and for the translation.

## 5 · The proof that it bites

```text
$ python scripts/rojo-reglas-v99.py --solo R183
  . R183: verde -> rojo al romper `multiconjunto_identico: false` -> verde al restaurar
```

## 6 · What it does not do

It does not judge the quality of the translation, and it cannot: it verifies that **no figure moved**.
A translation that is faithful in its numbers and poor in its prose passes R183 and fails nothing, which
is the honest limit of a machine check — and the reason the round states its debt in hours instead of
claiming the prose got better.
