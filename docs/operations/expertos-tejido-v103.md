# Three architectures answer the same tasks: the pool is diverse in what it is and not in what it gets right

**Prompt 103-bis · T23–T38** · 420 generations spent of 472 declared · every figure below names its
file. What is measured, what is assumed, and what cannot be claimed yet.

## 1 · What was measured

### The experts of each MoE, read from the files (T23)

Source: `examples/expertos-v103.json`, `python scripts/expertos-v103.py --lee`. Zero generations.

| cell | experts | per token | shared | layers with MoE | parameters | active per token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `olmoe-1b-7b` | 64 | 8 | 0 | 16 | 6 919 161 856 | 1 282 017 280 |
| `granite-3.0-3b-a800m` | 40 | 8 | 0 | 32 | 3 374 295 552 | 958 376 448 |
| `qwen1.5-moe-a2.7b` | 60 | 4 | 1 | 24 | 14 315 784 192 | 2 689 173 504 |

This is how many experts a model has and uses. It is not which ones a task activates.

### The six cells on the sealed bank (T32, T33)

Source: `examples/moe-v103.json`. `n = 140` per cell, the same request and the same correctness
function for all six. The three MoE were measured in this round, one engine at a time; the three
dense cells are read from the dumps of earlier rounds.

| cell | type | right | accuracy | code | knowledge | debugging | maths | reasoning | tools | tokens per task |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `llama-3.2-3b` | LLM | 59 | 0,4214 | 6 | 19 | 1 | 19 | 14 | 0 | 41,33 |
| `qwen2.5-coder-1.5b` | LLM | 53 | 0,3786 | 7 | 13 | 3 | 17 | 12 | 1 | 29,44 |
| `qwen1.5-moe-a2.7b` | MoE | 53 | 0,3786 | 5 | 16 | 1 | 17 | 13 | 1 | 40,72 |
| `granite-3.0-3b-a800m` | MoE | 52 | 0,3714 | 4 | 18 | 0 | 19 | 11 | 0 | 58,96 |
| `olmoe-1b-7b` | MoE | 42 | 0,3000 | 4 | 15 | 0 | 16 | 7 | 0 | 64,58 |
| `smollm2-135m` | SLM | 8 | 0,0571 | 1 | 0 | 0 | 6 | 1 | 0 | 75,84 |

Each category has 20 tasks. No cell gets a single `creatividad` task right, so that column is left
out: it is 0 of 20 six times.

**The best cell, recomputed with the pool as it is, is still `llama-3.2-3b`.** No MoE comes within 3
points of it; the nearest, `qwen1.5-moe-a2.7b`, is 4,28 points away.

Latency of the three MoE, from the same run (GPU build; the dense rows come from a CPU build and are
**not** comparable):

| cell | device | p50 ms | p95 ms | prompt p50 ms | prompt p95 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| `granite-3.0-3b-a800m` | GPU | 447,9 | 646,0 | 24,8 | 30,8 |
| `olmoe-1b-7b` | GPU | 585,4 | 713,8 | 30,5 | 39,8 |
| `qwen1.5-moe-a2.7b` | processor | 1 108,3 | 4 078,5 | 175,6 | 273,4 |

`prompt ms` is the server's own time to process the prompt before the first generated token. The
protocol does not stream, so no client-side time to first token exists.

### Do two cells say the same thing? (T25, T27)

Source: `examples/solapamiento-v103.json`. Threshold declared before any pair was computed: 0,80 on
the Jaccard of right answers.

| pair | types | both right | either right | Jaccard | correlation by category |
| --- | --- | ---: | ---: | ---: | ---: |
| `granite` · `llama` | MoE · LLM | 50 | 61 | **0,8197** | 0,9913 |
| `llama` · `qwen-moe` | LLM · MoE | 50 | 62 | **0,8065** | 0,9974 |
| `granite` · `qwen-moe` | MoE · MoE | 46 | 59 | 0,7797 | 0,9884 |
| `llama` · `coder` | LLM · LLM | 47 | 65 | 0,7231 | 0,9754 |
| `granite` · `coder` | MoE · LLM | 43 | 62 | 0,6935 | 0,9610 |
| `llama` · `olmoe` | LLM · MoE | 41 | 60 | 0,6833 | 0,9732 |
| `qwen-moe` · `coder` | MoE · LLM | 43 | 63 | 0,6825 | 0,9787 |
| `granite` · `olmoe` | MoE · MoE | 38 | 56 | 0,6786 | 0,9919 |
| `olmoe` · `coder` | MoE · LLM | 38 | 57 | 0,6667 | 0,9445 |
| `olmoe` · `qwen-moe` | MoE · MoE | 36 | 59 | 0,6102 | 0,9651 |

The five pairs with `smollm2-135m` are between 0,13 and 0,19: it gets 8 tasks right and almost all
of them are tasks everyone gets right.

**Two pairs cross the threshold, and both pair a MoE with the dense model that is the quality
ceiling.** A mixture of experts from one brand and a dense model from another get right, to four
parts in five, the same tasks. And every pair of cells that are not the 135 M model correlates above
0,94 across the seven categories: they are strong in the same places and weak in the same places.

What that leaves for a composition to gain is small and can be counted. Of the 140 tasks, **67** are
answered right by at least one of the six cells; `llama-3.2-3b` alone answers 59. A composition that
always picked the right cell would add 8. The three MoE together add **2** tasks that no dense cell
gets right.

### The composition (T34–T38)

Source: `examples/ab-v103.json`, against the design `examples/ab-v103-diseno.json`, committed before
any accuracy of a MoE was computed. Zero generations: both variants are rules over the same rows.

| variant | cells consulted | rule | right | preserves | destroyed | created | tokens per task |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| A · the rule of today | `llama-3.2-3b`, `qwen2.5-coder-1.5b` | majority | **61** | 0,9385 | 4 | 0 | 70,77 |
| B · diversity | `smollm2-135m`, `granite-3.0-3b-a800m` | fusion by support | 52 | 1,0000 | 0 | 0 | 134,81 |
| B′ · the one iteration | the cells of B | fusion; the confident cell alone on total disagreement | 48 | 0,9231 | 4 | 0 | 134,81 |

- **B − A = −9 tasks**, bootstrap interval of the paired difference **[−16, −3]**. Only A is right on
  10 tasks, only B on 1.
- **Control:** the rule of B over two cells drawn at random, twenty seeds: mean 56,70, range 42–63. B
  gives 52, inside the range. `desenlace: el_orden_no_importa`.
- **Verdict, one of the three admitted: `artefacto`.**

B does not destroy anything and does not create anything: its 52 right answers are exactly the 52 of
`granite-3.0-3b-a800m` alone. The order by diversity puts the cheapest cell of each type first, and
the cheapest cell of the pool gets 8 tasks right; fusing its answer with granite's changes nothing
that the judge reads. B loses to A because of **which cells it consults**, not because of how it
composes them. B′, the single extra variant, is worse: letting the more confident cell stand alone
hands 4 tasks to the 135 M model.

By the rule of the design, B is not wired: it does not win. A is the one that is regressive in the
sense of R172 —it destroys 4 and creates 0— and that is published here because A is what the tissue
does today.

## 2 · What is assumed

- That the correctness function of round 89 is the right instrument for the MoE as well. It is the
  same for every cell, so a bias of the instrument is shared, not hidden.
- That the rows of the dense cells, measured in earlier rounds with a CPU build, are comparable in
  accuracy and tokens with rows measured today with a GPU build. The request is identical and the
  temperature is 0; the milliseconds are declared not comparable.
- That cost is the active parameters per token the pool declares. The order by diversity inherits
  that assumption, and the result above is what it costs.

## 3 · What cannot be claimed yet

| claim | why not |
| --- | --- |
| "the experts of a MoE are specialised" | nothing observed which experts a task activates (T24), and no expert was masked (T26). The ablation of 96 generations is not authorised |
| "two MoE activate the same experts" | the engine does not expose the routing, and expert indices of two different models name unrelated matrices. Only the functional overlap is measured |
| "heterogeneity is useless" | it is **not demonstrated with this rule and this order**. The rows say the cells overlap heavily and that at most 8 tasks are there to be gained over the best cell; they do not say no rule can gain them |
| "heterogeneity pays" | the hypothesis of the round. On this bank, with these six cells, it did not: P5 and P6 are falsified |
| anything about the VLM, the remote cell, SAM, LAM or LCM | none of them has answered a task |

## 4 · The route that stays open

| what | criterion | date | if it fails |
| --- | --- | --- | --- |
| an order by diversity that does not start from the weakest cell | consult the best cell first and add the cell that overlaps **least** with it; it has to beat A by ≥ 2 tasks with an interval that excludes 0, and beat the shuffled control | 2026-12-09 | heterogeneity closes `falsado` for this bank, with this table and that one side by side |
| observing which experts a task activates | a hook on the gate of every MoE block for the 40 declared tasks | 2026-12-09 | the expert stays a count in a file and is not a unit of the tissue |

The 40 generations declared for the observation of experts and the 12 of the smoke were not spent.
