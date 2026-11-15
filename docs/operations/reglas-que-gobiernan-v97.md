# The rules, and how many actually govern · round 97

> Ticket **T79** of prompt 97 (**R145**: a rule that does not govern is executed or retired).
> **Round 97 · 15 November 2026 · `v4.3.15`.** Every number below is produced by a command; none is
> written by hand. That is round 87's lesson, where a field that was published and never read left the
> figure high.

> **Two words stay Spanish on purpose: `declaradas` and `gobiernan`.** They are not prose — R145 greps
> for them, and a translated search string does not turn the step red, it leaves it **blind** (R170.2).

## 1 · The count

| what | round 96 | **round 97** | where it comes from |
| --- | ---: | ---: | --- |
| rules **declaradas** (ceiling of the numbering) | 171 | **174** | `R0`–`R174` in `.github/copilot-instructions.md` |
| `^COMPROBACIONES_*` tuples implemented | 121 | **124** | `grep -cE "^COMPROBACIONES" scripts/check-rules.py` |
| `"--solo-` strings in the file (3 live in prose) | 120 | **123** | `grep -cE '"--solo-' scripts/check-rules.py` |
| `--solo-*` flags **registered and dispatched** | 118 | **121** | `python scripts/cuenta-reglas.py` |
| **gate invocations through `regla_con_hueco`** | 50 | **53** | `grep -c "regla_con_hueco " scripts/verify.sh` |
| `check-rules.py --solo-*` invoked **directly** by a step | 68 | **70** | `python c:/tmp/cuenta-reglas-97.py` |
| **checks the gate runs** (12 basic + 121 flags) | 130 | **133** | 12 + 121 |
| **green today** | 50 of 50 | **53 of 53** | `python c:/tmp/todas-las-reglas-p96.py` (11 s) |

**Three checks were added and none was retired**: 130 → **133**. The three new rules **are not
declared, they govern** — each has its flag, its step in the gate and its demonstrated red.

| rule | step | flag | red that demonstrates it |
| --- | ---: | --- | --- |
| **R174** · a software route closes with a date and a criterion | **150** | `--solo-ruta-con-fecha` | a route without `fecha`, a route without `que_pasa_si_falla`, a criterion below 18 of 22 |
| **R172** · a composition cannot lose what its cells already get right | **151** | `--solo-composicion-preserva` | a strategy without `destruidos`, a denominator declared after measuring, a regressive one wired |
| **R173** · the pool declares which models it is, and its ceiling travels beside it | **152** | `--solo-pool-heterogeneo` | two quantisations of one model counted as two cells, a cell without `sha256`, a ceiling left out |

**Twenty-eight reds demonstrated and restored** in `scripts/rojo-reglas-v97.py`, four of them for the
three rules above. A check that has not been seen failing is not a check (R1).

## 2 · The two defects this census found in instruments that were already green

Both are the same class — **an instrument reading the wrong thing** — and neither could be seen from the
gate, because green looks the same either way.

### 2.1 · The three new rules governed in the gate and did not exist for an agent

`.github/copilot-instructions.md` stopped at **R171**. R172, R173 and R174 were implemented, had their
steps and their reds, and were published in `docs/operations/reglas-p97.md` — **and the file this
repository puts in front of an agent had never heard of them.**

That is precisely what ADR 0040 exists to prevent, in the ADR's own words: *"an instruction that only
exists in an external prompt is not seen by a new agent"*. The gate checks the tree; **it does not check
that the rule book is complete**, and nothing did — `grep -c copilot-instructions scripts/check-rules.py`
returned **0**.

Fixed in this phase by writing the three lines into the file, each with its step number. The gap is
published rather than silently patched because **the same gap can reopen next round** and the only
defence is that the next census looks for it.

### 2.2 · R51 and R55 had been reading round 82's closure for fifteen rounds

`registro_de_cierre_mas_reciente()` picks the **highest-numbered** `examples/round-closure-v*.json`. The
highest was **`v82`**. Rounds 83 to 97 never emitted theirs, so:

```text
$ python scripts/check-rules.py --solo-cierre
  . cierre: 60 tickets, 58 cerrados, 2 falsados 0 con ADR ... 0 prohibidos
$ python scripts/check-rules.py --solo-horas
  . horas: 60 tickets ejecutados con estimado, real y desvio
```

**Sixty tickets, and the round had not written any of them.** Both rules were green, correct and
irrelevant. This is R159 — *an artifact that exists and is not read has measured nothing* — **in its
mirror form: an artifact that is read and belongs to another round**. The defence was already written
into the code fifteen rounds ago (the function picks by number, not by name); what was missing was
somebody emitting the artifact, and nothing checked that anybody did.

Fixed by `scripts/cierre-v97.py`, which emits `examples/round-closure-v97.json` from the ledger of the
round. **The two rules needed no change**: they already choose by number, so they now read round 97's.

| after the fix | figure |
| --- | ---: |
| tickets in the closure record | **82** |
| closed / falsified / with ADR | **74 / 4 / 4** |
| prohibited states | **0** |
| estimated hours | **59,0 h** |
| real hours (measured in git) | **13,03 h** |

## 3 · What does not govern, and it is not a defect

Of the 174 declared, **121 have an implementation** and **133 checks run**. The rest are not rules left
undone: they are **prose rules**, satisfied by construction or impossible to automate without a person.

| class | example | why it is not automated |
| --- | --- | --- |
| **declarative** | R0 (objective set in fire), R82 (superiority is by construction) | a definition, not a check: it is read |
| **human criterion** | R125 (the system does not set the human label) | checking it would require setting it, which is what it forbids |
| **arithmetic already executed** | R133 (the condition is derived by running the formula) | the artifact runs it, not a `grep` |
| **a cap the gate already imposes** | R25 (at most fifteen open) | `--solo-backlog` checks it, at **9 of 15** |

## 4 · The counter, tested in both directions

1. **Adding a check raises the number.** R172–R174 were added one at a time: the `regla_con_hueco`
   count went **50 → 53**, the flags **118 → 121**, the checks **130 → 133**, and the steps **149 → 152**.
2. **The number cannot rise without the gate.** `count-tests.sh` aborts if `STEP_TOTAL` does not match
   the `section` invocations, so a flag without its `section` does not raise the figure: it breaks it.

**The four figures travel together: 152 / 147 / 145 / 140.**

## 5 · How it is reproduced

```bash
grep -cE "^COMPROBACIONES" scripts/check-rules.py     # 124
grep -cE '"--solo-' scripts/check-rules.py            # 123
grep -c "regla_con_hueco " scripts/verify.sh          # 53
python scripts/cuenta-reglas.py                       # 121 banderas, 0 colisiones
python c:/tmp/todas-las-reglas-p96.py                 # 53/53 en verde, 11 s
python scripts/cierre-v97.py                          # el registro de cierre de la ronda
```

**`cuenta-reglas.py` also checks for collisions**, and there are **0**: each flag dispatches its own
check. That guard exists because in round 94 a new rule reused an old flag, the dictionary kept the last
one, the step count rose and **the number of rules executed did not**.

---

*Rules · round 97 · T79 · 174 declared · 121 flags · 133 checks · 53 gate invocations · 53/53 green.*
