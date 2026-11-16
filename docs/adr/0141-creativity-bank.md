# ADR 0141 · The creativity bank has 20 composable tasks

- **Status**: accepted (the bank); the measurement stays as a proposal with an ADR
- **Date**: 2026-11-09
- **Round**: 86
- **Rules**: R114, R91

## Context

`creatividad` gave **1 of 20** with the six methods. It is not that the tissue cannot be creative: it
is that the 20 tasks had a **single-piece reference**, and there is nothing to compose there. A task
that one cell solves on its own does not tell a tissue from a cell.

## Options considered

| option | reason for discarding it |
| --- | --- |
| **A** · leave the bank and declare `creatividad` blocked by the bank | correct but it does not advance: the bottleneck is left without a plan |
| **B** · build the 20 tasks and **measure them** in this round | requires 120 fresh inference generations; this round does not run them |
| **C** · build, seal and declare the measurement with its ADR | **chosen** |

Publishing a zero without having generated the answers would be publishing a zero **of the bank**,
not of the tissue — exactly the error this bank exists to correct.

## The decision

20 tasks with three conditions that can be checked in the artifact:

| condition | criterion |
| --- | --- |
| reference with several pieces | ≥3 mandatory `keywords` |
| asks for more than one perspective | `perspectivas: 2` |
| declared roles | `requires_roles: [Multipotential, Multipotential]` |

The third is not decorative: composing **two specialists from the same niche** does not add distinct
perspectives. The task has to ask for two viewpoints, not two copies.

`sha256` seal over `[[id, enunciado, referencia, sorted(keywords)]]` in `id` order, computed
**before** any measurement: `f58016597cbff7ea4887e6b2fdd214abd8126f4ebe977ae6b4bb1e34b980bdc9`.

## The proposal, with its five fields

| field | value |
| --- | --- |
| **why** | measuring requires 120 generations (20 tasks × 6 cells) that the round does not run |
| **solution** | `scripts/measure-banco-creatividad-v86.py` with `--reanudar`, like the round-79 harness |
| **cost** | 3 h of inference + 2 h of analysis |
| **condition** | the script exists and the bank is sealed — both true today |
| **next ticket** | round 87 · T1 |

## What is not known

- Whether the bank is composable **as measured**, or only by construction. The three conditions are
  necessary; none proves that two cells together beat the best one alone.
- Whether `creatividad` is the right category for the interstice. It is the hypothesis the bank
  exists to test, not a result.
