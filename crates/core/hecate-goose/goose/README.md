# The Goose kernel

`tissue_kernel.goose` is the source. `tissue_kernel.c` and `tissue_kernel.h` are written from it
by the Goose compiler (v2026.4) and kept here, so that building the node needs a C compiler and
not Goose:

```sh
GOOSE=/path/to/goose bash scripts/build-goose-kernel.sh
```

The generated C holds the Goose runtime, which is distributed under the Apache License 2.0 by
its authors; the kernel itself is part of this project and under its licence.

Do not edit the C: change the Goose source and run the script. The test
`the_goose_kernel_groups_answers_as_the_rule_in_rust_does` in `mesh_router` compares the kernel
with the rule written in Rust on generated answers.
