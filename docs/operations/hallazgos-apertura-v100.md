# Round 100 · opening findings — two controls that existed and did not govern

> Written at the opening of round 100, before the first translation.
> Verification: `python scripts/check-fase.py 1` and `python scripts/rojo-reglas-v100.py --verifica`.
> Neither of these defects was on the plan. Both were found while building the thing the plan asked
> for, which is the only reason they were found at all.

## 1 · R188's check did not exist in the tree

The phase-16 record of round 99 lists five rules and states that all five bite. The artefact
`examples/rojo-reglas-v99-silicio.json` agreed. **`scripts/check-rules.py` had four.**

The fifth, `_capacidad_declarada_no_enruta` (R188), had been written during round 99 and was lost in
the `git checkout -- .` that closed the round — the same command that was meant to undo a bulk
CRLF normalisation and silently took uncommitted work with it.

**Why nobody noticed:** the record was written from what the round *intended*, and the gate step
that would have run the check was also never added. Two omissions in the same place agree with each
other perfectly. The only artefact that could have caught it — the gate — was the one that was
missing.

**What was done:** the function was restored with its `COMPROBACIONES_*` tuple, its `--solo-*` flag,
and its own `section` in `verify.sh`. The gate grew by one step that the record already claimed.

**What this changes in the numbers:** the gate is **171**, not the 170 the plan promised, because
round 99 owed one step that was never counted. 165 + 6 = 171. The promised 170 is published as
**not reached** instead of removing a step so the paper matches. Removing a step to hit a promise is
the defect R110 exists to catch.

## 2 · A misspelled `--solo-*` flag returned green

`check-rules.py --solo-flag-que-no-existe` printed nothing wrong and exited **0** with *"12
comprobaciones en verde"*: an unknown flag fell through to the default set and ran the twelve base
rules instead of failing.

**A check whose name is wrong passes.** That is worse than a check that fails, because a failing
check gets fixed. Anyone who mistyped a rule name got a green line, and the rule they meant to run
never ran — which is precisely how R188 stayed missing without anybody seeing it.

**What was done:** the fallthrough was closed. An unmatched `--solo-*` now prints
`x argumento: bandera desconocida`, lists how many flags are known, and **returns 1**.

The first attempt at this fix was itself wrong: it ended in `return _falla(...)`, and `_falla`
returns `False`, and `SystemExit(False)` exits with code **0** because `False == 0`. The fix reported
a failure and signalled success. It was caught by running the command and reading the exit code
instead of reading the message, which is the only way to catch it.

## 3 · `--solo-huerfanos` was already taken

PROMPT 100 §4.2 names the flag for R193 `--solo-huerfanos`. That name has belonged to **R29** (no
orphan tickets) since round 26. Registering it for R193 would have silently replaced one rule with
another in the registry, and the last one written wins.

Both were executed to prove it: `--solo-huerfanos` answers with the ticket inventory, not with the
module census. R193 uses **`--solo-modulos-huerfanos`**, and the divergence from the prompt is
recorded in the rule's own docstring rather than papered over.

## 4 · The oracle that the new rules were checked against

Six rules, six defects injected, six restorations, recorded in `examples/rojo-reglas-v100.json`:

| rule | injected defect | exit | restored |
| --- | --- | ---: | :---: |
| R188 | the root declares `enruta_un_campo_declarado: true` | 1 | yes |
| R189 | a closed batch crosses more documents than it translated | 1 | yes |
| R190 | a zero declares a class that is not one of the three | 1 | yes |
| R191 | `cuello` is named with no utilisation table | 1 | yes |
| R192 | an arm publishes the aggregate and hides the individual | 1 | yes |
| R193 | a module carries a verdict outside the three allowed | 1 | yes |

**What this does not prove:** that the rules cover the defects nobody thought of. A demonstrated red
proves a check looks at something; it does not prove it looks at everything.

## 5 · The three-rule defect the audit census had, and the two it still has

The orphan census (R193) first reported **210 orphans**, counting *zero calls outside the defining
file*. That number was not an orphan count: `MAX_BODY_BYTES` is used three times inside `ingress.rs`
and is alive. It was a `pub`-hygiene count wearing a corpse's clothes, and `pub async fn` was
invisible to its regex — which is most of this tree.

Corrected, it publishes two classes and not one: **52 dead symbols** (zero uses anywhere) and **375
local-only** public symbols (used only where they are declared). A first pass also counted the
*mention* of `#[ignore]` inside a doc comment and published 7 ignored tests where 6 exist; the
pattern is now anchored to the attribute.

**And the census still disagrees with `metrics.json` on the Rust test count:** 1 412 declared against
1 422 collected. The 10-test gap (0,7 %) is **not localised**. It is published with its command
(`cargo test --workspace -- --list`) instead of being given an invented cause, because a plausible
story about the machine is not a measurement.

## 6 · The language census overwrites itself

`scripts/idioma-v99.py --censo` writes `examples/idioma-v99.json`. That file is a **dated artefact of
round 99** and it is also **the output of a command anyone can run at any time**. Running the ledger's
own census therefore rewrites a published figure of a closed round without asking, and the file goes
`dirty` in the tree.

It happened during this audit, and that is how it was found. The drifted numbers, before restoring:

| figure | round 99 published | re-run in round 100 |
| --- | ---: | ---: |
| documents measured | 1 013 | 1 030 |
| documents above the threshold | 942 | **943** |
| total words | 821 188 | 841 432 |
| words above the threshold | 754 357 | **757 461** |

**The debt grew by 3 104 words while the audit was writing its own findings**, which is honest and
unsurprising — audit documents are Spanish-language prose. What is not honest is that the growth
appears by silently editing a sealed artefact.

The file was restored to its committed state (`git checkout-index -f`) and the round-99 figures are
left exactly as they were published. Round 100's census will be a **new** artefact with its own date,
so the two can be compared instead of one overwriting the other.

**This is the same defect as R188's missing check in a different costume:** a number whose producer
and whose record are the same file has no way of disagreeing with itself.

## 7 · What this opening says about the round

Round 100 is not a round whose plan was too ambitious. It is a round that found, in its first hours,
**four controls that existed and did not govern** — a missing check, a flag that passed when
misspelled, a flag that was already someone else's, and a census that overwrites its own record. The
round's own subject is the audit; it would have been a poor audit that did not start with itself.
