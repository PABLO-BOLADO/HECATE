# Phase 0 · The base, the gate and the counter — closing record

> **Round 98 · PROMPT 98.** T1–T8. Rules R12, R72, R73, R124, R129, R131, R145, R152, R158, R159,
> R161, R176.
> **Zero generations.**
>
> Verification: `python scripts/check-fase.py 0`

## 1 · What the phase asked, in one line

Establish the round's baseline, demonstrate the three facts with their command, open the book of
works, census the rules, seal the seven predictions **before** measuring, prove the gate green and
prove the rule counter rises — and write the ADR that reopens the previous round's conclusion.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T1** | cerrado | `docs/operations/prompt98-baseline.md` | baseline with the thirteen figures | capacity **69,27** · `delta_sistema` **−2,38** · **152** steps · **950** docs · **218** ADRs |
| **T2** | cerrado | `docs/operations/prompt98-baseline.md` | the three facts, with their command | H1 **194,29 vs 47,797** · H2 **17 ✗ / 18 ✔** · H3 **911** |
| **T3** | cerrado | `rounds/v98/ledger.json` | the book of works | **10 phases · 84 tickets · 200 + 40 generations** |
| **T4** | cerrado | `docs/operations/reglas-p98.md` | census the 174 rules and contrast them | **179 numbers · 68 govern · 100 in the gate and not in the agent** |
| **T5** | cerrado | `examples/predicciones-v98.json` | the seven predictions, sealed | **`9a125eae…155d`** · recomputable, and shown to break if filled |
| **T6** | cerrado | `docs/operations/fase-0-closures-v98.md` | `preflight.sh` green, timed, and knowing how to fail | **4,1 s**, red with 2 failing and green once fixed |
| **T7** | cerrado | `scripts/contador-reglas-v98.py` | the rule counter rises by one | **121 → 122 → 121**, `sha256` identical |
| **T8** | cerrado | `docs/adr/0229-the-scope-of-a-cost.md` | the scope of the cost and the articulation | **0,7099 points** · 69,9970 → **70,7069** |

## 3 · T1 and T2 · the thirteen figures and the three facts

Published in full in [`prompt98-baseline.md`](prompt98-baseline.md). The three facts, **derived and
not quoted**:

```text
ablación del banco entero : 5 521,6 tok   (39,44 × 140)
  de los cuales, las 22   :     298 tok
  de los cuales, las 118  :   5 223,6 tok  (44,27 cada una)
uniforme    = 39,44 × 4,9262        = 194,29 tok  →  Δtok = −0,9094
condicional = (5 223,6 + 1 468)/140 =  47,797 tok  →  Δtok = −0,1995
diferencia                          =             +0,7099
```

**H2 reproduced to the fourth decimal**, and the margin it leaves is the number the round has to
live with: **0,0596 points**. It is said at the opening, not at the close.

## 4 · T3 · the book of works, with a generator that exists

**The prompt asks `estado-ronda.py --iniciar 98 --fases 10 --tickets 84`. That script is read-only
and has been for five rounds** (94, 95, 96, 97, 98) — its docstring says *"No escribe. No cierra
fases. No decide"* and its only arguments are `--ronda` and `--json`.

The tree already carries the generic generator round 96 left behind, `scripts/inicia-ledger.py`,
which takes the plan **as data**. The round-98 plan was added to it, and its own `_validar()` refuses
to write a book whose three integers do not add up:

```text
$ .venv/Scripts/python.exe scripts/inicia-ledger.py --ronda 98
escrito rounds\v98\ledger.json
fases 10 · tickets 84 · generaciones 200 + 40
```

**The split is exact this round**, unlike round 97: `8+8+12+10+8+8+8+8+8+6 = 84` over ten phases that
are actually written.

## 5 · T4 · the rules, and the two counts that matter

Published in full in [`reglas-p98.md`](reglas-p98.md), **generated** by `scripts/reglas-p98.py` and
not typed.

| what | figure |
| --- | ---: |
| rule numbers `R0`–`R178` | **179** |
| **govern** (their flag is invoked by the gate) | **68** |
| flags the gate invokes | **70** |
| `regla_con_hueco` invocations | **53** |
| **in the gate and not in the agent** | **100** |
| in none of the three | **31** |

**Two things this census found in its own instrument, and both were wrong before they were right:**

1. **The first version counted 132 governing.** It marked as "governs" any rule with a
   `regla_<n>_` function. **A check that is written and never invoked does not run**, and counting it
   as governance is R159 — an artifact that exists and is not read — applied to code. The chain is
   now followed end to end: invoked flag → dispatched tuple → labels → rule numbers. **68.**
2. **The 100 that live in the gate and not in `.github/copilot-instructions.md`** are the round-97
   finding at scale: the gate checks the tree, the instruction file is what a new agent reads, and
   **nothing checks that the two agree**.

## 6 · T5 · the seal, and the proof that it covers what it says

`examples/predicciones-v98.json` is sealed at
**`9a125eae1ba17b5ab81db316c3e4abad2d86c7c10b1a9407030d29f0e1f6155d`**, recomputable with the
canonical serialisation the file declares.

**And the seal was shown to break if the verdict is written inside it**, which is the round-97 lesson
applied to the round-98 seal:

| variant | `sha256` | |
| --- | --- | --- |
| as sealed | `9a125eae…155d` | matches the published one |
| with P1's verdict filled **inside** the sealed file | `a3800693…8e7c` | **breaks it** |

The verdict therefore lives in `examples/predicciones-v98-resultado.json`, which **cites** the seal.

## 7 · T6 · the gate green, timed, and knowing how to fail

```text
$ bash scripts/preflight.sh
  ✔ ruff check                    157 ms
  ✔ ruff format --check           175 ms
  ✔ cargo fmt --check             829 ms
  ✔ check-rules.py                538 ms
  ✔ check_metrics.py              213 ms
  ✔ audit-tickets.py             1777 ms

preflight en verde en 4085 ms (< 90 s es el criterio de P1)
```

**It was seen red first**, with two failing checks (ruff format on the two new generators), and it
went green after fixing them. A gate that has not been seen failing is not a gate.

## 8 · T7 · the counter rises by one, and the demonstration found something

`scripts/contador-reglas-v98.py` adds a check **and its flag**, measures, restores, and verifies the
restoration byte for byte:

```text
sha256 original: 6a57c76f7d5f1aec16e18a74a99cbde1be100ac3effcdabb7c319ab41e63c302
antes : 121 comprobaciones, 121 banderas
con la prueba anadida: 122 comprobaciones, 122 banderas
despues de restaurar : 121 comprobaciones, 121 banderas
sha256 restaurado: 6a57c76f...c302

el contador sube en 1, baja al quitarla y el fichero queda identico
```

**Its first version added only the tuple and the counter did not move.** `cuenta-reglas.py` counts
**dispatched flags**, not written tuples. That is the round-94 defect in its mirror form — there a
duplicated flag raised the step count without raising the rule count; here **a check with no flag
exists and nobody sees it**. Published because the R145 census counts the same thing: a rule with no
invoked flag does not govern.

## 9 · T8 · the ADR that reopens the previous round

[`docs/adr/0229-the-scope-of-a-cost.md`](../adr/0229-the-scope-of-a-cost.md), in five sections as the
ticket asks: what 97 published (**69,9970**), what it assumed (uniform over 140), what is correct
(**47,797**, conditional over 22), how much the error is worth (**0,7099**), and what is reopened
(R158: the conclusion *"it does not pay"*, **amended and not deleted**).

## 10 · The disagreements, written before the first line

[`desacuerdo-p98.md`](desacuerdo-p98.md) · **8 found, 0 blocking.** The two that matter:

- **D4** · H3's *cause* is wrong: R170's check already runs accents **and** 24 turns; what it lacks is
  **scope** (it opens 2 files of 950). This makes R177 **bigger**, not smaller.
- **D5** · **70 + 71 = 141 over 140 tasks.** The union resolves **70**; **71** is *"neither tissue nor
  router"*; the task that reconciles them is **`r05`**. The phrase *"71 tasks no cell resolves"* is
  **false by one**, and round 97's handover repeats it.

And **one erratum round 97 owes**: its phase-8 acta published *"+5 documents"* where the tree says
**+27** (923 → 950). The prompt's own **12** is right.

## 11 · What the phase does **not** do

- **It does not measure anything of the product.** The three facts are derivations of artifacts that
  already exist.
- **It does not wire anything.** R164 and R151 govern phase 3.
- **It does not move R38, condition A, or any route's criterion.**
- **It does not weaken the gate.** The steps will go **up**, 152 → **156**, when R175–R178 land.
- **It does not re-point the published tag.** D8 (`v4.3.15` one commit early) is an erratum, and round
  98 will tag at the commit that closes phase 9.

---

*Round 98 · phase 0 · T1–T8 · 0 generations · capacity 69,27 · seal `9a125eae…` · 152/152.*
