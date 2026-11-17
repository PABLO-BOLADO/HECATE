# ADR 0252 · The measured bottleneck is serialisation: one engine with requests in flight, not several engines

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 100 (phase 3)
- **Rules:** R191, R192, R134, R164, R11

## 1 · The decision

**On this machine, sustainable throughput is bought by putting requests in flight against one engine,
not by starting more engines.** Eight requests in flight turn **29,593 tokens/s into 113,457**
(3,834×). Two processes — one on the GPU and one on the CPU — turn 45,652 into **15,566** (0,341×).
Three cells of different shapes cost **76,05 %** in oversubscription.

## 2 · The measurement, and why the prediction was wrong

The round opened with a derivation: with the GPU 10,4945× faster, inference would fall to
≈30,87 ms and the harness would become 53,8 % of the request. Measured:

| figure | predicted | measured |
| --- | ---: | ---: |
| harness share, 20-token answer | 53,8 % | **10,8 %** |
| harness in milliseconds | — | **46,3** |
| GPU utilisation while decoding | — | **95 %** |
| CPU utilisation while decoding | — | **22,6 %** |
| tokens/s, one request at a time | — | **29,6** |
| tokens/s, eight in flight | — | **113,5** |

The derivation divided a CPU-era inference time by a factor measured on a **different model**, and a
quotient of two measurements taken under different conditions is not a prediction of a third. The
utilisation table is what turned the answer around: the card decodes at 95 % and then **waits**.

## 3 · What it obliges

- The default way to use this machine is **one engine, requests in flight**, which is what `ingress`
  already does (`MAX_CONCURRENT_REQUESTS = 32`).
- Adding a second engine is **not** wired, because it was measured to lose (`R164`): 0,341× and 76 %
  oversubscription cost.
- The concurrency level is a **product decision**, not a free win: p95 grows from 1 618 ms at one
  request to 3 382 ms at eight, and both figures are published (`R11`).

## 4 · Verification

`examples/dos-procesos-v100.json`, `examples/concurrencia-v100.json`,
`examples/tres-celulas-v100.json` and `examples/utilizacion-v100.json`, all produced by
`python scripts/laboratorio-v100.py` and `python scripts/arnes-v100.py`.

## 5 · What it does not decide

It does not decide the concurrency level the product should serve at — that trades throughput against
p95 and belongs to whoever owns the latency promise. It does not extrapolate to the multi-node
deployment: one machine's oversubscription cost says nothing about two machines with a network
between them, and claiming otherwise would be the defect `R176` names.
