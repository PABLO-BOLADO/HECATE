# Programs written in Goose

Programs of the project that stand alone, written in Goose — a systems
language whose compiler writes C. The source is the `.goose` file; the `.c` beside it is
written from it by the Goose compiler (v2026.4) and kept in the tree, so that using a program
needs a C compiler and not Goose. Do not edit the C: change the source and run
`GOOSE=/path/to/goose bash scripts/build-goose-kernel.sh`. The generated C holds the Goose
runtime, distributed under the Apache License 2.0 by its authors.

| program | what it does |
| --- | --- |
| `read_run.goose` | Reads a run of the test of coverage (the file `scripts/measure-coverage.py` writes) and counts it again by itself: what every arm got right in each kind of work, the best cell, the tissue against it task by task with the exact sign test, what some cell had, what the tissue got right that no cell did, and how the tissue arrived. With `--against`, the tissue of one run against the tissue of another, task by task. |
| `merge_adapters.goose` | Merges what the cells of a tissue learnt: the adapters of several cells (`safetensors`, 32-bit floats), averaged tensor by tensor into one. It writes the values `scripts/federated-adapters.py` computes with torch, bit for bit, and needs neither torch nor its import; that script uses it where torch is not loaded in the process (21 ms against the 1 652 ms of loading torch for it) and uses torch where it is (12 ms), or when the program declines the adapters (`HECATE_GOOSE=off` never tries it). |

```sh
bash scripts/read-run.sh examples/tissue-runs/coverage-9-local-cells-bank-11.json
bash scripts/read-run.sh <run.json> --check               # against the summary the file carries
bash scripts/read-run.sh <run.json> --against <other.json>
bash scripts/read-run.sh --self-check                     # every stored run
```

The part of the node written in Goose — the rules a tissue applies to the answers of a round —
is in `crates/core/hecate-goose/goose/`.
