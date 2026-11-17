# Phase 18 · The second engine the silicon can execute — closing record

> **Round 99 · the silicon half.** T151–T158. Rules R15 (what is not measured is declared),
> R175 (a cell that contributes nothing is not dispatched) and R176 (a cost with the scope of its
> application).
> **Zero generations**: probes of the machine and launches of the engine, no model answers.
>
> Verification: `python scripts/check-fase.py 18` · `python scripts/backend-v99.py --puede`

## 1 · What the phase asked, in one line

Which backends **this** machine can execute — one by one, with the probe that decides and its literal
output — instead of which backends the product has an `enum` for.

## 2 · The eight probes

| backend | state | probe | what it settles |
| --- | --- | --- | --- |
| `cuda` | **measured** | `build-gpu/.../llama-server.exe --list-devices` | `CUDA0: NVIDIA RTX PRO 500 Blackwell (6085 MiB, 5050 MiB free)` |
| `cpu` | **measured** | `build/bin/llama-server.exe` | the arm the A/B used as its floor: **18,2267 tok/s** |
| `vulkan` | **measured** | `vulkaninfo --summary` | enumerates **two** devices: Intel Arc Pro 140T (iGPU) and the RTX (discrete) |
| `rocm` | no probe | `hipcc --version` | no HIP toolchain, and the discrete card is NVIDIA |
| `sycl` | no probe | `icx --version` | no oneAPI compiler on this machine |
| `metal` | no probe | `sw_vers` | Metal is macOS; this machine is Windows |
| `npu` | no probe | `Get-PnpDevice -Class ComputeAccelerator` | the NPU is detected but no backend in the tree executes it |
| `vllm` | no probe | `importlib.util.find_spec('vllm')` | not installed |

**Three executable, five without a probe.** A backend without a probe is a legal state and travels
with its command; a backend that is assumed is not (R15).

## 3 · Two mistakes this phase made and corrected

**The first: `vulkaninfo` present was read as Vulkan unusable.** The reasoning was "the loader exists
and there is no driver to enumerate", which is a plausible story and was **wrong**. Running it shows
two physical devices, including the discrete card. The lesson is the one this project writes down
repeatedly: **a plausible story about a machine is not a measurement of it.** The check now reads the
output, not the `which`, in both directions.

**The second: the engine probe hung.** `llama-server --list-devices` in this build **starts the
server** and does not return control, so the probe timed out and the first version of `cuda` came out
`no_instalado` on a machine where CUDA demonstrably works. The fix was to **cite the measurement the
round already made** (`motor-v99.json` and `velocidad-v99.json`) instead of repeating it — which is
what R14 asks for a measurement that already exists.

## 4 · The cost of a backend swap, measured

```text
$ python scripts/backend-v99.py --coste
coste del cambio: mediana 1.055 s (rango 0.029 s, 2 arranques)
```

**1,055 s to bring the engine up on the card.** At the measured **190,80 tok/s** that is **201 tokens**
— so amortising the swap needs a run longer than 201 tokens, and the swap is decided **per phase, not
per request**.

Two things had to be fixed before this number existed:

- the first version spawned a Python interpreter per `/health` poll (~0,4 s each): three launches with
  polls every 250 ms ate the budget before measuring anything. It polls **in process** now.
- the engine **dies silently** without the CUDA runtime on `PATH` — `bin\x64`, not `bin`, code
  `-1073741515`. That cost a whole phase of this round to find and is copied from
  `velocidad-v99.py` where it was already solved.

## 5 · `celulas_disparadas` against `celulas_que_aportaron` (R175)

The first version counted how often the three best cells write **different text**, and got **132 of
140**. That number measures the diversity of language, not contribution: three different models
almost never write the same sentence. **It was discarded and the artefact says so.**

What this phase can measure is the **dispatch half** — how many cells fit in the device budget:

| model | size | fit at once in 4 613 MiB |
| --- | ---: | ---: |
| `SmolLM2-135M` | 100,6 MB | **45** |
| `SmolLM2-360M` | 258,1 MB | **17** |
| `qwen2.5-0.5b` | 468,6 MB | **9** |
| `qwen2.5-coder-0.5b` | 468,6 MB | **9** |
| `qwen2.5-coder-1.5b` | 1 065,6 MB | **4** |
| `Llama-3.2-3B` | 1 925,8 MB | **2** |
| `qwen2.5-3B` | 2 007,4 MB | **2** |

**The attribution half is cited, not re-measured** (R14): `fusion_conclusion` dispatches **420** cells
and contributes **89** — 2,36 of the 3 consulted per task leave no trace. The method that composes the
most is the one that uses the least.

## 6 · vLLM: not installed, and out of reach by capacity

```text
vLLM instalado: False · VRAM 5.97 GB · llega: False
```

**5,97 GB against a threshold of 12,0 GB.** The branch exists and the profile cannot claim it: the
threshold reads a field that `nvidia-smi` measures, not one the operator declares. Installing vLLM
would not open the branch — **the card is too small**, and that is published instead of left implicit.

## 7 · What this phase does not claim

- **It does not claim six backends work.** It claims three are executable on this machine and five
  are not, each with its probe.
- **It does not install ROCm, SYCL or Metal.** There is no hardware and no toolchain; simulating them
  would violate R10.
- **It does not claim Vulkan is used by the product.** It claims Vulkan **can enumerate this machine's
  GPUs**, which the product does not compile against.
- **It does not cable a router.** `backend-v99.py` answers "what can this silicon execute", statically.

## 8 · The eight tickets

| ticket | estado | artefacto | what it settled, with its figure |
| --- | --- | --- | --- |
| **T151** | cerrado | examples/backend-declarado-v99.json | **3 executable** (`cuda`, `cpu`, `vulkan`), **5 without a probe**, each with its literal output |
| **T152** | cerrado | examples/backend-declarado-v99.json | the swap costs **1,055 s**, measured over 2 launches, limit 150 s declared |
| **T153** | cerrado | examples/backend-declarado-v99.json | the cost's scope (R176): **1 swap per run**, **201 tokens** to amortise, not per request |
| **T154** | cerrado | examples/backend-declarado-v99.json | dispatch capacity: **2 to 45 cells** depending on the model; attribution **cited** from phase 15 |
| **T155** | cerrado | crates/core/mesh-orchestrator/src/backend_selector.rs | the profile tells the selector the truth: `is_trustworthy()` gates the card's fields |
| **T156** | cerrado | examples/backend-declarado-v99.json | vLLM **not installed** and **not reachable**: 5,97 GB against 12,0 GB |
| **T157** | cerrado | crates/core/mesh-orchestrator/src/backend_selector.rs | the `reason` names the field **and its source** (`declarada` / `medida`) |
| **T158** | cerrado | docs/operations/backend-v99.md | the second engine **is CUDA**, with a **10,4945×** factor; this document is the verdict |
