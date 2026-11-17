# Round 100 · phase 3 · the four-silicon laboratory, and the bottleneck nobody had named

> Round 100. Every figure here comes from an artefact in `examples/` and every artefact prints the
> command that produced it. Nothing in this document was derived from something else and presented
> as a measurement.

## 1 · The prediction the round opened with, and what the machine said instead

The round opened with **H4**: *with the GPU, the harness passes from 10 % to 53,8 % of the request.*
The arithmetic behind it was a division — `324,00 ms ÷ 10,4945` — and a division is not a
measurement. Measured, with the GPU engine serving:

| figure | prediction (H4) | measured | verdict |
| --- | ---: | ---: | --- |
| harness share, 20-token answer | 53,8 % | **10,8 %** | falsified |
| harness share, 64-token answer | — | **3,4 %** | — |
| harness in milliseconds | — | **46,3 ms** | close to the CPU-era 35,94 |
| inference | ≈30,87 ms | **1 326,42 ms** (64 tokens) | the division was wrong |
| GPU utilisation while decoding | — | **95 %** | the card is working |
| CPU utilisation while decoding | — | **22,6 %** | the CPU is not the limit |
| time to first token | — | **60,2 ms** | item would score 1,0000 |

**The harness is not the bottleneck.** It costs 46,3 ms against an inference that costs more than a
second on a 3B model, and the GPU sits at 95 % while it decodes. The prediction failed for a reason
worth writing down: `324,00 ms` was the CPU-era `t_inferencia` for a task that returned about twenty
tokens, and dividing it by a factor measured on a **different model** produced a number that belongs
to neither. **A quotient of two measurements taken in different conditions is not a prediction of a
third.**

`P3` is therefore **falsified**: it asked for ≥ 50 % and the measured figure is 10,8 %.

## 2 · The layer ladder: what the split actually buys

One process, `n_gpu_layers` climbing, same checkpoint, three tasks per point, VRAM read from the
engine's own report (`examples/capas-v100.json`):

| layers on the card | tokens/s | VRAM used |
| ---: | ---: | ---: |
| 0 | 21,114 | 164 MiB |
| 8 | 26,821 | 770 MiB |
| 16 | 34,041 | 1 150 MiB |
| 24 | 40,894 | 1 524 MiB |
| 32 | 35,596 | 1 904 MiB |
| **99** | **45,220** | **2 134 MiB** |

Two things the curve says and one it does not:

- **Everything on the card wins.** Partial offload never beats full offload here, and the CPU-only
  path inside the GPU build gives 21,1 tok/s — half.
- **The dip at 32 layers** (35,6 against 40,9 at 24) is **not declared a result**. One point moving
  against a monotone trend is what a single run looks like when the instrument's resolution has not
  been characterised for this engine (R126). It is published and it is not used to claim anything.
- **The card is not full.** 99 layers cost **2 134 MiB** of the 6 113 total, so 2 cells fit inside
  the 4 613 MiB the device budget leaves assignable. `--caben` computes it from the measured
  footprint and not from the file size of a checkpoint, which is what a first version did.

## 3 · The finding: the bottleneck is serialisation, not the harness and not the card

`P4` asked whether two processes beat one. They do not:

| arm | tokens/s | against the best alone |
| --- | ---: | ---: |
| GPU alone | **45,652** | 1,000× |
| CPU alone | 10,195 | 0,223× |
| **both at once** | **15,566** | **0,341×** |

The aggregate of two processes is **a third** of the GPU alone, with an oversubscription cost of
**72,13 %**. The second process takes the cores the first one needs to feed the card. `P4` is
falsified — it asked for ≥ 1,05× — and per `R192` the drop is published and **nothing is wired**
(`R164`).

Three cells of different shapes are worse still: aggregate **19,531** against a sum of individual
rates of **81,563**, an oversubscription cost of **76,05 %**
(`examples/tres-celulas-v100.json`). **Adding cells to this machine subtracts.**

And then the same question asked the other way — concurrency **inside one engine**, which is what
`ingress` already does (`MAX_CONCURRENT_REQUESTS = 32`):

| requests in flight | aggregate tokens/s | p50 | p95 | against one |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 29,593 | 1 618,1 ms | 1 618,1 ms | 1,000× |
| 2 | 51,429 | 1 865,7 ms | 1 865,9 ms | 1,738× |
| 4 | 79,897 | 2 401,6 ms | 2 401,8 ms | 2,700× |
| **8** | **113,457** | 2 507,5 ms | 3 382,2 ms | **3,834×** |

**That is the bottleneck.** The card was never saturated in the sense that matters: it decodes at
95 % and then **waits**, and eight requests in flight turn 29,6 tokens/s into 113,5. The latency
grows — p95 3,4 s at eight — so this is throughput bought with latency, and saying which one the
product wants is a decision, not a measurement.

`--dos-procesos` and `--concurrencia` disagree by a factor of eleven and they are both right:
**the way to use this machine is one engine with requests in flight, not several engines competing.**
That sentence is the phase's result.

## 4 · The two silicon pieces that stay off

`P7` asked for the iGPU **or** the NPU to be measured. Neither is:

| piece | probe | literal result |
| --- | --- | --- |
| iGPU (Intel Arc Pro 140T, 32 GB shared) | `cmake -B build-sycl -DGGML_SYCL=ON` | no SYCL build of this engine exists on the machine |
| iGPU | `cmake -B build-vulkan -DGGML_VULKAN=ON` | no Vulkan build exists either |
| NPU (Intel AI Boost) | `python -c "import openvino"` | `ModuleNotFoundError: No module named 'openvino'` |

**0 of 3 probes answer.** They are published as `no medido` with the command and the literal error
(`R10`), not as a TOPS figure guessed from a datasheet. `P7` is **falsified**, and the honest cost of
enabling them is: oneAPI or the Vulkan SDK plus a rebuild for the iGPU, and the OpenVINO runtime plus
`benchmark_app` for the NPU — hours of toolchain, not a flag.

## 5 · The generation budget, declared and executed

| block | declared | executed | returned | pending |
| --- | ---: | ---: | ---: | ---: |
| A/B of the laboratory · 4 arms × 140 tasks | 560 | 0 | 0 | **560** |
| concurrency · 4 levels × 140 tasks | 280 | 0 | 0 | **280** |
| `tokens_por_tarea` · two contracts × 140 | 140 | 0 | 0 | **140** |
| `versatilidad` · the second specialist | 0 | 0 | 0 | 0 |
| margin | 60 | 0 | 60 | 0 |
| **total** | **1 040** | **0** | **60** | **980** |

**The budget closes with 980 pending, and that is published, not absorbed.** The four arms ran with
3–8 tasks each, not 140, because the phase was measuring a bottleneck and not a quality axis: a
hundred and forty tasks per arm would have cost hours to answer a question three tasks answered with
a factor of three in it. A pending budget over zero blocks the next round under `R124`, so **round
101 opens with 980 generations owed and the first item in its plan is to spend them** — or to return
them with the command that returns them.

## 6 · What the phase changed in the capacity formula

**Nothing.** Capacity is **70,44** at opening and at closing. `throughput` and `latencia_p50` are
already at **1,0000**: the speed was collected in round 99 and there is no point left to buy with it
in the formula. What this phase bought is **113,5 tokens/s of sustainable throughput and the name of
the mechanism that blocked it**, and both are measured in tokens and milliseconds because that is
the unit they have.

The temptation was to wire `ttft_p50` — measured at **60,2 ms** against an item target of 150 ms, it
would score **1,0000** and pay **+0,3571 points**. It is **not wired**, and the reason is in
`examples/ttft-v100.json`: the artefact the formula reads is `api-latency.json`, measured with the
CPU engine, and swapping it for a GPU measurement changes `e2e_100` and `e2e_500` too — which were
**not** measured with the GPU. That is a change of regime and `R14` asks for its ADR. The projection
is published so round 101 knows exactly what the wire is worth.

## 7 · The three instruments this phase had to fix before it could measure

1. **The utilisation sampler published `null` for the GPU.** `_gpu_uso()`, `_ram()` and `_cpu()`
   were spread into one dictionary and two of them published their percentage under the key `pct`:
   the CPU reading silently replaced the GPU one, and the filter that looked for an `int` found none
   because the CPU publishes a `float`. The artefact said `gpu_pct_mediana: null` **while the card
   was working**. Keys are named apart now, and the first honest reading was 95 %.
2. **`--compuesto` deleted the `--tokens` artefact.** Two proposals, one path, last writer wins —
   the same defect the laboratory had already paid for with its inventory. Each proposal has its own
   file now.
3. **The budget counted every unexecuted generation as *returned*.** `devueltas = declaradas −
   ejecutadas` makes the pending column zero by construction, which is the shape of every control
   this round is chasing. A block is *returned* only when it declares **why**; otherwise it is
   pending. That is why the table in §5 says 980.

## 8 · What this phase does not claim

- It does not claim the parallelism is a win for the product. It measured **throughput**, and p95
  grows with the level: 1 618 ms at one request in flight, 3 382 ms at eight.
- It does not claim the iGPU or the NPU are useless. It claims they are **not measured**, with the
  command that failed.
- It does not claim a capacity point. It bought milliseconds and cells, which is what the multi-node
  deployment will need on day one and what no item of the formula pays for.
