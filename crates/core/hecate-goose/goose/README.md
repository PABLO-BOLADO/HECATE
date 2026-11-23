# The Goose kernel

`tissue_kernel.goose` is the source. `tissue_kernel.c` and `tissue_kernel.h` are written from it
by the Goose compiler (v2026.4) and kept here, so that building the node needs a C compiler and
not Goose:

```sh
GOOSE=/path/to/goose bash scripts/build-goose-kernel.sh
```

What it holds, each for the text it reads (ASCII, the accented Latin letters the rules fold
and the punctuation of typography; anything else it declines and the rule in Rust decides):

| export | the rule of `mesh_router::tissue` it is |
| --- | --- |
| `hecate_same_answer` | `same_answer` |
| `hecate_agreement` | `agreement`: the answers of a question, grouped |
| `hecate_judge` | a whole round in one call: the grouping, the independent voices behind each group, `settled` and `decided_without` |
| `hecate_shrugs` | `says_it_does_not_know`, for every answer of a round |
| `hecate_conclusions` | `split_conclusion`, for every reply of a round |

The generated C holds the Goose runtime, which is distributed under the Apache License 2.0 by
its authors; the kernel itself is part of this project and under its licence.

Do not edit the C: change the Goose source and run the script. The kernel is compared with the
rules written in Rust on generated rounds by `mesh_router::goose_conformance`, which the tests
run and which `hecate-node goose` runs on whatever machine the binary is on.
