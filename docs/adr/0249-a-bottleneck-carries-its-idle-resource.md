# ADR 0249 · A bottleneck is measured with the idle resource beside it

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 100 (phase 3)
- **Rules:** R191, R134, R126

## 1 · The decision

**Any measurement that names a bottleneck publishes the utilisation of GPU, CPU, VRAM and RAM during
the measurement, with its method.** Without that table the thing is called a **candidate**, not a
bottleneck.

## 2 · The defect it closes

Twelve rounds called things bottlenecks whose utilisation was never measured. A stage that takes 40 ms
is a bottleneck if the machine is idle for the other 1 300 ms and it is not one if the card is at
95 %. **A stopwatch cannot tell those two apart**, and they are treated differently: the first is
fixed by adding work in flight, the second by buying a card.

## 3 · What it obliges

- `examples/utilizacion-v100.json`: `gpu_pct_mediana`, `cpu_pct_mediana`, `ram_libre_gib_mediana`,
  `vram_usada_mib_mediana`, `muestras` and `metodo`.
- The bottleneck table prints the share of the request **and** the utilisation in the same row.
- If the two contradict the name, **the table wins** (`R134`).

## 4 · Verification

`python scripts/arnes-v100.py --utilizacion` produces the table;
`python scripts/check-rules.py --solo-recurso-ocioso` fails when a measurement names a bottleneck with
no utilisation block.

## 5 · The measured result, and how it changed the answer

Round 100 measured the GPU at **95 %** while decoding and the CPU at **22,6 %**. The prediction that
opened the round was that the harness had become the bottleneck (53,8 %); the measurement said the
harness costs **3,4 %** at a 64-token answer and **10,8 %** at twenty. And then concurrency inside one
engine turned **29,6 tokens/s into 113,5**: the card decodes at 95 % and then **waits**.

**The bottleneck was neither the harness nor the card. It was serialisation**, and only the
utilisation table next to the time made that visible.

## 6 · What it does not decide

It does not require the utilisation of a resource that cannot be sampled. A resource that cannot be
measured is published as `null` **with the reason**, and the word "bottleneck" is still not used.
