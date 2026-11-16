# Baseline of the silicon round, and the machine it measures

> **T89 of prompt 99, fourth reading.** Base `v4.3.16` (`8dadf7c`) · capacity **69,27** · R38
> objective **70,92** · **1,65 points short**. Every figure below is produced by the command beside
> it; a figure without a command does not enter this document.
>
> The disagreements are in [`desacuerdo-p99.md`](desacuerdo-p99.md), **Part IV**, written before this
> document and before a single line of code. This round's phases are **10 to 20** and its tickets
> **T89 to T176**, because phases 2 to 9 belong to the language half (D99-S1).
>
> **Language:** English (R170). The quoted prompt lines stay Spanish.

## 1 · The twelve figures

| # | figure | value | command |
| ---: | --- | ---: | --- |
| 1 | version in `Cargo.toml` | **4.3.16** | `grep '^version' Cargo.toml` |
| 2 | next version | **4.4.0** | `examples/metrics.json` → `next_version` |
| 3 | control-plane crates | **10** | `ls crates/core/` |
| 4 | Rust tests | **1420** (1414 run + 6 ignored) | idem → `rust_tests` |
| 5 | Python tests | **967** | idem → `python_tests` |
| 6 | gate steps | **161** | idem → `verify_steps` |
| 7 | the other three numbers | **156 / 154 / 149** | 161−5 · 161−7 · 161−5−7 |
| 8 | documents | **1001** | idem → `docs_count` |
| 9 | ADRs | **236** | idem → `adr_count` |
| 10 | quality bench tasks | **140** | idem → `quality_bench_tasks` |
| 11 | last rule · free ADR | **R183** · **0242** | `grep -oE 'regla 1[0-9][0-9] ·' scripts/check-rules.py \| sort -u -n \| tail -1` · `ls docs/adr/ \| tail -2` |
| 12 | capacity · Δ system | **69,27** · **−2,38** | `compute-capacity.py` · `check-capacity-delta.py --json` |

```text
$ python -c "import json;print(json.dumps(json.load(open('examples/metrics.json')),indent=1))"
{
 "version": "4.3.16",          "next_version": "4.4.0",
 "rust_tests": 1420,           "rust_tests_run_default": 1414,   "rust_tests_ignored": 6,
 "python_tests": 967,
 "verify_steps": 161,          "verify_steps_without_rust": 156,
 "docs_count": 1001,           "adr_count": 236,
 "control_plane_crates": 10,   "quality_bench_tasks": 140
}
```

```text
$ python scripts/check-capacity-delta.py --json
{"capacidad_vigente": 69.27, "capacidad_con_umbrales_base": 62.36, "linea_base": 64.74,
 "linea_base_de": "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)",
 "delta_sistema": -2.38, "delta_definicion": 6.91, "minimo": 2.0, "cumple": false}
```

**All twelve reproduce.** This is the second reading of prompt 99 whose opening table needs no
correction; the first was the language half, and it corrected nothing either. The four step numbers
travel together — 161 is the total, 156 without Rust, 154 without Python, 149 with neither, and the
fourth is derived, never typed (`count-tests.sh` aborts if `STEP_TOTAL` does not match the `section`
invocations).

## 2 · The machine, field by field, with its `FieldSource`

This round's whole subject is that a profile may **say** something the silicon does not do. So every
figure below carries not only its value and its command but its **provenance**, in the vocabulary the
crate already has (`crates/core/mesh-profiler/src/capability.rs:83`): `Measured` (a benchmark in this
crate), `Detected` (reported by the OS or the driver), `Declared` (the operator said so, unverified),
`Absent` (not available). `is_trustworthy()` admits the first two and only the first two.

| field | value | source | command |
| --- | --- | --- | --- |
| `gpu_name` | **NVIDIA RTX PRO 500 Blackwell Generation Laptop GPU** | `Detected` | `nvidia-smi --query-gpu=name --format=csv,noheader` |
| `gpu_vram_gb` | **6 113 MiB** (5,97 GiB) | `Detected` | `nvidia-smi --query-gpu=memory.total --format=csv,noheader` |
| `gpu_driver` | **621.14**, CUDA UMD **13.5** | `Detected` | `nvidia-smi` (header row) |
| `igpu_name` | **Intel(R) Arc(TM) Pro 140T GPU** | `Detected` | `Get-CimInstance Win32_VideoController` |
| `cpu_name` | **Intel(R) Core(TM) Ultra 7 255H** | `Detected` | `Get-CimInstance Win32_Processor` |
| `cpu_cores` | **16 physical / 16 logical** | `Detected` | idem — Arrow Lake has **no SMT**, so physical *is* logical |
| `ram_gb` | **63,49** | `Detected` | `(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB` |
| `npu_tops` | **0,0** — and it can only ever be `Declared` | `Absent` | `grep -rn with_declared_npu --include=*.rs crates/` |
| `disk_type` | see `mesh-profiler` | `Detected` | — |
| **`backend` of the engine** | **`cpu`** | `Detected` | `llama-server.exe --list-devices` → `(none)` |
| **`n_gpu_layers`** | **0** | `Detected` | idem |
| **`vram_disponible_mib`** | **5 876** | `Detected` | `nvidia-smi --query-gpu=memory.free --format=csv,noheader` |

**The row that matters is `npu_tops`.** It reads `Absent` here because there is no detection path for
the NPU in this workspace: the only writer is `ProfileOptions::with_npu_tops`, which marks the field
`Declared` by construction. And `select_backend` routes `npu_tops > 0,0` to `BackendKind::Mlc`. That
combination is D99-S5, and it is why R188 cannot be written as the prompt words it without deleting a
backend.

## 3 · The device budget, and what it leaves

The prompt's §5.5 reserves enough of the machine that the desktop survives. The machine can host it,
measured rather than assumed:

| resource | total | reserved | assignable | command |
| --- | ---: | ---: | ---: | --- |
| VRAM | **6 113 MiB** | 1 500 MiB | **4 613 MiB** | `nvidia-smi --query-gpu=memory.total` |
| RAM | **63,49 GB** | 32 GB | **31,49 GB** | `Win32_ComputerSystem.TotalPhysicalMemory` |
| threads | **16** | 4 | **12** | `Win32_Processor.NumberOfCores` |

The model this round measures is **468,63 MiB = 491 400 032 bytes**
(`qwen2.5-0.5b-instruct-q4_k_m.gguf`, sha256
`74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`), so VRAM is not the binding
constraint and neither is RAM. **Threads are**, and they are the one the round must actually budget.

**The unit matters here.** `docs/benchmarks/llama-cpp-setup.md` publishes this model as **468,6 MB**;
468,6 is its size in **MiB**, and in MB it is **491,4**. The figure was right and the unit was not —
which is the same defect R168 forbids for margins, and it is fixed in this round's budget document
rather than repeated.

What the tree does **not** have is a mechanism that enforces the reservation. `host_guard.rs` decides
`Continue` / `Downgrade` / `Pause` from a `current_load` the caller supplies, at 0,70 / 0,80 / 0,85,
and its own docstring records that it does not impose OS limits. So P7 — *the desktop survives* — is
not a property the current code has. It is a property this round has to **measure**, and the honest
form of the measurement is: state the budget, run under it, and report the machine's own figures
before, during and after.

## 4 · What the round can pay, and with how many levers

`throughput` is the only speed item the GPU can move, and it is **one** item, not two:

| item | weight | state now | state saturated | points gained |
| --- | ---: | ---: | ---: | ---: |
| `throughput` | 0,02 | **0,4136** | 1,0000 | **+1,1728** |
| `latencia_p50` | — | **1,0000** (1 298,1 ms vs 1 430,0) | 1,0000 | **0,0000** |

```bash
$ python -c "
import json;t=json.load(open('examples/calidad-banco-v94-analisis.json',encoding='utf-8'))['throughput']
print('tokens/s', t['agregado_tokens_por_s'], 'estado', t['estado_contra_la_meta'], 'n', t['n_muestras'])
print('factor para saturar', round(40.0/t['agregado_tokens_por_s'], 4))
"
tokens/s 16.5449 estado 0.413622 n 140
factor para saturar 2.4176
```

The two items are not independent — the artifact's own denominator is
`sum(latencia_ms)/1000 de las mismas muestras`, so `throughput` is latency read into a token count
(D99-S4). A speedup raises one and lowers the other, and the other is already capped. **The whole
payoff is 1,1728 points, and it needs 2,4176×.**

## 5 · The promise, in one line

```
69,27  (hoy)                     capacity
+1,1728  throughput saturado     needs 2,4176x on the same 140 tasks
+0,7792  composicion corroborada+marcador   15 of 22, already measured
=71,2220                         objective 70,92 -- 0,3020 of margin
```

**The composition half is already measured and not yet wired:** 15 of 22 cells preserve their hits,
net `+0,7792`, which is what takes 69,27 to 70,0492. The throughput half is not measured and is what
this round exists to produce. If the GPU delivers the full 2,4176×, capacity lands at **71,2220** and
R38 is paid with 0,3020 to spare. If it delivers half, capacity lands at **70,63** and **R38 is not
paid** — and the round publishes that, with its table.

## 6 · What this baseline does not claim

- **No GPU figure exists in this document.** The binary answers `--list-devices` with `(none)`, the
  toolkit is not installed at the moment of writing, and R10 forbids inventing a number for hardware
  that has not produced one. What §2 records is the **card**, not its use.
- **The 2,4176× is a requirement, not a prediction.** Whether a 0,5 B model on a laptop Blackwell GPU
  reaches 40 tok/s is the question P1 asks; it is plausible — the model is small — and plausible is
  not measured.
- **The device budget is stated, not enforced.** P7 measures it.
