# Baseline of round 99, and the three findings with their command

> **T1 of prompt 99.** Base `v4.3.16` (`efdcf20`) · capacity **69,27** · R38 objective **70,92** ·
> **1,65 points short**. Every figure below is produced by the command beside it; a figure without a
> command does not enter this document.
>
> The disagreements between the prompt and the tree are in [`desacuerdo-p99.md`](desacuerdo-p99.md),
> written **before** this document and before a single line of code.
>
> **Language:** English (R170). The quoted prompt lines stay Spanish.

## 1 · The thirteen figures

| # | figure | value | command |
| ---: | --- | ---: | --- |
| 1 | version in `Cargo.toml` | **4.3.16** | `grep '^version' Cargo.toml` |
| 2 | next version | **4.4.0** | `examples/metrics.json` → `next_version` |
| 3 | control-plane crates | **10** | `ls crates/core/` |
| 4 | Rust tests | **1420** (1414 run + 6 ignored) | `examples/metrics.json` → `rust_tests` |
| 5 | Python tests | **967** | idem → `python_tests` |
| 6 | gate steps | **157** | idem → `verify_steps` |
| 7 | the other three numbers | **152 / 150 / 145** | 157−5 · 157−7 · 157−5−7 |
| 8 | documents | **993** | idem → `docs_count` |
| 9 | ADRs | **232** | idem → `adr_count` |
| 10 | quality bench tasks | **140** | idem → `quality_bench_tasks` |
| 11 | last rule · free ADR | **R179** · **0238** | `grep -oE 'R1[0-9][0-9]' scripts/check-rules.py \| sort -u -V \| tail -1` · `ls docs/adr/02*.md` |
| 12 | capacity | **69,27** | `compute-capacity.py --json` |
| 13 | Δ of system against `v4.1.0` | **−2,38** | `check-capacity-delta.py --json` |

**The thirteen are the opening state, read before this round wrote a line.** Row 8 in particular moves
as soon as the round writes its own documents — by the end of phase 0 the cascade puts `docs_count` at
**996** — and the number here stays at **993** because it is what the round opened with, not what it
has since become. The current value is always `examples/metrics.json`; this table is a dated reading.

```text
$ .venv/Scripts/python.exe -c "import json;print(json.dumps(json.load(open('examples/metrics.json')),indent=1))"
{
 "_generated_by": "scripts/count-tests.sh",
 "version": "4.3.16",
 "next_version": "4.4.0",
 "rust_tests": 1420,
 "rust_tests_run_default": 1414,
 "rust_tests_ignored": 6,
 "python_tests": 967,
 "verify_steps": 157,
 "verify_steps_without_rust": 152,
 "docs_count": 993,
 "adr_count": 232,
 "control_plane_crates": 10,
 "quality_bench_tasks": 140
}
```

```text
$ .venv/Scripts/python.exe scripts/check-capacity-delta.py --json
{"capacidad_vigente": 69.27, "capacidad_con_umbrales_base": 62.36, "linea_base": 64.74,
 "linea_base_de": "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)",
 "delta_sistema": -2.38, "delta_definicion": 6.91, "minimo": 2.0, "cumple": false}
```

**`delta_sistema` is −2,38 and it is the delta that counts** (R103). The 6,91 of `delta_definicion` is
not a gain: it is what happens when the same figures are measured with the `v4.1.0` thresholds.
**Capacity is 69,27 and R38 asks for 70,92: the round opens 1,65 points short**, and it is the only
number that says whether the round is worth anything.

**The fourth number of row 7 is derived and written by hand nowhere the gate reads**
(`157 − 5 − 7 = 145`), which is the property round 88 established and round 98 kept.

### 1.1 · The two header counts, checked

The prompt declares **88 tickets in 11 phases** and **56,0 h**. Both reproduce from the phase headers:

```text
tickets  8 + 12 + 8 + 10 + 10 + 8 + 8 + 6 + 5 + 6 + 7 = 88      (ceiling 90, R25)
hours    4,0 + 8,0 + 5,0 + 6,5 + 6,5 + 5,0 + 5,0 + 3,5 + 3,0 + 4,5 + 5,0 = 56,0
```

The gate the round opens is **157 / 152 / 150 / 145**. R180–R184 take it to **162 / 157 / 155 / 150**
in the same commit that adds the five steps and the five rows of `docs/verify.md`.

## 2 · H1 — the GPU exists and the engine does not see it

```text
$ nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
name, memory.total [MiB], driver_version
NVIDIA RTX PRO 500 Blackwell Generation Laptop GPU, 6113 MiB, 621.14

$ C:/hecate-engines/llama.cpp/build/bin/llama-server.exe --list-devices
Available devices:
  (none)

$ C:/hecate-engines/llama.cpp/build/bin/llama-server.exe --version
version: 0.7.0-dev (build 1, commit 19cce69)
built with GNU 16.2.0 for Windows AMD64
```

The hardware is present and **6 113 MiB** is the figure T10 must publish. The engine does not see it:
zero `.dll` beside the binary, no `nvcc` on `PATH`, and no
`C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA`.

**The mechanism is one sentence**: the engine is not broken, it is **compiled without CUDA**, and the
missing piece is a **toolkit install plus a rebuild** — not a machine without a GPU. This is what
[D99-1](desacuerdo-p99.md) records, and it is why the round does not classify the lever
`bloqueado por hardware` (R10).

**The only item the GPU can pay without touching a token is `throughput`**, and it is not the whole
margin: the item is saturated at 0,4136 of a meta of **40,0 tokens/s**, so saturating it is **×2,4176**
of decoding, and `latencia_p50` **does not move** — it is already at 1,0000 with 1 298,1 ms against a
1 430,0 ms target.

## 3 · H2 — the composition destroys nothing, and the contract does not carry the base

Not re-measured (R14). The five round-98 artifacts this round does not touch again:

| what | figure | artifact |
| --- | ---: | --- |
| scope of the composition cost | **22 of 140 = 0,1571** | `examples/coste-con-alcance-v98.json` |
| destroyed hits | **3 → 0** | `examples/preservacion-v98.json` |
| the base the binary cannot choose | **15 of 22**, threshold **19** | `examples/base-que-el-binario-puede-elegir-v98.json` |
| retiring a category does not raise coverage | **0,8571 unchanged** | `examples/cobertura-denominador-v98.json` |
| the four axes and their resolution | **Σ = 1,2727 < 2,00** | `examples/resolucion-ejes-v98.json` |

The round's question here is the one round 98 left open: the good base is
**`corroborada` + mark at 15 of 22 → neto +0,7792 → capacity 70,0492**, and it cannot be wired because
**neither `CompletionResponse` nor `PromptResponse` carries a per-response confidence**. T51 is the
ticket that adds the field or proves it cannot be added.

## 4 · H3 — the payload is `float32` and the codec that would compress it is written

Both pieces reproduce exactly, and are quoted rather than re-measured:

```text
$ grep -n 'float32' proto/hecate.proto
114: // Activaciones `float32` little-endian en orden de filas: token_count * d_model
```

```text
$ grep -n 'DEFAULT_BLOCK\|pub fn quantize\|pub fn dequantize' crates/core/mesh-worker-net/src/kv_cache.rs
 30: pub const DEFAULT_BLOCK: usize = 32;
 83: pub fn quantize(values: &[f32], block: usize) -> QuantizedKv {
116: pub fn dequantize(quantized: &QuantizedKv) -> Vec<f32> {
197/207/220/230/244: quantize(&values, DEFAULT_BLOCK)     <- the module's own tests
```

A block of 32 values costs **32 + 4 = 36 bytes** against the **128** of `f32`: **3,5556×**, already
implemented, already tested, **not on the wire**. Every call site of `quantize` outside its definition
is inside the module's tests, so T58's `grep` publishes **zero calls from the request path**.

**The mechanism is one sentence**: the header saving was never the problem — 123 B against a real
activation payload is under 1 % of the frame — so compressing the header 56 % compresses the frame
**0,1 %**. Round 92's pattern again: *the module exists, the line in the request path does not.*

## 5 · The one figure the round must settle before it can affirm anything

`throughput` is published twice, and the round does not affirm either until T3 publishes which governs:

| where | state | margin in points | from when |
| --- | ---: | ---: | --- |
| `docs/operations/real-progress.md:170` | **0,4136** | 1,1728 | round 94, rewired to the contract |
| `docs/operations/real-progress.md:363` | **0,235** | 1,53 | the `v4.3.1` era table |

**T3 resolves it with the formula, not with the prose**: `compute-capacity.py` charges **0,414**, and
`examples/throughput-estado-v99.json` publishes the chain. [D99-3](desacuerdo-p99.md) and
[D99-5](desacuerdo-p99.md) record that the 0,235 is stale and that the surviving figure's five runs
belong to round 94.

**Why this matters more than it looks**: the round's arithmetic is
`69,27 + 1,1728 + 0,7792 = 71,2220`, which crosses 70,92 **by 0,3020**. If the margin were the stale
1,53 the same sum would give 71,5792 and would look safer — and the round would be publishing the
convenient number. **The tight one is the honest one, and it is the one that travels.**

## 6 · What the round inherits and does not re-derive

- **The budget debt**: 520 generations declared and not executed across rounds 97 and 98 (see
  [D99-7 and D99-8](desacuerdo-p99.md) for the three readings with their denominators).
- **The rule that does not read it**: R124 resolves to `presupuesto-generacion-v88.md` today
  (`--solo-presupuesto-generacion` prints *360 generaciones declaradas (limite 500)*, green). T7 writes
  this round's budget, and from that commit on R124 governs round 99 or the gate is red.
- **The stale constant**: `compute-capacity.py:302` still says `RONDA_ACTUAL = 94`. T3 publishes it
  beside the state; moving it without a v99 bank analysis would drop `throughput` to `fuente_ausente`,
  which is a published drop (R11) and not a number to hide.
