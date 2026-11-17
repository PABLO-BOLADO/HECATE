# Phase 3 · closure record — the four-silicon laboratory

> Round 100. Verification: `python scripts/check-fase.py 3`.
> Declaration: `examples/laboratorio-v100.json` · inventory: `examples/silicio-v100.json`.
> **This record is partial and says which part.** The laboratory is declared and its silicon is
> inventoried; the arms themselves have not been powered.

## 1 · The inventory: two of four silicons can run a model today

| silicon | state | command |
| --- | --- | --- |
| cpu | **medido** | `C:\hecate-engines\llama.cpp\build\bin\llama-server.exe` |
| gpu | **medido** | `C:\hecate-engines\llama.cpp\build-gpu\bin\Release\llama-server.exe` |
| igpu | `Absent` | `cmake -B build-sycl -DGGML_SYCL=ON` |
| npu | `Absent` | `python -c "import openvino"` |

The two absent ones are published with the literal command that would change their state, and no
backend is simulated (R10). The iGPU has no SYCL or Vulkan build of this engine on the machine; the
NPU does not expose its TOPS through a route this repository can read.

**The two binaries are not symmetric and that has bitten before:** the CPU build has no `Release/`
directory and the GPU build does. Using one path for both is how a CPU run gets reported as a GPU run,
which is exactly what R184 exists to prevent.

`socket` note: `llama-server --list-devices` **starts the server** in this build and hangs, so the
probe is the existence of the file, and the artefact says so instead of pretending to have enumerated
devices.

## 2 · The four arms, declared before powering any of them

| arm | cells | silicon | expectation |
| --- | ---: | --- | --- |
| A | 1 | gpu | the reference: one process is the ceiling of the system |
| B | 1 | cpu | if B and A agree, what is measured is the process and not the silicon |
| C | 2 | gpu + cpu | does not share VRAM, but shares RAM, bus and scheduler |
| D | 2 | gpu + gpu | **the negative control**: most likely to make the aggregate worse |

Every arm carries the five figures R192 demands, **present and null** before measuring:
`tokens_s_individual`, `tokens_s_aggregado`, `n_celulas`, `reparto`, `sobrecoste_pct`. A null is a
declared absence; a missing key is a check that cannot see it.

**D is declared because it is expected to lose.** An arm defined after seeing the aggregate is an arm
defined to win.

**The experiment that decides is C against A.** If two cells on different silicon cannot beat the best
one alone, parallelism buys no aggregate on this machine, and that gets published without decoration.

## 3 · The budget, measured rather than assumed

| figure | value | how |
| --- | ---: | --- |
| VRAM total | 6 113 MiB | `nvidia-smi --query-gpu=memory.total` |
| VRAM used at probe time | 0 MiB | nothing was loaded, so `cabe_dos_celulas` is optimistically computed |
| model file | 1 MiB | `data/ncm-transformer-v1.pt`, and the file size is a **lower bound** |

The file size is a lower bound because a loaded model also needs context, compute graph and cache.
`cabe_dos_celulas` is therefore published as optimistic with arm D named as what actually measures it.

## 4 · The tickets

| ticket | state | artefact | what it left behind |
| --- | --- | --- | --- |
| **T48** | cerrado | examples/silicio-v100.json | **2 of 4** silicons can run a model; the other two are `Absent` with their command |
| **T59** | cerrado | examples/laboratorio-v100.json | four arms with the five figures of R192, all null, control negative declared |
| **T60** | cerrado | examples/silicio-v100.json | 6 113 MiB, model fits twice, VRAM used reads 0 and says why |

**Everything from T61 to T88 is still open**, and it is the part that generates: 1 040 declared
generations, the arms actually powered, `versatilidad` measured with a second specialist, the
efficiency items. Declaring a laboratory is not running one, and this record does not claim otherwise.

## 5 · The defect the laboratory found in itself

The first version wrote the silicon inventory and the arm declaration to the **same file**. Declaring
the arms deleted the measurement T48 had just produced, and nothing complained: the file was valid
JSON with valid keys.

That is last-writer-wins inside a single artefact — the same shape as the language census overwriting
its own dated record, and the same shape as R188's check that existed in the record and not in the
tree. There are now two artefacts with two readers: `silicio-v100.json` for the inventory and
`laboratorio-v100.json` for the arms.

## 6 · What has not been measured, said plainly

- No arm has been powered. Not one token has been counted.
- The iGPU and the NPU are `Absent`, which is a state and not a result.
- The 1 040 generations of the round's budget have not been executed; `check-presupuesto-v100.py`
  does not exist yet.
- `versatilidad` is still 0 of 2 categories, and it is the only zero that can be collected.
