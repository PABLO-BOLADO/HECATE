# Handover · round 98 → round 99

> Base `v4.3.15` (`2a3e7ef`) → release **`v4.3.16`**. Capacity opens at **69,27** and closes at
> **69,27**. Every figure below is produced by a command; the count comes from
> `rounds/v98/ledger.json` (`scripts/prompt-final-v98.py`), not from memory.

## 1 · The figure, in one line

**69,27 · Δ system −2,38 · R38 asks for 70,92 · missing 1,65 · no minor.**

## 2 · What round 98 closed, and does not get measured again (R14)

| what | figure | where |
| --- | ---: | --- |
| the scope of the composition's cost | **22 of 140 = 0,1571** | `examples/coste-con-alcance-v98.json` |
| the composition stops destroying hits | **3 → 0** | `examples/preservacion-v98.json` |
| the base the binary cannot choose | **15 of 22**, threshold **19** | `examples/base-que-el-binario-puede-elegir-v98.json` |
| withdrawing a category does not raise coverage | **0,8571 unchanged** | `examples/cobertura-denominador-v98.json` |
| the language is measured by what is written | self-test **0,072993 → red** | `examples/idioma-v98.json` |
| the four axes, with their resolution | Σ = **1,2727 < 2,00** | `examples/resolucion-ejes-v98.json` |

**None of these is re-measured in round 99 without reopening its ADR.** Round 98 measured them, they
are published with their tables, and a falsification that is re-run is not a falsification.

## 3 · What is open, with owner, date and closing criterion

| # | what | owner | date | closing criterion | price |
| ---: | --- | --- | --- | --- | ---: |
| 1 | **The translation lotes** (3 remain) | the agent | rounds 99–101 | a whole lote with an **identical multiset** of numbers (R170.3) | **375,8 h** |
| 2 | **The blind sheet of `creatividad`** (R125) | **the person** | round 99 | 20 rows signed and the ingester accepts them | 15 human minutes |
| 3 | **`versatilidad`** | the agent | round 99 | **1 of 2** required categories won; today **0** after seven rounds | — |
| 4 | **The calibration of the judge** | the agent | round 99 | an inference backend listening and the pool models on disk | 140 generations |
| 5 | **Route B · a model of a family absent from the pool** | the agent | round 99 | **≥ 1 of the 71** resolved with `p < 0,05` — the minimum detectable is **31** | 140 generations + download |
| 6 | **The hardware purchase** (condition B) | **the holder** | no date | an explicit decision; it crosses R38 and not condition A | **360 USD** |
| 7 | **The Docker lab** | the owner | no date | `docker compose up` with two nodes and `test-failover.sh` green | hardware |
| 8 | **ARM64** | the owner | no date | `cargo build --target aarch64-unknown-linux-gnu` green | hardware |
| 9 | **R28 · the release is emitted with the backlog managed** | the agent | round 99 | a check that reads the backlog from the decision artifact | — |

**Nine open of the fifteen allowed** (R25). **Three of them are not the agent's**: item 2 is a
person's, item 6 the holder's, and items 7 and 8 need a second machine. The agent's real queue is
**five items**.

## 4 · The generations, declared against executed (R166)

| what | declared | executed | returned |
| --- | ---: | ---: | ---: |
| phase 6 · the calibration of the judge | **140** | **0** | **140** |
| phase 3 · the conditional activation in the binary | **60** | **0** | **60** |
| margin | 40 | **0** | 40 |
| **total** | **240** | **0** | **240** |

**Zero of 240 executed, and the cause is not the budget**: the calibration and the binary measurement
need an inference backend listening and the pool models on disk, and the `.pt` files in the repository
are the **NCM** — the compressor, not the pool. Both close `propuesta_con_ADR` with their literal
command.

**Two rounds in a row have returned their whole budget for the same reason** (97 returned 178 of 460;
98 returned 240 of 240). That is a pattern and it has a name: **there is no inference backend in this
tree**, and until there is, every generation-based ticket will close without running. Round 99 should
either stand one up or stop scheduling work that needs it (R124, R150).

## 5 · The decision round 98 leaves to the holder, and does not take

**Buy the two nodes or not.** They cross R38 (**72,6033 ≥ 70,92**, slack **+1,6833**) and **do not**
cross condition A of ADR 0061 (**72,6033 < 80,00**, 7,3967 short). The price is **360 USD**, which is
**108 USD/point**. It is elevated for the **fifth** time, and the difference from the previous four is
that the elevation now comes with the software route closed: the best wireable composition reaches
**70,0492** and the software ceiling is **71,5603**, which is **1,0430 below** the hardware.

**Winning the minor does not win the comparison.** That sentence is the whole of what the round adds
to the decision.

## 6 · The first sentence of prompt 99

> **«The tissue stopped destroying what its cells got right — 3 hits lost is now 0 — and it still
> does not pay: 54,028 tokens against a threshold of 51,03, and the base that would make it convert
> cannot be wired because the contract does not carry a per-answer confidence. The question for 99 is
> not whether the composition preserves — it does — but whether a base the binary can actually choose
> can be added without a backend that does not exist yet.»**

**And with it, the two numbers that make it a question and not a wish:** the token threshold with 18
of 22 is **51,03** and the reading that governs gives **54,028** — three tokens over —, and the best
wireable base reaches **15 of 22** where the crossing needs **19**.

## 7 · What must not be repeated

1. **A control that exists and does not govern.** Round 98 found three: `el_numero_que_la_compra_daria`
   was absent from the artifact and the R171 check read it as an empty dict, so the sentence the rule
   exists to force **was skipped in silence**; `cierra-fase-v98.py` lowercases the state and compares
   it against a list with uppercase, so **no phase with a `propuesta_con_ADR` could be closed with the
   tool that exists to close it**; and **R28 was governed by nothing** — `git grep` returned 0.
2. **A red that proves nothing.** The R171 demonstrator mutated `dos-condiciones-v97.json` while the
   rule reads the round's own artifact, and wrote prose into `0217` while the round declares `0141`
   translated. Five reds were being reported about a file the rule **never opens**.
3. **A book that disagrees with its acts.** The ledger marked phase 2 `cerrado` with **twelve tickets
   still `abierto`**, and `check-fase.py 2` passed green because it reads the act. Both tools said the
   round was fine and the book was wrong.
4. **A phase pushed twice.** `gate-worktree.sh --push` runs the gate **twice** — once in the worktree
   and once in the `pre-push` hook. Its own header says `git push` alone is the single-run path
   because, with a clean tree, **the clean tree is the commit**. Two phases of this round paid ~80
   minutes of duplicated gate because nobody read the header.
5. **An unqualified difference.** P1's predicted 47,797 subtracted **words** from **tokens**. Both
   numbers are published, the difference is stated, and the mechanism is not blamed for the arithmetic.
6. **A number typed into a closing block.** `prompt98-final.md` is generated by
   `scripts/prompt-final-v98.py`, which reads the ledger; round 97 published «74 closed · 4 falsified»
   against a ledger of 82.

## 8 · The three sentences round 98 adds to the diagnosis

1. **Scoping a cost correctly is not the same as paying it.** The over-penalisation was real — 0,7099
   points between the uniform and the scoped reading — and correcting it moved the figure from 69,9970
   to 70,7069 with 17 of 22, which still does not cross.
2. **The composition preserves and does not convert enough, and both gaps are published.** 0,87 points
   because the base cannot be wired; 0,05 points because the cost exceeds the threshold. Either alone
   would have been enough.
3. **A round that returns its whole budget and publishes its figure is worth more than one that spends
   it on a number it cannot check.** Two in a row is a pattern, and the pattern is named above.
