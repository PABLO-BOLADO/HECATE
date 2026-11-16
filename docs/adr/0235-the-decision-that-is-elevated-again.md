# ADR 0235 · The decision that is elevated for the fourth time

- **Status:** Accepted (as an elevation, not as a purchase)
- **Date:** 2026-11-16
- **Round:** 98 (phase 6, T55–T62)
- **Rules:** R15, R38, R41, R103, R124, R166, R171, R174

## 1 · The two conditions, published together

R38 asks for **+2,00** over the base 68,92, that is **70,92**. Condition A of ADR 0061 asks for
**80 %** to buy hardware. They are two different questions and one answer does not settle both.

| condition | asks for | today | with the purchase | crosses |
| --- | ---: | ---: | ---: | --- |
| **release** (R38) | 70,92 | 69,27 | **72,6033** | **yes**, by +1,6833 |
| **purchase** (ADR 0061 A) | 80,00 | 69,27 | **72,6033** | **no**, 7,3967 short |

> **`72,6033` crosses the release and does not cross the purchase condition.**

That sentence is the whole of T55, and it is the sentence that four rounds of this repository have
failed to put in one place: the purchase looked impossible while it actually crosses the only
threshold the release sets.

**Neither threshold is moved.** R38 is 70,92 and condition A is 80,00; lowering either so the
purchase fits is the moving target that R38 forbids under another name (R46).

## 2 · The cost, per point

| what | value |
| --- | ---: |
| the purchase | **360 USD**, 2 physical nodes |
| points it would give | **+3,3333** |
| **cost per point** | **108 USD/point** |
| slack over R38 | **+1,6833** |
| still short of condition A | **7,3967** |

**108 USD per point** is published because a decision without a unit price is an opinion. And the
slack over R38 is published next to it because it is the only number that makes the purchase
*sufficient* for the release — it is not sufficient for the purchase condition, and those are
different sentences.

## 3 · The software ceiling, republished

**71,5603.** It crosses R38 by **+0,6403** and stays **1,0430 below the hardware**.

The assumption behind it is declared in the artifact and is not a plan: it is what the capacity would
read if the **71 tasks that neither the tissue nor the router solves** started being solved by the
tissue alone. The pool of today does not do that, which is why it is a **ceiling** and not a route.

**And the sentence that has to travel with the minor**: winning the minor does **not** win the
comparison, because the software ceiling is still below the hardware. A release decision that hides
that is a release decision that will be read as a claim about the tissue that the tissue cannot
support.

## 4 · The three routes, with no adjectives

| route | capacity | crosses R38 | cost | reachable |
| --- | ---: | --- | ---: | --- |
| software as measured | **69,27** | no | 0 | yes |
| software, best wireable composition | **70,0492** | **no**, 0,87 short | 0 | yes |
| software, ceiling | **71,5603** | yes | 0 | **no** |
| hardware, two nodes | **72,6033** | yes | **360 USD** | yes |

The second row is round 98's own result and it belongs here rather than buried in phase 3: **the only
composition the binary can execute reaches 70,0492 and does not cross.** An elevation that omitted
it would be presenting a menu in which the cheap options were never tried.

## 5 · The calibration: returned, not spent (R166)

T58 asks for **140 generations** to measure the judge's calibration. **It was not executed**, and the
reason is concrete rather than budgetary:

- there is **no inference backend listening** in this tree, and
- the `.pt` files in the repository are the **NCM** — the compressor — not the pool's models.

So it closes `propuesta_con_ADR` with its literal command and keeps the **0,8-point bound** that
round 97 published:

```
.venv/Scripts/python.exe scripts/calibra-juez-v99.py --generaciones 140 --contrato vigente \
  --json > examples/calibracion-v99.json
```

**The 140 generations are returned to the budget, not spent.** Declaring a budget and then not
spending it is only honest if it is said in the same document, and that is what this section is for
(R124, R166).

## 6 · The decision

**It is elevated, not taken.** The agent does not buy hardware and does not simulate having it
(R15, R41). What the agent does is put the four rows of §4, the two conditions of §1, the unit price
of §2 and the calibration bound of §5 in front of the person who can decide.

**This is the fourth round it is elevated.** The first three were elevated with the purchase looking
impossible; this one is elevated with the purchase known to cross the release. That is a different
question for the titular, and it is the only thing this round changes about the hardware.

**Round 98 closes without a minor**: capacity **69,27**, R38 asks for **70,92**, and the two software
levers of the round do not deliver — phase 3 closed falsified with its table (`70,0492`), phase 5 is
worth **0** without a signature.

## 7 · What stays open, with its owner and its price

| what | owner | worth | price |
| --- | --- | ---: | --- |
| the human signature on 20 rows | the titular | **+0,2858** | 15 minutes |
| the judge's calibration | the agent, round 99 | a **0,8** bound | 140 generations + a backend |
| the hardware decision | **the titular** | **+3,3333** | 360 USD |
| a per-answer confidence in the contract | the agent, round 99+ | makes **20 of 22** executable | one round (ADR 0232) |

**The backlog is inside its limit**: 8 open with an owner, **0 orphans**, read from
`docs/operations/ticket-audit.md` rather than written by hand (R25, R29, R161).
