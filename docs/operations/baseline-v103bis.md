# Prompt 103-bis · the baseline of the round, each figure with its source (T10)

**Date:** 2026-11-18 · **branch:** `codebis-103` · **base:** `main` at `67f3f73` (`v4.3.19`) ·
**0 generations**.

Nothing here is inherited from the brief. Every row is a command and its output or a file and its
field, read on the base commit.

## The figures

| figure | value | source |
| --- | ---: | --- |
| version | 4.3.19 | `Cargo.toml`, `[workspace.package] version` |
| capacity | **70,44** | `python scripts/compute-capacity.py` → `CAPACIDAD: 70.44` |
| R38 base | 68,92 | the brief; the threshold is not moved |
| R38 objective | 70,92 | 68,92 + 2,00 |
| missing | 0,48 | 70,92 − 70,44 |
| collectable ceiling | 20,56 | `examples/techos-v102.json`, `techo_cobrable` (`29.56 - 9.0`) |
| software ceiling | 89,6674 | `examples/techos-v102.json`, `de_software` |
| hardware ceiling | 73,7733 | `examples/techos-v102.json`, `de_hardware` |
| gate steps | 181 | `examples/metrics.json`, `verify_steps` |
| gate steps without Rust | 176 | `examples/metrics.json`, `verify_steps_without_rust` |
| Rust tests | 1476 | `examples/metrics.json`, `rust_tests` (1470 run, 6 ignored) |
| Python tests | 967 | `examples/metrics.json`, `python_tests` |
| documents under `docs/` | 1068 | `examples/metrics.json`, `docs_count` |
| ADRs | 253 files, last `0262` | `examples/metrics.json`, `adr_count`; `ls docs/adr` |
| rules | up to R203 | `scripts/check-rules.py`, `COMPROBACIONES_EJE_RETIRADO_R203` |
| pending generations | 0 | `docs/operations/fase-0-closures-v102.md`, "the count now closes at 0" |

The ceiling is read from `techos-v102.json` and not from `techos-v101.json`, which the brief names:
round 102 republished it and the newer file governs. The value is the same, 20,56.

## The 25 items, with their margin

`margin` is what the item could still add: `weight × (1 − state) × 100`, in points of capacity.
Source: the table `python scripts/compute-capacity.py` prints.

| dimension | item | weight | state | adds | margin |
| --- | --- | ---: | ---: | ---: | ---: |
| Cobertura | `calidad_del_banco` | 0,04 | 0,508 | 2,03 | 1,97 |
| Cobertura | `tareas_compuestas_resueltas` | 0,04 | 0,004 | 0,02 | 3,98 |
| Robustez | `tests_en_verde` | 0,05 | 1,000 | 5,00 | 0,00 |
| Robustez | `supervivencia_al_fallo` | 0,05 | 0,833 | 4,17 | 0,83 |
| Robustez | `estabilidad_de_la_politica` | 0,02 | 0,904 | 1,81 | 0,19 |
| Disponibilidad | `interfaces_de_primera` | 0,07 | 1,000 | 7,00 | 0,00 |
| Disponibilidad | `nodos_fisicos` | 0,05 | 0,333 | 1,67 | 3,33 |
| Eficiencia | `tokens_por_tarea` | 0,03 | 0,380 | 1,14 | 1,86 |
| Eficiencia | `latencia_p50` | 0,06 | 1,000 | 6,00 | 0,00 |
| Velocidad | `ttft_p50` | 0,05 | 0,929 | 4,64 | 0,36 |
| Velocidad | `e2e_100` | 0,04 | 1,000 | 4,00 | 0,00 |
| Velocidad | `e2e_500` | 0,02 | 1,000 | 2,00 | 0,00 |
| Velocidad | `overhead_hecate` | 0,05 | 1,000 | 5,00 | 0,00 |
| Velocidad | `streaming_first` | 0,02 | 0,884 | 1,77 | 0,23 |
| Velocidad | `throughput` | 0,02 | 1,000 | 2,00 | 0,00 |
| Fiabilidad escalable | `acierto_del_banco` | 0,02 | 0,350 | 0,70 | 1,30 |
| Fiabilidad escalable | `calibracion` | 0,04 | 0,670 | 2,68 | 1,32 |
| Fiabilidad escalable | `cobertura_de_categorias` | 0,02 | 0,857 | 1,71 | 0,29 |
| Fiabilidad escalable | `robustez_en_dificil` | 0,04 | 0,525 | 2,10 | 1,90 |
| Manifestacion | `capacidad_solo_tejido` | 0,06 | 0,500 | 3,00 | 3,00 |
| Manifestacion | `cobertura_coste` | 0,04 | 0,000 | 0,00 | 4,00 |
| Manifestacion | `coherencia` | 0,03 | 0,000 | 0,00 | 3,00 |
| Manifestacion | `versatilidad` | 0,02 | 0,000 | 0,00 | 2,00 |
| Diagnostico | `falsaciones_con_artefacto` | 0,06 | 1,000 | 6,00 | 0,00 |
| Diagnostico | `cero_huerfanos` | 0,06 | 1,000 | 6,00 | 0,00 |
| | **total** | 1,00 | | **70,44** | **29,56** |

The margins add up to 29,56, which is the total ceiling `techos-v102.json` publishes.

## What this machine has, which decides what the round can measure

| resource | value | source |
| --- | --- | --- |
| GPU | NVIDIA RTX PRO 500 Blackwell, 6113 MiB | `nvidia-smi --query-gpu=name,memory.total --format=csv` |
| free disk | 222 G of 952 G | `df -h /c` |
| engine | `llama.cpp` built from source, with a GPU build | `ls C:/hecate-engines/llama.cpp` (`build`, `build-gpu`) |
| models on disk | 7 GGUF, all dense, all Q4_K_M | `ls C:/hecate-engines/models` |
| MoE models on disk | **0** | the same listing |
| `torch` | 2.15.0+cpu — **no CUDA build** | `python -c "import torch; print(torch.__version__)"` |
| `sentence_transformers` | 6.2.0 | the same |
| `sam2` | absent | the same |
| `HECATE_MINIMAX_API_KEY` | not set | `env` |

Three of these already constrain the round before it starts: the three MoE of the pool have to be
downloaded before any of them can be measured, PyTorch runs on the processor only, and the remote
cell has no credential on this machine.
