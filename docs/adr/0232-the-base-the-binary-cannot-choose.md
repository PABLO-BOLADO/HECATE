# ADR 0232 · The base the binary cannot choose

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 98 (phase 3, T29–T38)
- **Rules:** R7, R142, R149, R150, R151, R158, R164, R166, R169, R175.4, R176
- **Supersedes:** the figure *"capacidad 71,4153, cruza_el_objetivo: true"* of phase 2
  (`examples/preservacion-v98.json`) **as a property of the product**. The measurement was right;
  what was wrong is the base it assumed, and that is declared here.

## 1 · What phase 3 was asked to do, and what it found

The prompt asked to wire the conditional activation into the binary (`T30`), prove it with three
end-to-end tests (`T31`) and measure 60 generations (`T32`). Before writing a line, T29 checked
that the instrument measured **the configuration the product executes** (R142). It does not.

Phase 2 measured `preservacion_con_marcador` with the base chosen by each cell's **declared
`confianza`** and got **0 destroyed, 9 created, 20 of 22** → `capacidad 71,4153`, which crosses
70,92. That `confianza` is a legitimate signal under R175.4 — it is what the cell declares about
*this* answer, and it varies per task (0,8445 → 0,9995) rather than being a constant per cell, so
using it is **not** a router over past performance. Its problem is different: **it does not travel.**

```rust
pub struct CompletionResponse {
    pub text: String,
    pub tokens: Option<u32>,
    pub latency_ms: Option<f64>,
    pub backend: BackendKind,
}
```

`PromptResponse` (`crates/core/hecate-node/src/ingress.rs`) carries `text`, `backend`, `model_id`,
`served_by`, `served_by_local`, `mode`, `expert`, `estimated_latency_ms`, `latency_ms`, `tokens`,
`forwarded` and `routing_note`. **No per-answer confidence exists in either type.**

## 2 · Every base the binary can choose, measured

Same 22 tasks, same judge, same dump, cost with its scope (R176) at 1,7456 tokens per word.
**Zero generations** (R138). `examples/base-que-el-binario-puede-elegir-v98.json`.

| rule | base | g/22 | destroyed | Δ axis | tok | Δ tok | **net** | **capacity** | wireable |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `una_celula[First]` | none | 11 | 11 | +0,0000 | 45,275 | −0,1471 | −0,1471 | 69,1229 | yes |
| **`confianza+marcador`** | highest declared `confianza` | **20** | **0** | +2,4545 | 54,103 | −0,3092 | **+2,1453** | **71,4153** | **NO** |
| `reclutamiento+marcador` | the first to answer | 14 | 8 | +0,8182 | 54,265 | −0,3117 | +0,5065 | 69,7765 | yes |
| **`corroborada+marcador`** | the conclusion most cells repeat | **15** | 7 | +1,0909 | 54,265 | −0,3117 | **+0,7792** | **70,0492** | **yes** |
| `mas_larga+marcador` | the longest text | 14 | 8 | +0,8182 | 54,265 | −0,3117 | +0,5065 | 69,7765 | yes |

Six further rules were tried and none exceeds **15 of 22**: `reclutamiento`, `mas_larga`,
`corroborada`, `mayoria_declarada`, `todas_las_conclusiones`, `base_y_mayoria`. The threshold with
the conditional cost is **19 of 22** (`docs/operations/errata-alcance-v98.md`). **No available and
legitimate base reaches it.**

The two remaining candidates are not legitimate, and saying why matters more than saying no:

- `PeerReliability::calidades()` — the pair's **historical** reliability. Choosing the base with it
  is the router that R7 and R175.4 forbid: it optimises the dispatch the axis uses as its rival.
- `evaluator.score()` — the judge's own note. The note is **what is being measured**; selecting with
  it is the oracle that round 81 paid for with 6/0 and `p = 0,031`.

## 3 · The mechanism, named (R169)

**The gain was never the marker: it is the base.** In the 11 tasks that only the tissue solves, the
base by confidence is **always `qwen2.5-3b`** and the base by recruitment order is **always
`llama-3.2-3b`**; they coincide in **0 of 22**.

And the marker fires **0 times** outside the confidence ordering, because in **7 of 22** tasks the
base chosen by recruitment order has **no readable conclusion** (`respuesta_final` → `None`): there
is nothing to preserve. The marker can only declare a conclusion that exists. That is not a defect
of the marker — it is that **without the right base there is nothing to save.**

`llama-3.2-3b` has the best **global** score in the pool and is the **wrong** base precisely in the
tasks where the tissue is the only thing that gets it right.

## 4 · What this reopens (R158)

`examples/preservacion-v98.json`, committed in phase 2 (`ed38584`), publishes
`capacidad: 71,4153` and `cruza_el_objetivo: true` for the governing rule. **That figure assumes a
base chosen by `confianza`, which the binary cannot choose.** With the best available base the same
rule gives **70,0492**: it does not cross. The artifact is marked `superado_por` this ADR (R123).

The same applies to the phase-1 projection: **`70,7069` also assumes `g = 17`**, and `g = 17` comes
from composing with the confidence base. It is not an independent scenario.

## 5 · The decision

1. **It is not wired.** T30 closes `propuesta_con_ADR`, not `cerrado`. The patch exists, is reviewed
   (`%TEMP%/p98-t30-final.rs`) and **does not enter**.
2. **T31 and T32 are not executed.** With no change in the binary there is no end-to-end test to
   write (R151) and no 60 generations to spend. **P5 is published `no medible`**, not fulfilled
   (R166) — the honest fourth state, not a green.
3. **The price is published** (R150): adding `confianza: Option<f32>` to `CompletionResponse` and
   propagating it through `PromptResponse` touches **R149** ("the generation contract is one") and
   requires measuring the five backends. It is **a round, not a ticket**. Command:
   `.venv/Scripts/python.exe scripts/compute-capacity.py --json`.
4. **What belongs to the next prompt is named**: a per-answer confidence in the contract, measured on
   all five backends. That is the only path that makes the 20 of 22 executable.

## 6 · Verdict, and what it is not (R75, R82)

`veredicto: fragil`, and **not** `artefacto`: the composition does compose — it raises the axis from
**11 to 14–17 of 22** against a single cell, which is a real effect of coordination. What does not
hold is the **base** phase 2 measured it with. A global `artefacto` verdict remains forbidden.

**With what the product can execute, round 98 closes at 70,0492 and emits a patch.** Saying so is
the result, not a failure of the work.
