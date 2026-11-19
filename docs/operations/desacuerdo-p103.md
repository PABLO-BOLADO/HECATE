# Disagreements between prompt 103 and the tree

> This document exists because §0 of the round says: *if a figure in the prompt does not match the
> tree, the tree wins and the disagreement is documented before touching a line.* Each entry names
> the prompt's figure, the tree's figure, the command that produced it, and what was done.
>
> **Round 103 · 19 November 2026.**

## D1 · «43 scripts read the old pools» (T38) → the tree depends on the scope, and neither scope gives 43

| scope | figure | command |
| --- | ---: | --- |
| the prompt (T38) | **43** | `grep -rl "pool-v101\|pool-v9\|pool-marginal" scripts \| wc -l` |
| that command, run now | **18** | same command |
| any of the eight superseded pools | **45** | `git ls-files scripts \| xargs grep -l -E "pool-v81\|pool-v90\|pool-v97\|pool-v101\|pool-marginal-v89\|pool-celula-1.5b-v89\|pool-decision-1.5b-v89\|pool-fallo-v89" \| wc -l` |

**The prompt's own command does not produce the prompt's figure.** Run literally it gives **18**,
and that is expected: it matches only three of the eight pool families, so it is a lower bound, not
a census. Counting every superseded pool gives **45**.

Both are published. **43 is neither**, and it is recorded here rather than repeated anywhere the
gate reads, because a figure with no reproducible command is exactly what this round exists to
remove.

**What was done:** `examples/censo-artefactos-v103.json` publishes, per pool file, how many scripts
mention it and which ones, with a decision per artifact (`congelado_por_decision`, citing
`pool-v103.json` as the live source). The document
[`censo-v103.md`](censo-v103.md) states both scopes side by side.

## D2 · «grep -rl ... \| wc -l» counts files that *mention*, not files that *read*

The twelve pools have **different** numbers of mentioning files (`pool-v101` 5, `pool-v9` 19,
`pool-marginal` 11, `pool-v103` 12) and the union is 17, not their sum. A crate that names two pools
is one file. This matters for the decision: what has to be frozen or given a route is the **file**,
not the mention.

**What was done:** the census publishes both — per-pool mentions and the union of files — so the
next round can see which is which.

## D3 · Nothing else disagreed

The three opening facts (H1, H2, H3) reproduced exactly in phase 0 and are recorded in
[`hallazgos-v103.md`](hallazgos-v103.md) with their literal outputs. The four gate numbers, the last
rule, and the last ADR all matched once the round's own steps were added, which is what §5.4 P7
predicted. This document therefore records **one** disagreement and one measurement caveat.
