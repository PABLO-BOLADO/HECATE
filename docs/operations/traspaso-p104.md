# Handover · prompt 103-bis → round 104

**Prompt 103-bis closed at capacity 70,44 · R38 needs 70,92 · missing 0,48 · release is a patch,
`4.3.20`.** Everything below has an owner, a date and a closing criterion. **Nine open items, under
the ceiling of fifteen.**

## The nine open items

| # | what | owner | date | closing criterion | if it fails |
| ---: | --- | --- | --- | --- | --- |
| 1 | **An order by diversity that does not start from the weakest cell**: consult the best cell first and add the cell that overlaps least with it | round 104 | 2026-12-09 | it beats the rule of today by ≥ 2 tasks of 140 with an interval that excludes 0, and beats the shuffled control | heterogeneity closes `falsado` for this bank, with this round's table beside that one |
| 2 | **Smoke of the segmentation cell** (`sam2-hiera-tiny`) | round 104 | 2026-12-09 | three images segmented through the `py_torch` sidecar in an environment of its own with Pillow, each with a non-empty mask | the cell closes `falsado` with the table of the three images |
| 3 | **Smoke of the action cell** (`openvla-7b`) | the holder | 2026-12-09 | the holder accepts the model's own code (`HECATE_HANDLER_TRUST_REMOTE_CODE=1`) and three instructions return seven numbers | the cell closes `falsado`: seven thousand million parameters on a processor-only `torch` |
| 4 | **Smoke of the concept cell** (`sonar-lcm`) | round 104 | 2026-12-09 | three texts embedded as one vector per sentence | the cell closes `falsado` with the reason the encoder could not be loaded |
| 5 | **The remote cell** (`MiniMax-M3.1-Flash`) | the holder | 2026-12-09 | a key in `HECATE_MINIMAX_API_KEY` **and** a backend client that speaks TLS; three tasks answered with 200 | the cell publishes `sin_credencial` and closes `falsado` on the date |
| 6 | **The vision-language cell** (`qwen2.5-vl-3b`) | round 104 | 2026-12-09 | three tasks with an image answered through `llama-server --mmproj` | the cell closes `falsado` with its table |
| 7 | **Which experts a task activates** | round 104 | 2026-12-09 | a hook on the gate of every MoE block for the 40 declared tasks, per model | the expert stays a count in a file and is not a unit of the tissue |
| 8 | **The ablation of experts**, 96 generations declared apart | the holder | 2026-12-09 | the holder authorises it and the engine can mask experts | the claim that the experts are specialised is not made (`examples/ablacion-expertos-v103.json`) |
| 9 | **Whether the confidence contract is collectable** (`capacidad_solo_tejido`, 3,00 of margin) | round 104 | 2026-12-09 | the node, with the real engine behind it, publishes two different `confianza` for two different answers and `null` without logprobs | the item stays where it is and the 3,00 are not claimed |

## What prompt 103-bis proved, so round 104 does not re-measure it (R14)

1. **The three MoE do not reach the ceiling.** `llama-3.2-3b` 59 of 140; `qwen1.5-moe-a2.7b` 53,
   `granite-3.0-3b-a800m` 52, `olmoe-1b-7b` 42. P5 is falsified.
2. **Different architectures, the same answers.** Two pairs cross 0,80 of overlap, both a MoE with the
   dense model that holds the ceiling; 67 of 140 tasks are answered right by at least one of six cells.
3. **The order by diversity, as written, loses.** B − A = −9 tasks, interval [−16, −3]; the shuffled
   control says the order does not matter. P6 is falsified, verdict `artefacto`.
4. **The ceiling of two cells is justified by this pool's own curve**: 59, 61, 59, 54, 54, 59.
5. **A test green without the real judge is not green.** The 1468 green and 1 red of `codebis-102`
   became 1466 green and 3 red in the main tree, where the embedding sidecar starts.

## The two things round 104 must not do

- **Do not re-measure a falsified prediction** without reopening ADR 0263. P4, P5, P6 and P7 are
  falsified with their tables.
- **Do not touch the seal.** `e39bd03d7ed28a624f419541f91b466d1952f164f9080517deb93672b17f2b04`
  verifies, and the verdicts live outside it in `examples/predicciones-v103bis-resultado.json`.

## Budget carried into round 104 (R124)

| concept | value |
| --- | ---: |
| inherited pending at the open | 0 |
| this prompt's own declaration | 472 |
| spent | **420** |
| returned with a written reason | **52** |
| **pending at the close** | **0** |

The 52 are the smoke of the adapters (12) and the observation of experts (40): neither could be run
on this machine, and both are items of the table above with their own cost.

## The state of the tree at the handover

- Gate: **190 steps** — **190 / 185 / 183 / 178**, the fourth derived (`190 − 5 − 7`).
- Rules: **R204–R210** added, each with its `--solo-*` flag and each demonstrated red (7 of 7).
- ADRs: **0263** and **0264** written by this prompt.
- Capacity **70,44**; collectable ceiling 20,56; software ceiling 89,6674.
- Release: **patch** (`4.3.20`).
- History: `main` was rewritten once, by the holder's order, to insert `codebis-101` and `codebis-102`
  where they were written. Every commit after `1e1df9f` has a new hash; documents of rounds 101 and
  102 that cite the old ones are dated and were not rewritten.
- Branches: `main` only.
