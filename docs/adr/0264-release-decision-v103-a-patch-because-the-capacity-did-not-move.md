---
id: 0264
title: Release decision of prompt 103-bis — a patch, because the capacity did not move
status: accepted
date: 2026-11-18
round: 103
rules: [R11, R38, R171]
supersedes: null
superseded_by: null
---

# 0264 · Release decision of prompt 103-bis — a patch, because the capacity did not move

## The mechanism, in the title (R169)

**Capacity is 70,44 at the open and at the close. R38 asks for 72,92 for a minor —68,92 plus 2,00—
and the round is 2,48 short of it. The release is a patch, `4.3.20`, and the threshold is not moved.**

## The two conditions, together (R171)

| condition | threshold | value | holds |
| --- | ---: | ---: | --- |
| release: a minor needs the base plus 2,00 | 72,92 | 70,44 | no |
| purchase: the objective of R38 | 70,92 | 70,44 | no, 0,48 short |

Neither is lowered. The figure that decides is the one `python scripts/compute-capacity.py` prints:
`CAPACIDAD: 70.44`.

## Why the number did not move, and why that is the right reading

The round added cells, adapters and rules, and measured that the new architectures do not bring
different answers on this bank. None of that is an item of the formula. The one item the round could
have collected, `capacidad_solo_tejido` (3,00 of margin), depends on the confidence contract being
shown collectable with the real engine behind the node; that check was **not run**, so the item is
not claimed and the capacity is not said to be 73,44.

The number did not fall, so there is no fall to publish (R11).

## What the patch carries

- the review tie of the reviewer and the confidence, peer scheme and protocol version that entered
  `main` with the consolidation;
- pool v103, its validator, the handlers and the `py_torch` sidecar with its Rust client;
- the key of the OpenAI-compatible adapter;
- the order by diversity and the function of the consultation size, present and not wired;
- rules R204 to R210 and a gate of 190 steps.

## If this decision is wrong

If a later round shows the confidence contract collectable, the 3,00 are collected then, with their
measurement, and that round decides its own release. This one does not anticipate it.
