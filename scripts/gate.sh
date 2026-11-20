#!/usr/bin/env bash
#
# HECATE · the product gate: what a push has to pass.
#
# It answers one question: **does the product still work?** Formatting, lints and every test of
# the two planes, and nothing else. It is what the pre-push hook runs.
#
# Why it is separate from `scripts/verify.sh`
# -------------------------------------------
# `verify.sh` grew to 197 steps, of which about a dozen check the product and the rest check
# that documents, counts and rules agree with each other. Run on every push it took about 65
# minutes, and a change to the product could be held back by a number in a table. Between
# `v4.3.3` and `v4.3.21`, under that gate, 2 % of the lines added went to the product.
#
# The two questions are now asked separately:
#
#   scripts/gate.sh     does the product work?           every push
#   scripts/verify.sh   do the documents tell the truth?  before a release tag
#
# Usage
# -----
#   scripts/gate.sh                  # both planes
#   SKIP_RUST=1 scripts/gate.sh      # data plane only
#   SKIP_PYTHON=1 scripts/gate.sh    # control plane only
#   HECATE_FAST=1 scripts/gate.sh    # skip the Python tests marked slow (local use)
#
# Exit code: 0 if everything passes, 1 otherwise.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

SKIP_RUST="${SKIP_RUST:-0}"
SKIP_PYTHON="${SKIP_PYTHON:-0}"
COVERAGE_MIN="${COVERAGE_MIN:-70}"

if [[ -t 1 ]]; then
  BOLD=$'\033[1m'; RED=$'\033[31m'; GREEN=$'\033[32m'; BLUE=$'\033[34m'; RESET=$'\033[0m'
else
  BOLD=""; RED=""; GREEN=""; BLUE=""; RESET=""
fi

STARTED=$(date +%s)
STEP_STARTED=$STARTED
STEP_NAME=""

step() {
  STEP_NAME="$1"
  STEP_STARTED=$(date +%s)
  printf '\n%s%s▶ %s%s\n' "$BOLD" "$BLUE" "$1" "$RESET"
}

ok() {
  printf '%s  ✔ %s (%d s)%s\n' "$GREEN" "$STEP_NAME" "$(( $(date +%s) - STEP_STARTED ))" "$RESET"
}

on_error() {
  local code=$?
  printf '\n%s%sGATE FAILED%s at: %s (exit %d)\n' "$BOLD" "$RED" "$RESET" "$STEP_NAME" "$code" >&2
  exit "$code"
}
trap on_error ERR

resolve_python() {
  if [[ -n "${PYTHON:-}" ]]; then
    printf '%s' "$PYTHON"
  elif [[ -x ".venv/bin/python" ]]; then
    printf '%s' ".venv/bin/python"
  elif [[ -x ".venv/Scripts/python.exe" ]]; then
    printf '%s' ".venv/Scripts/python.exe"
  else
    command -v python3 || command -v python
  fi
}

resolve_cargo() {
  if [[ -n "${CARGO:-}" ]]; then
    printf '%s' "$CARGO"
  elif command -v cargo >/dev/null 2>&1; then
    command -v cargo
  elif [[ -x "$HOME/.cargo/bin/cargo" ]]; then
    printf '%s' "$HOME/.cargo/bin/cargo"
  elif [[ -x "$HOME/.cargo/bin/cargo.exe" ]]; then
    printf '%s' "$HOME/.cargo/bin/cargo.exe"
  fi
}

# ---------------------------------------------------------------- control plane · Rust
if [[ "$SKIP_RUST" != "1" ]]; then
  CARGO_BIN="$(resolve_cargo)"
  [[ -n "$CARGO_BIN" ]] || { STEP_NAME="find cargo"; false; }

  step "cargo fmt --check"
  "$CARGO_BIN" fmt --all -- --check
  ok

  # The same lint set as `verify.sh`: pedantic on, with the list of exceptions the workspace
  # justifies one by one in `Cargo.toml`.
  step "cargo clippy (pedantic)"
  "$CARGO_BIN" clippy --workspace --all-targets --locked -- \
    -D warnings -W clippy::pedantic \
    -A clippy::module_name_repetitions -A clippy::missing_errors_doc \
    -A clippy::missing_panics_doc -A clippy::must_use_candidate \
    -A clippy::cast_precision_loss -A clippy::cast_possible_truncation \
    -A clippy::cast_sign_loss -A clippy::doc_markdown \
    -A clippy::too_many_lines -A clippy::items_after_statements
  ok

  step "cargo test --workspace"
  "$CARGO_BIN" test --workspace --locked
  ok
else
  printf '▷ control plane skipped (SKIP_RUST=1)\n'
fi

# ------------------------------------------------------------------- data plane · Python
if [[ "$SKIP_PYTHON" != "1" ]]; then
  PY="$(resolve_python)"
  [[ -n "$PY" ]] || { STEP_NAME="find python"; false; }

  step "ruff check"
  "$PY" -m ruff check --no-fix .
  ok

  step "ruff format --check"
  "$PY" -m ruff format --check .
  ok

  step "mypy"
  "$PY" -m mypy
  ok

  # The scripts that measure the tissue carry their own check: the banks come out the same from
  # the same seed and the judges read an answer as they should. A measurement made with a broken
  # judge is worse than none.
  step "the measuring scripts check themselves"
  "$PY" scripts/build-verifiable-bank.py --self-test
  "$PY" scripts/measure-cells.py vision --self-test
  "$PY" scripts/measure-tissue.py --self-test
  "$PY" scripts/measure-doubt.py --self-test
  ok

  step "pytest"
  JOBS=()
  if [[ -n "${HECATE_JOBS:-}" ]]; then
    JOBS=(-n "$HECATE_JOBS" --dist loadfile)
  fi
  if [[ "${HECATE_FAST:-0}" == "1" ]]; then
    # Local use: the tests marked `slow` train a tokenizer and take minutes. Without them the
    # coverage figure means something else, so it is not compared with the threshold.
    "$PY" -m pytest "${JOBS[@]}" -m "not slow" -q
  else
    "$PY" -m pytest "${JOBS[@]}" --cov=hecate --cov-fail-under="$COVERAGE_MIN" -q
  fi
  ok
else
  printf '▷ data plane skipped (SKIP_PYTHON=1)\n'
fi

printf '\n%s%sGATE PASSED%s in %d s\n' "$BOLD" "$GREEN" "$RESET" "$(( $(date +%s) - STARTED ))"
