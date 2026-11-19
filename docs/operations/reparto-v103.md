# Distribution of the nine open items · round 103

> **T41** · round 103 **inherits, distributes and does not consume** the nine open items of
> [`traspaso-p104.md`](traspaso-p104.md). **R25** caps open items at fifteen; there are nine, and
> this round adds none.
>
> **Round 103 · 19 November 2026.**

## 1 · The rule this table obeys

Two sessions work this repository. Without a written split they edit the same tickets. **The
handover document is not rewritten** (R123): it is a dated record of what 103-bis closed. What round
103 adds is *this* table, which says who does what next and what round 103 itself did with each item.

**Round 103 touches item 9 and only item 9** — it measures the precondition of the confidence
contract in phase 7. It does **not** claim the 3,00, and it does **not** recable the axis.

## 2 · The nine, with this round's column

| # | item | owner | round 103's column | closing criterion |
| ---: | --- | --- | --- | --- |
| 1 | an order by diversity that does not start from the weakest cell | round 104 | **not touched** | beats today's rule by ≥ 2 tasks of 140 with an interval excluding 0, and beats the shuffled control |
| 2 | smoke of the segmentation cell (`sam2-hiera-tiny`) | round 104 | **not touched** | three images segmented through the `py_torch` sidecar, each with a non-empty mask |
| 3 | smoke of the action cell (`openvla-7b`) | the holder | **not touched** | the holder accepts the model's own code and three instructions return seven numbers |
| 4 | smoke of the concept cell (`sonar-lcm`) | round 104 | **not touched** | three texts embedded as one vector per sentence |
| 5 | the remote cell (`MiniMax-M3.1-Flash`) | the holder | **not touched** | a key in `HECATE_MINIMAX_API_KEY` **and** a TLS client; three tasks answered with 200 |
| 6 | the vision-language cell (`qwen2.5-vl-3b`) | round 104 | **not touched** | three tasks with an image answered through `llama-server --mmproj` |
| 7 | which experts a task activates | round 104 | **not touched** | a hook on the gate of every MoE block for the 40 declared tasks |
| 8 | the ablation of experts, 96 generations apart | the holder | **not touched** | the holder authorises it and the engine can mask experts |
| 9 | whether the confidence contract is collectable (3,00 of margin) | round 104 | **measures the precondition**, phase 7, 40 generations | the node publishes two different `confianza` for two answers and `null` without logprobs |

## 3 · What round 103 measured, and what it therefore hands on

For item 9 the round answers **one half of one question**: does the real engine return `logprobs` by
this path? The answer lives in [`confianza-v103.md`](confianza-v103.md) and in
`examples/confianza-v103.json`, and it is either `medido: true` or `falsado` with a table.

**Whichever it is, the 3,00 stay unclaimed.** Measuring the precondition is not measuring the axis,
and cabling what you have just measured is self-certification. Item 9 therefore stays open, for
round 104, with its owner unchanged.

## 4 · The ceiling

| | count |
| --- | ---: |
| open items at the start of round 103 | 9 |
| items round 103 closed | **0** |
| items round 103 opened | **0** |
| open items at the end of round 103 | **9** |

**Nine, under the ceiling of fifteen.** A round that reports closing things it merely measured is
the defect this whole round is about; the count above is deliberately the boring one.

## 5 · Nobody is duplicated

Each row has exactly one owner and exactly one date. The four holder-owned items are the four that
need a person: a code-trust decision, a credential, and an authorisation. The five
round-104-owned items are the five that need software. **No row has two owners and no row has none**
(R26).
