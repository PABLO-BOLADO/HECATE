---
id: "0281"
title: Release decision of round 104 — a patch, 4.8.1, for the watch on the engine and the test on the local cells
status: accepted
date: 2026-11-22
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0281 · Release decision of round 104 — 4.8.1

## The decision

The tree is released as **4.8.1**. It is a patch: it closes what 4.8.0 left open by name — a
node did not notice an engine that answers its health check and generates nothing, and the test
of the tissue had no result on the nine local cells.

## What the binary does at 4.8.1 that it did not at 4.8.0

| | how it is shown |
| --- | --- |
| `up` watches the engine it started: one that exits, stops answering, or keeps a slot on one task for two minutes without a token further is started again (`--engine-watch off` turns it off) | the decision is tested with what the engine that hung said of its slot; in the run that followed no engine stalled and the watch started none again, so **the watch has not been seen to recover a real stall** |

## What the test on the nine local cells showed (report §23.7)

- The tissue of nine local cells does the six kinds of work, 0,870 of it counted by kinds; its
  best cell does 0,261. In every kind it is level with the cell that does that kind best.
- **On text it is not better than its best cell**: 108 against 114 in reasoning, 14 against 16
  in code, while some cell had the right answer in 137 and 19. Nothing of what its cells know
  between them was caught. Superiority by sum is shown; by interstice it is not.
- **The vision's point 10**, read from the tissue of thirteen cells against the one of nine:
  the larger is above on text, level on pictures, vectors and facts, and **below on masks**,
  where the segmentation cell itself failed six of twelve in the larger run. The prediction is
  not held in that kind.

## What it does not do

- What hangs an engine has not been found.
- The rule that takes an answer when cells disagree is unchanged: it is the next work, and it
  has to be chosen on a bank other than the one of this test.
- Everything ADR 0280 lists as not done is still not done. Nothing has run on ARM64 or on two
  machines.
