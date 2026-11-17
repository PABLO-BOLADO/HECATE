# Phase 17 · The NPU: measure it or publish that it cannot be measured — closing record

> **Round 99 · the silicon half.** T143–T150. Rules R10 (hardware blocked is documented, not
> simulated) and R188 (a declared capability does not route).
> **Zero generations.** Verification: `python scripts/check-fase.py 17`

## 1 · What the phase asked, in one line

The Intel Core Ultra 7 255H has an NPU. The selector would use it if `npu_tops > 0.0`. The only
writer of that field is `with_declared_npu()`, a hand call. **Either measure it, or publish that it
cannot be measured** — and this phase publishes.

## 2 · The NPU is there, and it is named

```text
$ Get-PnpDevice -Class ComputeAccelerator
Intel(R) AI Boost
```

**`dispositivo_presente: true`.** The hardware exists and the operating system names it. That is not
the same as being able to use it, and the difference is the whole phase.

## 3 · Four probes, and what each one returned

| probe | result | what it settles |
| --- | --- | --- |
| `Get-PnpDevice -Class ComputeAccelerator` | **`Intel(R) AI Boost`** | the device exists |
| `Win32_PnPEntity` with `AI Boost\|VPU\|Neural\|NPU` | **`Intel(R) AI Boost`** | it is not a coincidence of one API |
| `benchmark_app` (OpenVINO) on `PATH` | **`null`** | **there is no tool that publishes TOPS** |
| `git grep with_declared_npu crates/` | **5** | five call sites, all declarations |

## 4 · The result is `medido: false`, and that is a result (R10)

```json
{
  "dispositivo_presente": true,
  "se_puede_medir": false,
  "tops": null,
  "medido": false,
  "source": "Declared",
  "por_que_no_se_mide": "no hay OpenVINO ni una herramienta de medida del NPU instalada…"
}
```

**`tops: null` is not a zero and not a placeholder.** It is the honest state: the number does not
exist in this machine and inventing one would be the exact defect this project keeps finding. A `no
medido` travels with its command; a `0,0` would travel with nothing.

**And the consequence is published with it:** `npu_tops` stays `Declared`, `is_trustworthy()` returns
`false`, and `select_backend()` therefore **falls back to `llama.cpp`** with a reason that names the
field and its source. The NPU is a dormida capability, not a measured one.

## 5 · The promotion path exists and is named, not suppressed

R188 does not delete the `Mlc` branch — it makes it **require an act**:

```rust
// crates/core/mesh-orchestrator/src/backend_selector.rs
} else if profile.npu_tops > 0.0 && npu_source.is_trustworthy() {
    (BackendKind::Mlc, format!("sin VRAM y {:.1} TOPS de NPU ({}): MLC compila para el NPU", …))
```

To reach it, someone has to call `set_source(NPU_FIELD, FieldSource::Detected)`. **That act is what
gets audited**, and two tests prove the branch is still reachable. A rule that reached the same
outcome by deleting the branch would be a suppression, and a suppression is not a control.

## 6 · What this phase does not claim

- **It does not claim the NPU is useless.** It claims nobody has measured it, which is different.
- **It does not claim OpenVINO would work.** It claims OpenVINO is not installed, and that no vendor
  tool on this machine publishes TOPS.
- **It does not claim the `Mlc` route is validated.** It claims the route is reachable and gated.
- **It does not simulate an NPU.** R10: blocked hardware is documented, not faked.

## 7 · The eight tickets

| ticket | estado | artefacto | what it settled, with its figure |
| --- | --- | --- | --- |
| **T143** | cerrado | examples/silicio-v99.json | the NPU exists: **`Intel(R) AI Boost`**, by two independent probes |
| **T144** | falsado | examples/silicio-v99.json | **there is no way to benchmark it here**: no OpenVINO, no vendor TOPS API. `medido: false` |
| **T145** | cerrado | examples/silicio-v99.json | no TOPS to report, so the field stays **`Declared`** and is published as such |
| **T146** | cerrado | examples/silicio-v99.json | the published result **is** that it cannot be measured, with its **four** attempts |
| **T147** | cerrado | crates/core/mesh-profiler/src/profile.rs | the promotion path exists: `set_source(NPU_FIELD, Detected)` |
| **T148** | cerrado | crates/core/mesh-profiler/src/capability.rs | `with_declared_npu` keeps its meaning, and its test with it |
| **T149** | cerrado | scripts/check-rules.py | R188 written **with its exception named**, not with a deletion |
| **T150** | cerrado | crates/core/mesh-orchestrator/src/backend_selector.rs | the `Mlc` route still reachable, proven by two new tests |

**T144 closes `falsado` and that is the whole point of the phase.** The ticket asked for a benchmark;
the measurement says no benchmark is possible on this machine. R51 allows it to close falsified with
its table, and the table is §3.
