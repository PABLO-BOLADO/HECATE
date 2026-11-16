# ADR 0243 · The book of works is split in two, because R132 has a ceiling of ninety tickets and says what to do about it

- **Status:** accepted
- **Date:** 2026-11-16
- **Round:** 99
- **Supersedes:** nothing. Implements R132 (ADR 0164) and R131 (ADR 0163) over the book of round 99.

## The decision

**Round 99 is recorded in two books of works, not in one.**

| book | path | phases | tickets | closed phases | `siguiente_fase` |
| --- | --- | ---: | ---: | --- | ---: |
| the silicon half, which the gate reads | `rounds/v99/ledger.json` | 11 (10–20) | 88 | 10, 11, 12, 13 | 14 |
| the language half, carried | `rounds/v99/ledger-idioma.json` | 10 (0–9) | 88 | 0, 1 | 2 |

**The gate keeps reading the highest `rounds/v<N>/ledger.json`, which is unchanged.** The second book
is opened by `scripts/check-constancia.py --libro`, and that command runs inside `preflight.sh`, so a
second book that stops being true turns the next commit red instead of sitting in the tree unread.

## The defect that forced it

The single book published **176 tickets in 21 phases**, and it broke two rules at once — both of them
counted over the file, so both were green until the file grew:

```text
$ .venv/Scripts/python.exe scripts/check-rules.py --solo-techo-tickets
  x regla 132: 176 tickets pasa del techo duro 90: la ronda se parte con ADR

$ .venv/Scripts/python.exe scripts/check-rules.py --solo-orden-fases
  x regla 131: el orden de fases no es monotono
      fase 10 cerrada despues de una abierta
      fase 11 cerrada despues de una abierta
      fase 12 cerrada despues de una abierta
      fase 13 cerrada despues de una abierta
```

**And the book said both things at once.** `tickets_declarados` was `176` while its own
`nota_de_conteo` read *«88 tickets, techo 90 (R25)»*: the note described the language half and the
field described the sum. That is R123 inside the book of works — a concept, two figures — and it is
the same defect the round spent its whole first half chasing in the language control.

## Why splitting is the honest fix and not an evasion

R132 does not merely forbid passing 90: **it prescribes the remedy in the same sentence**, *la ronda
se parte con ADR*. Splitting is therefore compliance, not a way around the check. What would be an
evasion is the alternative that was available and was not taken: **lowering the ceiling, or raising
it to 176 in the same commit that needed it.** Neither happened — `TECHO_TICKETS = 90` is untouched,
and this ADR is the one R132 asks for.

The second book is also not a way to hide work: the two books together hold **exactly the 176 tickets
that the prompt declared**, and the split is stated with its counts in `docs/operations/cadencia-v99.md`.

## What the split also fixed

Six tickets were `cerrado` while citing an artefact that **does not exist on disk** — the class of
defect R129 exists to catch, and the reason the sweep ran before the gate:

| ticket | cited | now cites | and its command |
| --- | --- | --- | --- |
| **T11** | `examples/idioma-v99b.json` | `examples/idioma-v99.json` | `python scripts/idioma-v99.py --censo` |
| **T118** | `docs/operations/velocidad-v99.md` | `docs/operations/silicio-v99.md` | `python scripts/velocidad-v99.py` |
| **T134** | `docs/operations/composicion-v99.md` | `examples/composicion-v99.json` | `python scripts/check-rules.py --solo-composicion-preserva` |
| **T143** | `examples/npu-v99.json` | `examples/silicio-v99.json` | `python scripts/silicio-v99.py --json` |
| **T145** | `examples/npu-v99.json` | `examples/silicio-v99.json` | `python scripts/silicio-v99.py --json` |
| **T146** | `examples/npu-v99.json` | `examples/silicio-v99.json` | `python scripts/silicio-v99.py --json` |

Three of the six cited **`scripts/npu-v99.py`, which does not exist anywhere in the tree**. The NPU
measurement was real — `Intel(R) AI Boost`, four probes, `medible: false` — and it lives in the `npu`
block of `examples/silicio-v99.json`, written by `scripts/silicio-v99.py`. The tickets now point at
the file that exists and the command that produces it. **A ticket whose command was invented is an
orphan with a receipt** (R29).

## Why the silicon half is the book the gate reads

Because it is the half that is **closed**, and the gate's job is to govern what is published. The
language half stays open at `siguiente_fase: 2` and is not published as closed. Putting the open half
where the gate looks would have meant either closing it without doing it — the defect the whole round
is about — or leaving the gate's book permanently red.

**Nothing about the language debt is hidden by the split.** It is published with its price in
`examples/alcance-idioma-v99.json`, which recounts the repository with `git ls-files` on every gate
run (R180).

## The cost, stated

- **Two files to keep true instead of one.** Paid for by `check-constancia.py --libro` in the
  preflight: the second book cannot drift in silence.
- **`scripts/check-fase.py <N>` reads the book of the highest round**, so it wants the phase of the
  half being closed. Closing a language phase means closing it against `ledger-idioma.json` by hand.
  Named here so the next round does not discover it in the middle of a push.
- **The cadence document carries two tables.** One row per phase of each book, labelled `Fase` and
  `Idioma` so the counters in steps 105 and 106 cannot confuse them.

## What would reopen this

**If a round is ever split again without an ADR, this decision does not cover it.** R132 already says
so. And if the language half closes, its book is merged back into `rounds/v99/ledger.json` only when
the *combined* count still fits under 90 — which, at 88 + 88, it does not.
