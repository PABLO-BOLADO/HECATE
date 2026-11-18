---
id: 0263
title: Three architectures answer the same tasks, and seven rules say how a heterogeneous pool is read
status: accepted
date: 2026-11-18
round: 103
rules: [R3, R7, R14, R72, R75, R124, R159, R169, R172, R173, R175, R176, R204, R205, R206, R207, R208, R209, R210]
supersedes: null
superseded_by: null
---

# 0263 · Three architectures answer the same tasks, and seven rules say how a heterogeneous pool is read

## The mechanism, in the title, because a row without a named cause does not close (R169)

**The pool went from seven dense language models to twelve cells of eight types, and the three
mixtures of experts that could be run were measured on the sealed bank. They did not bring different
answers: a mixture of experts from one brand and the dense model that holds the quality ceiling get
right the same tasks to four parts in five, and across the six cells measured there are 8 tasks of
140 to be gained over the best cell alone. Ordering the consultation by diversity of type lost 9
tasks to the rule of today, and a shuffled control showed the order does not matter. Seven rules fix
how such a pool is declared and read, each with its gate step and each shown red.**

## What was measured

| what | figure | source |
| --- | --- | --- |
| cells of the pool | 12: 8 types, 7 architectures, 8 brands, 3 MoE, 1 remote, 4 verified | `examples/pool-v103.json` |
| generations | 420 spent of 472 declared, 0 errors | `examples/moe-v103-raw.json` |
| best cell, recomputed | `llama-3.2-3b`, 59 of 140 | `examples/moe-v103.json` |
| the three MoE | 53, 52 and 42 of 140; none within 3 points of the best | `examples/moe-v103.json` |
| pairs at or above 0,80 of overlap | 2, both a MoE with `llama-3.2-3b` (0,8197 and 0,8065) | `examples/solapamiento-v103.json` |
| tasks any of the six cells gets right | 67 of 140; the three MoE add 2 over the dense cells | `docs/operations/expertos-tejido-v103.md` |
| A, the rule of today | 61 of 140, destroys 4, creates 0 | `examples/ab-v103.json` |
| B, diversity and fusion by support | 52 of 140, destroys 0, creates 0 | `examples/ab-v103.json` |
| B − A | −9 tasks, interval [−16, −3] | `examples/ab-v103.json` |
| control | B 52 against twenty shuffles 56,70 (42–63): the order does not matter | `examples/ab-v103.json` |
| the consultation ceiling | majority over k cells: 59, 61, 59, 54, 54, 59; the maximum is at k = 2 | `examples/consulta-v103.json` |

## The decision

1. **Pool v103 replaces pool v101** as the declaration of what the tissue is made of. Eight of its
   twelve cells are declared with a dated route and not verified; none is out of scope.
2. **The order by diversity is not wired.** It exists in the runtime, with its tests, and the
   composition keeps the order it had. The verdict of the A/B is `artefacto`, one of the three
   admitted (R75).
3. **Heterogeneity is not declared useless.** It is declared **not demonstrated with this rule and
   this order, on this bank**. The route that stays open consults the best cell first and adds the
   cell that overlaps least with it; it is dated 2026-12-09 in the handover.
4. **The ceiling of two cells stays**, as a floor justified by the curve of this pool, and it expires
   when the pool changes its architectures.
5. **The expert is not a unit of the tissue yet.** How many experts a model has is read from its
   file; which ones a task activates was not observed, and the ablation is a proposal.

## The seven rules, and the defect each one closes

| rule | the defect, with its figure | what it demands | its flag |
| --- | --- | --- | --- |
| R204 | two cells of different architecture got right the same tasks to 0,82 and counted as two | the threshold before the measurement, every redundant pair listed and marked in the pool | `--solo-celulas-duplicadas` |
| R205 | a pool file could list a cell nothing can run | closed vocabularies, a handler for the type on its runtime, a route of four fields for a declared cell | `--solo-pool-con-handler` |
| R206 | "seven models of three families" hid one architecture | types, architectures and brands as counts; none falls without an ADR | `--solo-diversidad-del-pool` |
| R207 | a composition published its accuracy and not what it fired | cells fired, cells that contributed and experts fired, in every variant | `--solo-expertos-disparados` |
| R208 | the ceiling of 2 was justified by a curve of another pool | a function of the disagreement, the curve of this pool, and its expiry | `--solo-techo-de-consulta` |
| R209 | three branches stayed open for two rounds | at most one branch besides `main` | `--solo-una-rama` |
| R210 | an ablation of one model would be read as a property of the tissue | scope one cell, no claim about the tissue, five fields for a proposal | `--solo-ablacion-por-celula` |

Two more steps carry no rule number: the confidence of the contract has its two tests
(`--solo-confianza-en-el-contrato`), and the pool document says what the pool file says
(`--solo-pool-documentado`). The gate goes from 181 to **190** steps, **190 / 185 / 183 / 178**.

`python scripts/autoprueba-reglas-v103.py` breaks the one thing each rule watches, demands red,
restores it and demands green: **7 of 7** (`examples/autoprueba-reglas-v103.json`).

## What this decision does not say

- Nothing about the vision-language cell, the remote cell, or the segmentation, action and concept
  cells: none has answered a task. Their adapters are tested against fake engines only.
- Nothing about which experts a task activates. The overlap that was measured is functional; an
  overlap of expert indices across two models would not be a measurement.
- That the confidence contract is collectable. It was not evaluated, and capacity is not claimed to
  have moved: it is 70,44.

## Predictions

`examples/predicciones-v103bis-resultado.json`: P3 holds, P8 holds in its first half, P4, P5, P6 and
P7 are falsified, P1 and P2 were observed before the seal. A falsified prediction is not measured
again without reopening this decision (R14).
