# Round 100 · closing record

> Every figure in this document is read from an artefact in `examples/`, and every artefact prints
> the command that produced it. Where a figure was **not** measured, it says so and gives the
> command that would measure it.

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ROUND 100 · CLOSING                                                              │
├──────────────────────────────────────────────────────────────────────────────────┤
│ version emitted            : none — R38 not paid, patch proposed, not tagged     │
│ capacity at opening        : 70,44                                              │
│ capacity at closing        : 70,44                                              │
│ Δ against the previous release (v4.3.17) : 0,00                                 │
│ Δ against the R38 base (68,92)           : +1,52                                │
│ Δ of SYSTEM vs v4.1.0 (the one that counts) : -1,21   (the coherent value)      │
│ objective 70,92            : MISSING 0,48                                       │
│ is a minor emitted?        : NO  (R38) — the next release is a patch            │
├──────────────────────────────────────────────────────────────────────────────────┤
│ PHASE 1 · THE LANGUAGE                                                          │
│   .md versioned at opening : 1 032   above threshold 943   words 757 461        │
│   debt at 2 000 w/h        : 378,7 h                                            │
│   documents that crossed   : 2 (lote1) + 1 (the audit) = 3   (R189)             │
│   words translated         : 8 489 (band 50 000 - 90 000)                       │
│   above threshold at close : 940   (P2 asked for <= 902: FALSIFIED)             │
│   debt remaining           : 374,0 h                                            │
│   lots closed              : 1 of 7                                             │
├──────────────────────────────────────────────────────────────────────────────────┤
│ PHASE 2 · THE AUDIT                                                             │
│   items audited            : 25 of 25                                           │
│   zeros: construction / retired / measured-zero : 1 / 1 / 1                     │
│   collectable ceiling      : 22,56   (29,56 minus the two uncollectable 7,00)   │
│   software ceiling         : 89,6674 after naming versatilidad                  │
│   orphan modules           : 52 dead + 375 local-only (R193)                    │
│   artefacts nobody reads   : 70 of 350                                          │
│   tests that never fail    : not sampled — declared (see §7)                    │
│   docs contradicting tree  : 0 contradictions, 11 checks green                  │
│   debts: instrument / product : 5 / 7 of the twelve in the plan                 │
├──────────────────────────────────────────────────────────────────────────────────┤
│ PHASE 3 · THE LAB AND THE PLAN                                                  │
│   harness share with GPU   : 3,4 % (64 tokens) · 10,8 % (20 tokens)  P3 FALSE   │
│   one process, layer split : best 45,220 tok/s at 99 layers · 2 134 MiB         │
│   two processes GPU+CPU    : 45,652 / 10,195 · aggregate 15,566  P4 FALSIFIED   │
│   oversubscription penalty : 72,13 % (two processes) · 76,05 % (three cells)    │
│   concurrency 1/2/4/8 tok/s: 29,593 / 51,429 / 79,897 / 113,457                 │
│   concurrency 1/8 p95 ms   : 1 618,1 / 3 382,2                                  │
│   cells fitting in 4 613MiB: 2                                                  │
│   iGPU Intel Arc 140T      : no medido + `cmake -B build-sycl -DGGML_SYCL=ON`   │
│   NPU Intel AI Boost       : Absent + `ModuleNotFoundError: openvino`           │
│   the new bottleneck       : SERIALISATION, with the utilisation table (R191)   │
│   versatilidad             : 0 of 2 categories — not attempted                  │
│   tokens_por_tarea net     : not measured — not wireable without it (R164)      │
├──────────────────────────────────────────────────────────────────────────────────┤
│ P1 >= 50 000 words, >= 40 crossed : NO  (8 489 / 2)                             │
│ P2 above threshold <= 902         : NO  (940)                                   │
│ P3 harness >= 50 % with GPU       : NO  (10,8 %)                                │
│ P4 aggregate >= 1,05x one process : NO  (0,341x)                                │
│ P5 >= 5 orphan modules            : YES (52)                                    │
│ P6 capacity >= 70,92 -> minor     : NO  (70,44)                                 │
│ P7 iGPU or NPU measured           : NO  (0 of 3 probes)                         │
├──────────────────────────────────────────────────────────────────────────────────┤
│ gate steps              : 171 / 166 / 164 / 159                                 │
│ runs of the gate        : 1 per push with `git push` (R186; was 2 x 65 min)     │
│ generations             : declared 1 040 · executed 0 · returned 60 · 980 left  │
│ tickets                 : 58 closed / 4 falsified / 26 proposal · 0 open        │
│ new rules · new ADRs    : 6 (R188-R193) · 9 written (0244-0252)                 │
│ jetson                  : plan with date and criterion (R174) · NOT connected   │
├──────────────────────────────────────────────────────────────────────────────────┤
│ DISPARO CUMPLIDO: partly · ¿acercó al objetivo? NO · desviación: 0,00 puntos    │
│ PRIMERA FRASE DEL PROMPT 101: ________________________________________________  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

## 1 · The one sentence this round can defend

**Every hypothesis the round opened with was measured, and six of the seven were wrong.** That is the
round's result, and it is worth more than a moved decimal: `P1`, `P2`, `P3`, `P4`, `P6` and `P7` are
falsified with a table each, and the only one that held is the orphan census — which found **52**
modules written and not wired where the round expected at least five.

A round that publishes six falsifications of its own opening is not a failed round. It is the only
kind of round that can be trusted with the seventh.

## 2 · Capacity did not move, and that was the most likely outcome at opening

§2.4 of the opening declared scenario **C** — *neither item moves, the round pays debt and publishes
the split* — as **the most probable**, and it happened. `70,44` at opening, `70,44` at closing.

**Nothing was wired to make the number move.** Two things were found that *would* move it and both
were deliberately left for a round with an ADR:

| route | what it is worth | why it was not taken |
| --- | ---: | --- |
| `ttft_p50` measured with the GPU (60,242 ms against a 150 ms target → 1,0000) | **+0,3571** | the artefact the formula reads also carries `e2e_100` and `e2e_500`, not measured with the GPU: swapping it is a **change of regime** (`R14`) |
| `streaming_first` from the same measurement | +0,2313 | it would be **the same number feeding a second item**, which is the defect `R123` names |
| `versatilidad`, second specialist with a different niche | **+2,0000** | it needs the `Specialist` built and measured on the whole bench (`R85`, `R167`), and it was not attempted |

**The three together are 2,59 points, and 0,48 of them would have paid R38.** They are published with
their arithmetic in `docs/operations/plan-v100.md`, and the next round starts knowing exactly what
the minor costs.

## 3 · Phase 1 · the language debt, paid at 1,1 %

| figure | value |
| --- | ---: |
| documents above the threshold, opening | **943** |
| documents above the threshold, closing | **940** |
| words of debt paid | **8 489** of 757 461 (**1,1 %**) |
| debt remaining | **747 978 words · 374,0 h** at 2 000 words/h |
| lots closed | **1 of 7** |

`lote1` closed the only two documents of the four that the gate reads which were actually in
Spanish — `README.md` and `STATUS.md` measured a ratio of `0,000000`, so `T8` and `T9` closed
**falsified with their two measurements** rather than "not applicable".

**The band the phase declared was 50 000–90 000 words and it delivered 8 489.** That is published as
`P1` falsified, and the plan for round 101 is rebuilt on the measured rate rather than on the
estimate that produced the band — which is precisely what `P1`'s falsation criterion prescribed.

## 4 · Phase 2 · the debt, in one document with one order

`docs/operations/auditoria-v100.md` holds the five censuses. The three findings that change how the
project reads its own board:

- **The collectable ceiling is 22,56, not 29,56.** Two of the three zeros cannot move and are now
  named and excluded (`ADR 0248`).
- **The unclassified `1,9993` has a name: `versatilidad`.** The round-99 software ceiling of
  `87,6674` was 2,00 short; the corrected figure `89,6674` is published beside it and the round-99
  artefact is not rewritten (`R123`).
- **52 dead symbols and 375 local-only public symbols** over 180 files, each with a verdict
  (`ADR 0251`). `quantize` appears **12 times** — the round expected an orphan there and the census
  says it is wired.

## 5 · Phase 3 · the bottleneck was serialisation, and nobody had named it

The opening derivation said the harness would become 53,8 % of the request. Measured: **3,4 %** at a
64-token answer and **10,8 %** at twenty. The card decodes at **95 %** and then **waits**, and eight
requests in flight turn **29,593 tokens/s into 113,457** (**3,834×**) while two processes turn
45,652 into **15,566** (**0,341×**).

**Adding processes to this machine subtracts; adding requests in flight multiplies.** That is
`ADR 0252`, and it is the phase's whole result.

Two candidate optimisations were measured and **both fall below the instrument's resolution**:
removing the two client round trips saves **29,639 ms** and caching the system prefix saves
**9,014 ms**, against a minimum detectable difference of **30,4 ms**. Neither is wired, and saying so
is cheaper than wiring an improvement nobody can see.

## 6 · The generation budget closes at 980 pending, and that blocks round 101

| block | declared | executed | returned | pending |
| --- | ---: | ---: | ---: | ---: |
| A/B of the laboratory | 560 | 0 | 0 | **560** |
| concurrency | 280 | 0 | 0 | **280** |
| `tokens_por_tarea` | 140 | 0 | 0 | **140** |
| `versatilidad` | 0 | 0 | 0 | 0 |
| margin | 60 | 0 | 60 | 0 |
| **total** | **1 040** | **0** | **60** | **980** |

`R124` forbids opening a round with more than 500 generations pending. **Round 101 opens at 980
unless its first block spends them or returns them with a command.** This is published here rather
than discovered there.

A first version of this table said `returned = declared − executed` and therefore closed at zero
pending: the pending column would have been zero by construction. A block is *returned* only when it
declares **why**.

## 7 · What this round did not do, in one list

- It did not translate lots 2 to 7: **941 documents and 747 978 words** remain, and each has its
  `propuesta_con_ADR` with a date and a cost.
- It did not sample which tests survive disconnection. The census counts tests; proving that a test
  tests something means disconnecting it, and that was done for the **six rules** of the round and
  not for 2 389 tests.
- It did not measure `tokens_por_tarea`, the compound bank, or `versatilidad`. All three need a
  scored bench, and all three are published as proposals with their price.
- It did not connect the Jetson. The plan has its four fields and its date.
- It did not emit a version. Capacity is below the R38 threshold, the release is a **patch**, and
  the decision to tag it is elevated to the titular (`R171`) rather than taken by the agent — the
  `v3.9.0-rc1` precedent in this repository is a tag emitted without a fresh green gate.

## 8 · Nine ADRs were written because eight were being cited and did not exist

The six rules of this round and the five of round 99 printed `ADR 0247 (R189)` and similar in their
labels, and `docs/adr/` held **none** of `0244` to `0251`. A rule that cites an ADR that does not
exist is a control whose authority is decoration — the exact shape this round exists to find.

`0244` to `0252` are now written, and the index cites nine rows more. The count moved from **238** to
**247** and the cascade carried it into every document that quotes it.

## 9 · Four defects found in the round's own instruments, and one in its own tables

1. **The utilisation sampler published `null` for the GPU.** `_gpu_uso()` and `_cpu()` both published
   their percentage under the key `pct`; the CPU spread won, and the filter that looked for an `int`
   found a `float`. The artefact said `gpu_pct_mediana: null` **while the card was working**.
2. **`--compuesto` deleted the `--tokens` artefact.** Two proposals, one path, last writer wins.
3. **The budget counted unexecuted as returned** (§6).
4. **R181, R182 and R183 read the previous round's lots file.** After `lote1` closed, `R183` published
   *0 batch(es) closed* and went green: a green with nothing counted inside it.
5. **Three figures in the round's own records were wrong** and were corrected against the artefacts:
   the census pair (`942 → 940` was `943 → 940`, and the batch owns two of the three crossings), the
   `por_encima_antes` field (it carries the sealed baseline's size, not the above-threshold count) and
   `capacidad_solo_tejido`/`ttft_p50` in the audit document.

## 10 · The handover

| item | figure | owner |
| --- | ---: | --- |
| open tickets | **0** | — |
| `propuesta_con_ADR` | **26** | each with its date, criterion, cost and command |
| language debt | **940 documents · 374,0 h** | `scripts/idioma-v100.py --censo` |
| generations pending | **980** | `scripts/check-presupuesto-v100.py` |
| the cheapest point of capacity | `versatilidad`, **+2,0000** for 8 h | `T74` |
| the cheapest measured point | `ttft_p50` with GPU, **+0,3571**, needs a regime ADR | `T73` |
| gate | **171 steps**, one run per push | `scripts/verify.sh` |
