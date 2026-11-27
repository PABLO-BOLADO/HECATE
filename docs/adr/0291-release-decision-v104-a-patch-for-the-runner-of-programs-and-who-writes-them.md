---
id: "0291"
title: Release decision of round 104 — a patch, 4.15.1, for the runner of programs and who writes them
status: accepted
date: 2026-11-27
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0291 · Release decision of round 104 — 4.15.1

## The decision

The tree is released as **4.15.1**, a patch. A node that is not given `--tissue-compute`
does what 4.15.0 did. One that is given it runs programs under limits it did not have and
remembers who writes them ([report §23.43 to §23.47](../benchmarks/tissue-through-the-binary.md)).

## What the binary does at 4.15.1 that it did not at 4.15.0

| | how it is shown |
| --- | --- |
| Who writes programs that come to something is kept in the memory file, by node and model | a unit test that writes the file and reads it again |
| What a program printed is not cut to its end: more than 400 characters is not an answer | a unit test |
| On Windows the runner limits its own memory (a job of 512 MiB and one process) | a unit test: a program that doubles a list fails with `MemoryError` |
| Two programs at once on a node; the five seconds count from before the interpreter starts; a program over 20 000 characters is refused before one is started | read in the code; the tests of the runner |
| `raise` is allowed, with no `try`; an exception made and thrown away is not a computation | unit tests |

## How it was decided

- **The second bank owed by ADR 0290 was asked** with 4.15.0 as released, what was
  predicted written first (§23.43): 131 for 120, 20 answers taken and 20 right, the tissue
  above its best cell by three tasks (§23.44).
- **Two outside models were asked blind about that result and the code.** Both said "above
  its best cell" is not established by two banks, and the report says it with the test.
  One found that what a program printed was read by its end. Both said the runner is not a
  cell by the vision's words; that is left written for the holder.
- **A third review of the runner** (one model answered) found no way out and four things
  about limits, all mended here.
- What was tried and not built is in the report with its count: a second cell asked where
  the first program printed none of the answers (0 of 40), the cell that keeps its answer
  at a second look (40 right for 50), programs for sequences (6 of 8, 29 tasks), a change
  to when two answers are the same (0 wrongly merged of 951 tasks).

## What it does not do

- **`--tissue-compute` is still off by default, and whether it is on is the holder's
  decision**, on the laptop and on the day of the board (§23.18, amended a sixth time).
- **It is still not a sandbox**: a list of what a program may do and limits a process puts
  on itself, not a wall of the operating system.
- **4.15.1 with the option has not been asked a bank**: the two banks were asked of 4.15.0.
  What changed is what is refused and what is limited.
- The vision's point 10 with the clock out (§23.45) is written and not yet run: the run
  was lost with the session that started it and is started again after this release, with
  4.15.0 as written.
- Not done, as before: TLS by default; a second look not cancelled on a remote cell.
- **Nothing has run on ARM64 or on Linux**, and the scripts for the board have not been run
  with one.
