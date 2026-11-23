#!/usr/bin/env bash
# Reads a run of the test of coverage with the reader written in Goose (goose/read_run.goose).
#
#   bash scripts/read-run.sh <run.json> [--check] [--against <other run.json>]
#   bash scripts/read-run.sh --self-check     # the stored runs, against the summary each carries
#
# The reader is built the first time from the C the Goose compiler wrote (goose/read_run.c,
# kept in the tree), so it needs a C compiler and not Goose. To write that C again after
# changing the source: bash scripts/build-goose-kernel.sh.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${CARGO_TARGET_DIR:-$ROOT/target}/goose"
BIN="$OUT/read_run"
case "$(uname -s)" in MINGW* | MSYS* | CYGWIN*) BIN="$BIN.exe" ;; esac
if [[ ! -x "$BIN" || "$ROOT/goose/read_run.c" -nt "$BIN" ]]; then
    CC="${CC:-}"
    if [[ -z "$CC" ]]; then
        for candidate in cc gcc clang; do
            if command -v "$candidate" > /dev/null 2>&1; then CC="$candidate"; break; fi
        done
    fi
    if [[ -z "$CC" ]]; then
        echo "no C compiler found (cc, gcc, clang): set CC" >&2
        exit 2
    fi
    mkdir -p "$OUT"
    "$CC" -O2 -w -o "$BIN" "$ROOT/goose/read_run.c" -lm
fi
if [[ "${1:-}" == "--self-check" ]]; then
    for run in "$ROOT"/examples/tissue-runs/coverage-*.json; do
        "$BIN" "$run" --check > /dev/null || { echo "the reader and the summary differ in $run" >&2; exit 1; }
        echo "agrees: $(basename "$run")"
    done
    exit 0
fi
exec "$BIN" "$@"
