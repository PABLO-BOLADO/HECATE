#!/usr/bin/env bash
#
# HECATE · verificación local (sustituto íntegro de cualquier CI en la nube).
#
# Ejecuta, en este orden y abortando al primer fallo:
#   1. ruff check          (lint)
#   2. ruff format --check (formato)
#   3. mypy                (tipado estático sobre src/hecate)
#   4. pytest + cobertura  (tests/ con umbral mínimo)
#   5. documentación       (README.md y docs/*.md existen y no están vacíos)
#
# Uso:
#   ./scripts/verify.sh              # verificación completa
#   COVERAGE_MIN=80 ./scripts/verify.sh
#   PYTHON=/ruta/a/python ./scripts/verify.sh
#
# Código de salida: 0 si todo pasa, 1 si algo falla.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

COVERAGE_MIN="${COVERAGE_MIN:-70}"
MIN_DOC_BYTES="${MIN_DOC_BYTES:-200}"
REQUIRED_DOCS=(
  "README.md"
  "docs/architecture.md"
  "docs/ncm.md"
  "docs/redundancy.md"
  "docs/routing.md"
  "docs/verify.md"
  "docs/benchmarks/methodology.md"
)

if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_RED=$'\033[31m'
  C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'; C_BLUE=$'\033[34m'
else
  C_RESET=""; C_BOLD=""; C_RED=""; C_GREEN=""; C_YELLOW=""; C_BLUE=""
fi

STEP_TOTAL=5
STEP=0

section() {
  STEP=$((STEP + 1))
  printf '\n%s%s[%d/%d] %s%s\n' "$C_BOLD" "$C_BLUE" "$STEP" "$STEP_TOTAL" "$1" "$C_RESET"
}

pass() { printf '%s  ✔ %s%s\n' "$C_GREEN" "$1" "$C_RESET"; }
warn() { printf '%s  ! %s%s\n' "$C_YELLOW" "$1" "$C_RESET"; }
die()  { printf '%s  ✘ %s%s\n' "$C_RED" "$1" "$C_RESET" >&2; exit 1; }

on_error() {
  local exit_code=$?
  printf '\n%s%sVERIFICACIÓN FALLIDA%s (código %d, paso %d/%d)\n' \
    "$C_BOLD" "$C_RED" "$C_RESET" "$exit_code" "$STEP" "$STEP_TOTAL" >&2
  exit "$exit_code"
}
trap on_error ERR

# --------------------------------------------------------------------- intérprete
resolve_python() {
  if [[ -n "${PYTHON:-}" ]]; then
    printf '%s' "$PYTHON"
  elif [[ -x ".venv/bin/python" ]]; then
    printf '%s' ".venv/bin/python"
  elif [[ -x ".venv/Scripts/python.exe" ]]; then
    printf '%s' ".venv/Scripts/python.exe"
  elif command -v python3 >/dev/null 2>&1; then
    printf '%s' "python3"
  elif command -v python >/dev/null 2>&1; then
    printf '%s' "python"
  else
    printf ''
  fi
}

printf '%s%sHECATE · verificación local%s\n' "$C_BOLD" "$C_BLUE" "$C_RESET"
printf '  raíz:   %s\n' "$ROOT_DIR"
printf '  rama:   %s\n' "$(git rev-parse --abbrev-ref HEAD 2>/dev/null || printf 'sin-git')"
printf '  commit: %s\n' "$(git rev-parse --short HEAD 2>/dev/null || printf 'sin-git')"

PY="$(resolve_python)"
[[ -n "$PY" ]] || die "no se encontró un intérprete de Python (crea .venv o exporta PYTHON=...)"
[[ -x "$PY" || -n "$(command -v "$PY" 2>/dev/null)" ]] || die "PYTHON=$PY no es ejecutable"
printf '  python: %s (%s)\n' "$PY" "$("$PY" --version 2>&1)"

# --------------------------------------------------------------- 1. lint (ruff)
section "ruff check · lint"
"$PY" -m ruff check --no-fix .
pass "sin avisos de lint"

# ----------------------------------------------------------- 2. formato (ruff)
section "ruff format --check · formato"
"$PY" -m ruff format --check .
pass "formato consistente"

# --------------------------------------------------------- 3. tipos (mypy)
section "mypy · tipado estático de src/hecate"
"$PY" -m mypy
pass "tipado correcto (modo estricto)"

# ------------------------------------------------------- 4. tests + cobertura
section "pytest · suite con cobertura (mínimo ${COVERAGE_MIN} %)"
"$PY" -m pytest --cov=hecate --cov-report=term-missing --cov-report=xml --cov-fail-under="$COVERAGE_MIN"
pass "tests en verde y cobertura suficiente"

# ---------------------------------------------------------- 5. documentación
section "documentación · README y docs"
missing=0
for doc in "${REQUIRED_DOCS[@]}"; do
  if [[ ! -f "$doc" ]]; then
    warn "falta $doc"
    missing=1
    continue
  fi
  size=$(wc -c <"$doc" | tr -d '[:space:]')
  if [[ "$size" -lt "$MIN_DOC_BYTES" ]]; then
    warn "$doc tiene $size bytes (< $MIN_DOC_BYTES): parece un esqueleto vacío"
    missing=1
    continue
  fi
  printf '  · %-38s %6s bytes\n' "$doc" "$size"
done
if [[ ! -d "docs/benchmarks" ]]; then
  warn "falta el directorio docs/benchmarks/"
  missing=1
fi
[[ "$missing" -eq 0 ]] || die "documentación incompleta"
pass "documentación completa"

printf '\n%s%sTODO EN VERDE%s — la rama puede publicarse (hook pre-push satisfecho)\n\n' \
  "$C_BOLD" "$C_GREEN" "$C_RESET"
