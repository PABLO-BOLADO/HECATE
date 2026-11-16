# Phase 6 · The three routes and the calibration (T55–T62) · round 98

> **Phase close.** Written in English on purpose: R170 says the repository is published in English and
> R178 counts a new Spanish document as new debt.

## The headline

**The purchase crosses the release and does not cross the purchase condition, and the round closes
without a minor.** The calibration asked for 140 generations; there is no backend to run them, so
they are **returned to the budget instead of spent**.

## T55 · The two conditions

| condition | asks for | today | with the purchase | crosses |
| --- | ---: | ---: | ---: | --- |
| **release** (R38) | 70,92 | 69,27 | **72,6033** | **yes**, +1,6833 |
| **purchase** (ADR 0061 A) | 80,00 | 69,27 | **72,6033** | **no**, 7,3967 short |

> **`72,6033` crosses the release and does not cross the purchase condition.**

Neither threshold moves. R38 is 70,92 and condition A is 80,00; lowering either is the moving target
R38 forbids under another name.

## T56 · The cost per point

| what | value |
| --- | ---: |
| the purchase | **360 USD**, 2 physical nodes |
| points it would give | **+3,3333** |
| **cost per point** | **108 USD/point** |
| slack over R38 | **+1,6833** |
| still short of condition A | **7,3967** |

## T57 · The software ceiling, republished

**71,5603**: crosses R38 by **+0,6403**, stays **1,0430 below the hardware**. The assumption is
declared and is not a plan — it is what the capacity would read if the **71 tasks that neither the
tissue nor the router solves** started being solved by the tissue alone. The pool of today does not
do that, which is why it is a ceiling.

**And the sentence that travels with any minor**: winning the minor does **not** win the comparison.

## T58 and T59 · The calibration, returned rather than spent

T58 asks for **140 generations**. **Not executed**, and the reason is concrete:

- **no inference backend is listening** in this tree, and
- the `.pt` files in the repository are the **NCM** (the compressor), **not the pool's models**.

It closes `propuesta_con_ADR` with its literal command and keeps the **0,8-point bound** published in
round 97:

```
.venv/Scripts/python.exe scripts/calibra-juez-v99.py --generaciones 140 --contrato vigente \
  --json > examples/calibracion-v99.json
```

**`medido: false`, and `generaciones` reads 0 executed of 140 declared.** R166 says a declared budget
is executed or returned; returning it is only honest if it is said in the same document, and it is.

## T60 · The four routes, with no adjectives

| route | capacity | crosses R38 | cost | reachable |
| --- | ---: | --- | ---: | --- |
| software as measured | **69,27** | no | 0 | yes |
| software, best wireable composition | **70,0492** | **no**, 0,87 short | 0 | yes |
| software, ceiling | **71,5603** | yes | 0 | **no** |
| hardware, two nodes | **72,6033** | yes | **360 USD** | yes |

The second row is this round's own failing result and it belongs in the table: **the only composition
the binary can execute reaches 70,0492 and does not cross.** An elevation that omitted it would
present a menu in which the cheap options were never tried.

## T61 · ADR 0235

`docs/adr/0235-the-decision-that-is-elevated-again.md`. **The decision is elevated, not taken**: the
agent does not buy hardware and does not simulate having it (R15, R41). This is the **fourth** time
it is elevated, and the difference is that the first three elevated it with the purchase looking
impossible; this one elevates it **known to cross the release**.

## T62 · The backlog, read and not written

`docs/operations/ticket-audit.md`, produced by `audit-tickets.py` over **155 tickets**:

| state | tickets |
| --- | ---: |
| `cerrado` | 92 |
| `falsado` | 10 |
| `eliminado_con_ADR` | 45 |
| **`abierto_con_dueno`** | **8** |
| **`huerfano`** | **0** |

**8 open with an owner and 0 orphans**, inside the limit of 15 (R25) and with R29 satisfied. The
figure is **parsed from the report**, not typed: the generator reads it, and if the report is missing
it writes `medido: false` with the command instead of a zero nobody checked.

## The eight tickets

| # | ticket | state | artifact | evidence |
| ---: | --- | --- | --- | --- |
| **T55** | cerrado | `examples/dos-condiciones-v98.json` | the two conditions | 72,6033 crosses 70,92 and not 80,00 |
| **T56** | cerrado | `examples/dos-condiciones-v98.json` | the cost per point | 108 USD/point, slack +1,6833 |
| **T57** | cerrado | `examples/dos-condiciones-v98.json` | the software ceiling | 71,5603, 1,0430 below the hardware |
| **T58** | propuesta_con_ADR | `examples/dos-condiciones-v98.json` | the calibration, measured | 0 of 140 executed; no backend, no pool models; literal command |
| **T59** | propuesta_con_ADR | `examples/dos-condiciones-v98.json` | the bound, updated | still **0,8**, `medido: false` with its command |
| **T60** | cerrado | `examples/dos-condiciones-v98.json` | the four routes | one table, no adjectives, including the failing one |
| **T61** | cerrado | `docs/adr/0235-the-decision-that-is-elevated-again.md` | ADR 0235 | elevated for the fourth time |
| **T62** | cerrado | `docs/operations/ticket-audit.md` | the backlog | 8 open, 0 orphans, read from the report |

## What this phase does not claim

- **It does not claim the purchase is a good idea.** It publishes the unit price, the two conditions
  and the ceiling, and the decision belongs to the titular (R171, condition B of ADR 0061).
- **It does not claim the calibration is unnecessary.** It claims it was **not measured**, says why,
  and leaves the bound where it was instead of moving it to look better.
- **It does not claim round 98 moved the capacity.** It closes at **69,27**, the same as it opened,
  and the two levers it tried are published as falsified and as worth zero rather than as pending.

## The defect the gate found in the control itself

The first push of this phase stopped at step 149 (**R171**) with two problems. The second one was not
in the artifact: `el_numero_que_la_compra_daria` was **absent** from `dos-condiciones-v98.json` and
the check said nothing about it. It read `datos.get(...) or {}`, so `cruza_el_release` came out false
on an empty dictionary and condition 5 — the sentence with the two figures — was skipped. A round
could publish the table and omit the only statement the rule exists to force.

The check now requires the block. And the demonstration that was supposed to prove it was worse: the
reds in `scripts/rojo-reglas-v97.py` mutated `dos-condiciones-v97.json` while the rule reads the
round's own artifact, and wrote prose into `docs/adr/0217-...` while the round declares `0141`
translated. The reds were being reported about a file the rule never opens — green evidence for
nothing. Both targets are resolved from the published artifact now, so the demonstration cannot fall
behind the rule again.

The ceiling was the same class of problem in the artifact: it restated `71,5603` from round 97. It is
computed here from `tejido` 82, `discordantes` 93 and the 0,06 weight, and reproduces `71,5603`
exactly, which is the only reason to believe the earlier figure (R133).
