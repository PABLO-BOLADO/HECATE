# The second engine this silicon can execute — verdict

> Round 99 · generated from `examples/backend-declarado-v99.json`.
> Regenerate with `python scripts/backend-v99.py --veredicto`

## The verdict, in one line

**The second engine is CUDA, and it is already in use**: it multiplies the tokens per second by
**10,4945** over the same tasks on the same model, measured A/B interleaved. The third is Vulkan,
which the machine supports and the product does not compile. The fifth that matters — **vLLM** — is not
reachable, and not because it is missing: because the card is too small.

## What the silicon can execute

| backend | state | probe |
| --- | --- | --- |
| `cuda` | **medido** | `build-gpu/bin/Release/llama-server.exe --list-devices` |
| `cpu` | **medido** | `build/bin/llama-server.exe` |
| `vulkan` | **medido** | `vulkaninfo --summary` |
| `rocm` | `no_instalado` | `hipcc --version` |
| `sycl` | `no_instalado` | `icx --version` |
| `metal` | `no_instalado` | `sw_vers` |
| `npu` | `no_instalado` | `Get-PnpDevice -Class ComputeAccelerator` |
| `vllm` | `no_instalado` | `importlib.util.find_spec('vllm')` |

**Three of eight.** A backend without a probe is published as `no_instalado` **with its command**, not
as "not supported": those are two different claims and only one of them is measured.

## What each one bought, or did not

| backend | what it gives | why not more |
| --- | --- | --- |
| `cuda` | **10,4945×** on the same 25 requests, same model | the item `throughput` saturates at 2,4176×, so the surplus is not paid by the formula |
| `cpu` | the floor the A/B compares against: **18,2267 tok/s** | it is the baseline, not a candidate |
| `vulkan` | enumerates **both** GPUs, including the discrete one | the product has no SYCL/Vulkan backend compiled |
| `rocm` | nothing | no HIP toolchain, and the discrete card is NVIDIA |
| `sycl` | nothing | no oneAPI compiler |
| `metal` | nothing | macOS only |
| `npu` | nothing | the device exists; no backend in the tree executes it |
| `vllm` | nothing | **5,97 GB of VRAM against a 12,0 GB threshold** |

## The cost of choosing

Changing backend costs **1,055 s** of wall clock — measured, not estimated. At 190,80 tok/s that is
**201 tokens**, so the swap is amortised only by a run longer than that. **The backend is decided per
phase, not per request**, and the artefact publishes the scope of that claim (R176).

## The one thing that is not measurable here

**How much aggregate throughput three cells would get in parallel on one card.** The budget says
between 2 and 45 cells fit depending on the model, but fitting is not the same as sharing: the card has
one memory bus and the law of diminishing returns is not modelled anywhere in this repository. It is
published as not measured rather than estimated from the cell count.
