# Phase 20 · The census, the release, and the falsification table — closing record

> **Round 99 · the silicon half.** T169–T176. Rules R28 (the release is emitted with the backlog
> managed), R110 (`EXIT=0` only counts with the last step green) and R171 (the two conditions are
> published together).
>
> Verification: `python scripts/check-fase.py 20` · `python scripts/censo-v99.py`

## 1 · The seven predictions, opened

Sealed on 2026-11-16 **before the first generation**, verified intact at the close
(`sha256 64aad55e…`), and read from their own artefacts — **none copied by hand** (R159).

| # | prediction | verdict | the figure | where it is read |
| ---: | --- | --- | --- | --- |
| **P1** | the CUDA binary sees the card | **confirmed** | `CUDA0: NVIDIA RTX PRO 500 Blackwell (6085 MiB, 5050 MiB free)` | `examples/motor-v99.json` |
| **P2** | the factor reaches ≥ 2,4176× | **confirmed** | **10,4945×** (18,2267 → 192,4766 tok/s) | `examples/velocidad-v99.json` |
| **P3** | the GPU pays exactly 1,1728 and not a thousandth more | **confirmed** | capacity **+1,17**, `latencia_p50` still **1,0000** | `examples/velocidad-v99.json` |
| **P4** | the composition is wired, 15 of 22 | **falsified** | 15 of 22 **and not wirable**: preserves **0,3636**, destroys **7** | `examples/composicion-v99.json` |
| **P5** | the five rules bite | **confirmed** | **5 of 5**, each one restored with its `sha256` | `examples/rojo-reglas-v99-silicio.json` |
| **P6** | the NPU is measured, or published as not measurable | **confirmed** | `medido: false`, **4** probes, `tops: null` | `examples/silicio-v99.json` |
| **P7** | the desktop survives the budget | **falsified** | RAM free **27,53 GB < 32,0 GB**, and already short at baseline | `examples/presupuesto-dispositivo-v99.json` |

**Five of seven.** The two that failed are **the two that promised progress** — the composition wired
and the desktop intact.

**P4 is the interesting one.** It was written assuming "a composition that wins gets wired". R172 has
forbidden exactly that since round 98, and **the seal did not include it**. A prediction that cannot
fail is not a prediction; this one could, and did.

**P7 was already failing before the engine started.** The 32 GB reserve was declared against the
machine's *total* RAM, not against what a working machine leaves free. The cell did not break the
reserve — **it found it broken**, and both readings are published.

## 2 · The census, recounted and matching the gate

| figure | counted | `metrics.json` | divergence |
| --- | ---: | ---: | ---: |
| documents (`docs/**/*.md`) | **1009** | 1009 | **0** |
| ADRs | **238** | 238 | **0** |
| distinct rules | **143** | R188 is the highest | — |
| gate steps | **165** | 165 | **0** |

**The four gate numbers travel together and the fourth is derived**: **165 / 160 / 158 / 153**.

**The first version of this census counted 239 ADRs** — it was including `docs/adr/README.md`, which is
an index. The fix was to count with **the gate's own pattern** (`docs/adr/NNNN-*.md`). A census that
counts differently from the gate produces a divergence that belongs to the census, not to the
repository, and believing it is worse than not counting.

## 3 · The hardware, as it is and as it is not

| what | state | evidence |
| --- | --- | --- |
| discrete GPU | **measured** | RTX PRO 500 Blackwell, 6113 MiB, driver 621.14 |
| the speedup it bought | **measured** | **10,4945×** over CPU, A/B interleaved |
| integrated GPU | **detected** | Intel Arc Pro 140T (32 GB) |
| CPU | **detected** | 16 physical, 16 logical, **no SMT** |
| NPU | **detected, not measurable** | `Intel(R) AI Boost`; no OpenVINO, no vendor TOPS API |

**What does not exist and is not simulated (R10):** ARM64 (never compiled), multi-node (one machine, no
Docker lab), a discrete AMD or Intel card (Vulkan enumerates the iGPU, but no SYCL backend is compiled),
vLLM (not installed **and** out of reach at 5,97 GB against 12,0 GB).

## 4 · The release decision, with its arithmetic

| | value |
| --- | ---: |
| R38 base | 68,92 |
| R38 objective | **70,92** |
| capacity at the opening | 69,27 |
| capacity at the closing | **70,44** |
| what the round added | **+1,52** |
| what R38 asks | **+2,00** |
| **verdict** | **a patch, not a minor** |

**R38 is not paid and the round does not pretend otherwise.** The silicon put 1,1728 of the 1,65 that
were missing at the opening; the composition put **zero**, because the only wirable strategy is
regressive and the only one that preserves everything does not travel in the contract.

**Condition A keeps its 80,00** and its 9,56 distance is published beside R38's 0,48 rather than
instead of it (R171). The purchase decision is raised to the holder, not lowered by an agent.

## 5 · The falsification table

| what was tried | result | why |
| --- | --- | --- |
| wire the composition | **not wired** | the only wirable arm destroys 7 of 11 existing hits (R172) |
| carry the confidence in the contract | **not done** | a round, not a ticket — and the artefact says so instead of starting it |
| measure the NPU | **not measurable** | no OpenVINO, no vendor TOPS API; 4 probes, all published |
| keep the desktop intact under load | **falsified** | the 32 GB reserve was unsatisfiable at baseline |
| claim a minor | **not claimed** | +1,52 against a +2,00 bar |

## 6 · What this round did not do, with its reason and its price

| what | why | price |
| --- | --- | --- |
| wire the composition | destroys hits that already existed | one round: `confianza` in the generation contract |
| measure the NPU | no tool publishes TOPS here | the field stays `Declared`; the node falls back to `llama.cpp` |
| a real multi-node deployment | hardware blocked at 0 % | `nodos_fisicos` keeps its 3,3333 margin untouched |
| measure ROCm, SYCL, Metal | no hardware, no toolchain | published as `no_instalado` with its probe |
| a minor release | R38 asks +2,00 and the round gave +1,52 | a patch, with the arithmetic above |
| translate the documents | the language debt belongs to phases 0–1 of this same round | measured, not translated (R170) |

## 7 · The eight tickets

| ticket | estado | artefacto | what it settled, with its figure |
| --- | --- | --- | --- |
| **T169** | cerrado | examples/predicciones-v99-silicio-resultado.json | **5 confirmed, 2 falsified**, seal verified at `64aad55e…` |
| **T170** | cerrado | docs/operations/censo-v99.md | census recounted: **1009 docs · 238 ADR · 143 rules · 165 steps**, all matching the gate |
| **T171** | cerrado | docs/operations/censo-v99.md | the debt with its price: the composition costs one round; the nodes cannot be bought |
| **T172** | cerrado | docs/operations/censo-v99.md | the unsimulated hardware, published as what it is (R10) |
| **T173** | cerrado | docs/adr/0242-release-decision-v99-silicio.md | **patch, not minor**: +1,52 against a +2,00 bar |
| **T174** | cerrado | examples/metrics.json | the cascade in the exact order: **165 / 1009 / 238** after the last `.md` |
| **T175** | cerrado | docs/verify.md | the gate read to its last step, `[165/165]`, on the commit |
| **T176** | cerrado | docs/operations/censo-v99.md | what the round did not do, with its reason and its price (§6) |
