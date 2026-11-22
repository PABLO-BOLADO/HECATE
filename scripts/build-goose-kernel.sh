#!/usr/bin/env bash
# Writes the C of the Goose kernel from its source.
#
# Needs the Goose compiler: `goose` on the PATH, or its path in GOOSE. The compiler is run from
# the directory of the source and given a relative name, because it writes the name it was given
# into the C, and a path of the machine it ran on does not belong in the tree.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GOOSE="${GOOSE:-goose}"
cd "$ROOT/crates/core/hecate-goose/goose"
"$GOOSE" --standalone --header tissue_kernel.h -o tissue_kernel.c tissue_kernel.goose
if grep -q -E '[A-Za-z]:[/\\]|/home/|/Users/' tissue_kernel.c tissue_kernel.h; then
    echo "the generated C names a path of this machine: not kept" >&2
    exit 1
fi
echo "written: crates/core/hecate-goose/goose/tissue_kernel.c and tissue_kernel.h"
