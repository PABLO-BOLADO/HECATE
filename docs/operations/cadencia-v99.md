# Push cadence · round 99 · the silicon half, and the book that had to be split

> **R127** ([ADR 0158](../adr/0158-push-cadence.md)), **R128** ([ADR 0160](../adr/0160-commit-per-phase.md))
> and **R132** ([ADR 0164](../adr/0164-ticket-ceiling.md)).
> **R109** and **R110** stay intact: `git push` **is** the gate, and `EXIT=0` only counts with the
> last step green.
>
> **Round 99 · 16 November 2026 · base `v4.3.16` (`efdcf20`).**

## 1 · What the round keeps, and the one thing it changes

The cadence is the one round 98 left: one commit per ticket (R4), the gate from a worktree over the
commit (R122), `preflight.sh` before every commit (R127), and a `sha` in the ledger written **after**
the push (R129, obligation 5).

**`HECATE_FAST=1` is legitimate locally and `verify.sh` aborts if it runs with `VERIFY_HOOK=1`: the
step it skips is always the one that was needed.**

> **The rule, in the words the gate greps for** (R170.2: a gate literal is not translated — a
> translated search string does not turn a step red, it leaves it **blind**):
>
> **R127 · `HECATE_FAST` prohibido.** `verify.sh` refuses to run with `VERIFY_HOOK=1` and
> `HECATE_FAST=1` at the same time, so the shortcut cannot slip into the gate.

`prohibid` and `hecate_fast` are the two strings this document must carry for step 106. Round 98 wrote
the same sentence entirely in Spanish and took the translation debt; this round carries the literal
tokens inside backticks and writes the sentence around them in English, which is the whole point of
R170.2 — **the word the gate greps is data, the sentence around it is prose**. The single literal kept
in Spanish is `prohibido`, and it is inside backticks for that reason.

**What changes is not the cadence but the number of books.** The round declared **176 tickets in 21
phases**. R132 has a hard ceiling of 90 and says what to do about it in as many words: *la ronda se
parte con ADR*. It is split, and the split is [ADR 0243](../adr/0243-the-book-is-split.md). Pegging
two halves into one book was never a big round; it was **a book that said two things** — it published
`176` in `tickets_declarados` while its own `nota_de_conteo` said `88`.

## 2 · The preflight, measured

```text
=== PREFLIGHT (R127) ===

  ✔ ruff check                    173 ms
  ✔ ruff format --check           181 ms
  ✔ cargo fmt --check             838 ms
  ✔ check-rules.py                971 ms
  ✔ check_metrics.py              228 ms
  ✔ audit-tickets.py             3316 ms

preflight en verde en 6279 ms (< 90 s es el criterio de P1)
```

**6,3 s against a 90 s criterion**, and it was seen red before it was trusted: three times this round
(`ruff format` on the new generators, `ruff check` on the same files — 45 errors — and a
`Path.write_text(newline=...)` that is not a parameter). A tenth line joins the six commands:

```text
.venv/Scripts/python.exe scripts/check-constancia.py --libro rounds/v99/ledger-idioma.json
```

It is the **second book** opening. Without it the language half would be versioned and never read:
the defect R159 punishes, applied to the book of works.

## 3 · The eleven phases of the book the gate reads

| fase | tickets | work | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 10** | 8 | the machine field by field, the disagreement, the sealed predictions, the budget | 8 | 0.61 | `769922c` | 6 279 |
| **Fase 11** | 6 | the toolkit read, installed, the architecture checked, `llama.cpp` compiled | 6 | 0.16 | `548fc95` | |
| **Fase 12** | 8 | the engine sees the silicon: `--list-devices`, VRAM, the backend | 8 | 0.67 | `c0426a6` | |
| **Fase 13** | 8 | the speedup on the same tasks, A/B interleaved, and the falsification table | 8 | 0.14 | `35583df` | |
| **Fase 14** | 8 | the device budget, and the desktop that survives it | 8 | 3.00 | `4a0202f` | |
| **Fase 15** | 8 | the composition: five strategies, three conditions, and none wired | 8 | 1.31 | `2fa1851` | |
| **Fase 16** | 8 | R184 to R188, each red before green | 8 | 0.23 | `2d44ebf` | |
| **Fase 17** | 8 | the NPU: detected, not measurable, and published as such | 8 | 0.23 | `2d44ebf` | |
| **Fase 18** | 8 | the second engine the silicon can execute | 8 | 0.23 | `2d44ebf` | |
| **Fase 19** | 10 | the ceilings, recomputed: software, hardware, and the gap | 10 | 0.23 | `2d44ebf` | |
| **Fase 20** | 8 | the census, the release, and the falsification table | 8 | 0.23 | `2d44ebf` | |
**Phase 11's `real_h` does not contain its own cost, and that is written down rather than guessed:**
installing CUDA Toolkit, VS BuildTools and CMake, and compiling `llama.cpp`, produce **no commits**, so
git's clock measures 0.16 h. The wall time is not in the instrument. Publishing the clock and naming
what is missing beats inventing a number.

**Phase 14's clock measures 15,46 h and the ledger publishes 3,00 h, and both figures travel.** The
gap is the night between 16 and 17 November, which is not work. A cap per interval of **3 h** was
applied — the same one round 98 used, for the same reason — and the uncapped figure is written into
`nota_de_horas_reales` instead of being deleted. **The first attempt at this arithmetic published
1 794 409 932,76 h**, because `/ 3600` bound to the second term only; the parenthesis is the fix and
the generator now carries a comment saying so.

The `sha` of a phase is written **after** its push. This round breaks that in a declared way, and the
reason is in §5.

## 4 · The second book: the language half, carried

| fase | tickets | work | est. h |
| --- | ---: | --- | ---: |
| **Idioma 0** | 8 | baseline, the two denominators, the sealed predictions | 8 |
| **Idioma 1** | 9 | that the control sees 1006 and not 2 | 7 |
| **Idioma 2** | 9 | lot 1 · the four documents the gate reads by template | 8 |
| **Idioma 3** | 10 | lot 2 · the ADRs, by families | 13 |
| **Idioma 4** | 9 | lot 3 · `docs/operations` | 11 |
| **Idioma 5** | 9 | lot 4 · benchmarks, architecture, performance, research | 10 |
| **Idioma 6** | 8 | lot 5 · `docs/*.md` and the repository root | 7 |
| **Idioma 7** | 8 | lot 6 · Rust and Python comments and docstrings | 8 |
| **Idioma 8** | 7 | lot 7 · operator messages and the repository instruction | 6 |
| **Idioma 9** | 11 | the final census, the debt with its price, and the close | 8 |

**88 tickets, ten phases, `siguiente_fase: 2`.** It is not closed and it is not published as closed:
round 99 publishes **one half** and carries the other. What is published with it is the debt:
`examples/alcance-idioma-v99.json` says how many documents the language control opens and how many
the repository has, and the number is recounted with `git ls-files` on every run (R180).

## 5 · The deviation: the whole round in one push

**Twenty-three commits accumulated locally and none was pushed while the work happened.** The reason is
not convenience: the gate was red **three times** for defects of this round, and each red produced
commits that could not be published.

| red | step | what it was | what it cost |
| --- | ---: | --- | --- |
| 1 | 9/165 | `unused import: FieldSource` in `mesh_orchestrator` | one gate run |
| 2 | 4/165 | the split corpus counted **before** the last document (`1005 != 1006`) | one gate run |
| 3 | 106/165 | this document did not exist, and the book declared 176 tickets | one gate run |

**The deviation is published as a deviation**: R128's intent is one push per phase, and here there is
**one push for the half**. The consequence is the `sha` column: it names the commit that closed each
phase **in the local tree**, and all four of them travel in the same push. A `sha` that names a local
commit is traceable; a `sha` invented for a push that never happened is not.

**What round 98 taught and this one inherits:**

| what happened in 98 | what round 99 does |
| --- | --- |
| the closer derived the `sha` from the commit subject (`v98-f<N>`) | the subjects here do not carry the phase, so the `sha` is written from `git log` against the phase's artefact |
| a phase closed with its tickets still `abierto` | the ledger is checked by `check-constancia.py` on **both** books |
| the pre-push hook verifies the **main tree**, so writing during the gate corrupts the green | nothing is written while a gate runs: the three reds above were fixed **after** reading the log, not during |
