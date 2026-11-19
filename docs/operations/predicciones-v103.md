# Predictions v103 — written before measuring (R12, R73)

Round 103. Base `v4.3.20`, commit `e0cefc6`. Capacity at opening **70,44**.

These seven predictions are written **before** the first production edit and sealed in
`examples/predicciones-v103-sello.json` (sha256 of this document, CRLF normalised to LF, R72). The
verdicts live **outside** the seal, in `examples/predicciones-v103-resultado.json`.

A prediction below its declared resolution is not a confirmed prediction (R126): it is published as
`cumplida`, `falsada`, or `indeterminada`, and the falsation is never re-measured (R14).

| # | prediction | falsation |
| --- | --- | --- |
| **P1** | Deriving the round yields **103**, the age of `calidad_del_banco` goes from **0** to **9**, and **no** `estado` changes | any `estado` moves — the derivation reads another artifact |
| **P2** | With the explicit flag, capacity is **70,44** exactly (Δ **0,00**) and the weight sum stays **1,00** | Δ ≠ 0,00, or sum ≠ 1,00 |
| **P3** | Rewiring the two retired-judge items moves capacity **≤ 0,001** points and with a **negative** sign: **−0,000128** | \|Δ\| ≥ 0,01, or a positive sign without an explanation |
| **P4** | `nodos_fisicos` stays at **1/3** and its `fuente` stops naming an absent file | the state rises without a real machine (R10) |
| **P5** | The `confianza` probe returns **two distinct values** for two distinct answers and **`null`** without logprobs | all equal or all `null` — published as `falsado` with the route for 104 |
| **P6** | The **7** new rules are demonstrated in red: **7 of 7** | one that stays green when its defect is injected |
| **P7** | The gate closes at **197/192/190/185**, the 190 old steps are **intact**, and `docs/verify.md` has **197** rows | a renumbered old step, or rows ≠ steps |

## The arithmetic these predictions are computed from (R133)

The capacity is the sum of the 25 weighted items:

$$\text{capacity} = \sum_{i=1}^{25} \text{weight}_i \times \text{state}_i = \mathbf{70{,}44}$$

Rewiring the two retired-judge items to the round-102 re-measurement:

$$\Delta = 0{,}04\,(0{,}6483-0{,}6701) + 0{,}04\,(0{,}5441-0{,}5255) = -0{,}000872 + 0{,}000744 = \mathbf{-0{,}000128}$$

What is missing for R38 is the subtraction, not the sum of diagnoses:

$$70{,}92 - 70{,}44 = \mathbf{0{,}48} \qquad \frac{3{,}00}{0{,}48} = 6{,}25$$

The four gate numbers after adding seven steps, with the fourth derived:

$$197 \;;\quad 197-5 = 192 \;;\quad 197-7 = 190 \;;\quad 197-5-7 = \mathbf{185}$$

## Realistic scenario, said at the opening

Capacity **70,44 ± 0,01**, patch release `4.3.21`. No minor: R38 asks for +2,00 and this round
contributes **−0,000128**. What the round delivers is the **precondition** of two routes that can
pay: the 3,00 of `capacidad_solo_tejido` (blocked because the axis is `medible: false`, p = 1,0, and
the tissue wins 11 of the 83 its resolution demands) and the 1,6667 of `nodos_fisicos` (needs a
second physical machine and its real `uname -a`).

Probability that the `confianza` probe is chargeable: **50/50**. If the engine does not return
logprobs over the `/completion` path, that result is published as `falsado` with its table and not
re-measured.
