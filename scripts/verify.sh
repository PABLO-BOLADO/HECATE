#!/usr/bin/env bash
#
# HECATE · verificación local (sustituto íntegro de cualquier CI en la nube).
#
# Cubre los DOS planos de la arquitectura híbrida:
#
#   Plano de datos — Python + PyTorch (`src/hecate`, `tests/`)
#     1. ruff check              (lint)
#     2. ruff format --check     (formato)
#     3. mypy                    (tipado estático estricto)
#     4. pytest + cobertura      (suite del plano de datos)
#     5. contrato Protobuf       (los stubs de Python no derivan del `.proto`)
#
#   Contrato y plano de control — Rust + Tokio (`crates/`)
#     6. cargo fmt --check       (formato de Rust)
#     7. cargo clippy -D warnings(análisis estático con los lints del workspace)
#     8. cargo test --workspace  (tests de unidad + integración de Rust)
#     9. cargo build --release   (el binario `hecate-node` compila y enlaza)
#
#   Documentación y sitio web
#    10. README.md, docs/*.md y site/* existen y no están vacíos; ninguna URL de
#        relleno vuelve a colarse en la documentación ni en la landing.
#
# Uso:
#   ./scripts/verify.sh                 # verificación completa (ambos planos)
#   COVERAGE_MIN=80 ./scripts/verify.sh # umbral de cobertura del plano de datos
#   PYTHON=/ruta/a/python ./scripts/verify.sh
#   SKIP_RUST=1 ./scripts/verify.sh     # solo plano de datos (sin toolchain Rust)
#   CARGO=/ruta/a/cargo ./scripts/verify.sh
#
# Código de salida: 0 si todo pasa, 1 si algo falla.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

COVERAGE_MIN="${COVERAGE_MIN:-70}"
MIN_DOC_BYTES="${MIN_DOC_BYTES:-200}"
SKIP_RUST="${SKIP_RUST:-0}"
REQUIRED_DOCS=(
  "README.md"
  "docs/architecture.md"
  "docs/growth-protocol.md"
  "docs/swarm-routing.md"
  "docs/telomerase.md"
  "docs/ncm.md"
  "docs/redundancy.md"
  "docs/routing.md"
  "docs/verify.md"
  "docs/benchmarks/methodology.md"
  "docs/benchmarks/methodology-v4.md"
  "docs/deep-research/latency.md"
  "docs/deep-research/decomposition.md"
  "docs/deep-research/growth.md"
  "docs/deep-research/jev.md"
)
# El sitio se publica tal cual (sin build): si falta un archivo, la landing se rompe.
REQUIRED_SITE=(
  "site/index.html"
  "site/styles.css"
  "site/404.html"
  "site/_headers"
  "site/_redirects"
)

if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_RED=$'\033[31m'
  C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'; C_BLUE=$'\033[34m'
else
  C_RESET=""; C_BOLD=""; C_RED=""; C_GREEN=""; C_YELLOW=""; C_BLUE=""
fi

STEP_TOTAL=10
[[ "$SKIP_RUST" == "1" ]] && STEP_TOTAL=6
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

# ------------------------------------------------------------------ toolchain Rust
# rustup instala los binarios en ~/.cargo/bin, que puede no estar en el PATH de un
# shell no interactivo (hooks de git, tareas programadas). En Windows hay que exponer
# además el linker de GNU (WinLibs) que usa el target *-pc-windows-gnu.
prepare_rust_path() {
  if ! command -v cargo >/dev/null 2>&1 && [[ -d "${HOME}/.cargo/bin" ]]; then
    PATH="${HOME}/.cargo/bin:${PATH}"
  fi
  if [[ -n "${MSYSTEM:-}" || "$(uname -s 2>/dev/null || printf '')" == MINGW* ]]; then
    if ! command -v x86_64-w64-mingw32-gcc >/dev/null 2>&1; then
      local winlibs
      winlibs="$(find "${LOCALAPPDATA:-$HOME/AppData/Local}/Microsoft/WinGet/Packages" \
        -maxdepth 3 -type d -name bin -path '*mingw64*' 2>/dev/null | head -n 1 || true)"
      [[ -n "$winlibs" ]] && PATH="${winlibs}:${PATH}"
    fi
  fi
  export PATH
}

resolve_cargo() {
  if [[ -n "${CARGO:-}" ]]; then
    printf '%s' "$CARGO"
  else
    printf 'cargo'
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

if [[ "$SKIP_RUST" == "1" ]]; then
  warn "SKIP_RUST=1: se omite el plano de control (Rust + Tokio)"
else
  prepare_rust_path
  CARGO_BIN="$(resolve_cargo)"
  if ! command -v "$CARGO_BIN" >/dev/null 2>&1; then
    printf '\n%s  ✘ no se encontró cargo%s\n' "$C_RED" "$C_RESET" >&2
    printf '    instala el toolchain con:\n' >&2
    printf '      winget install Rustlang.Rustup\n' >&2
    printf '      rustup default stable-x86_64-pc-windows-gnu\n' >&2
    printf '      winget install BrechtSanders.WinLibs.POSIX.MSVCRT   (linker de GNU)\n' >&2
    printf '    o verifica solo el plano de datos con SKIP_RUST=1.\n' >&2
    exit 1
  fi
  printf '  cargo:  %s (%s)\n' "$CARGO_BIN" "$("$CARGO_BIN" --version 2>&1)"
fi

# --------------------------------------------------------------- 1. lint (ruff)
section "ruff check · lint del plano de datos"
"$PY" -m ruff check --no-fix .
pass "sin avisos de lint"

# ----------------------------------------------------------- 2. formato (ruff)
section "ruff format --check · formato de Python"
"$PY" -m ruff format --check .
pass "formato consistente"

# --------------------------------------------------------- 3. tipos (mypy)
section "mypy · tipado estático de src/hecate"
"$PY" -m mypy
pass "tipado correcto (modo estricto)"

# ------------------------------------------------------- 4. tests + cobertura
section "pytest · suite del plano de datos (mínimo ${COVERAGE_MIN} %)"
"$PY" -m pytest --cov=hecate --cov-report=term-missing --cov-report=xml --cov-fail-under="$COVERAGE_MIN"
pass "tests en verde y cobertura suficiente"

# ------------------------------------------------------ 5. contrato Protobuf
section "contrato Protobuf · stubs de Python alineados con proto/"
[[ -f "scripts/gen-proto.sh" ]] || die "falta scripts/gen-proto.sh: no se puede verificar la deriva del contrato"
bash scripts/gen-proto.sh --check
pass "los stubs generados coinciden con proto/hecate/mesh/v1/dataplane.proto"

# ------------------------------------------------------------- 6. cargo fmt
if [[ "$SKIP_RUST" != "1" ]]; then
  section "cargo fmt --check · formato de Rust"
  "$CARGO_BIN" fmt --all -- --check
  pass "formato consistente"
fi

# ------------------------------------------------------------ 7. cargo clippy
if [[ "$SKIP_RUST" != "1" ]]; then
  section "cargo clippy · lints del workspace (warnings = error)"
  "$CARGO_BIN" clippy --workspace --all-targets --locked -- -D warnings
  pass "clippy limpio"
fi

# -------------------------------------------------------------- 8. cargo test
if [[ "$SKIP_RUST" != "1" ]]; then
  section "cargo test · suite del plano de control (Rust + Tokio)"
  "$CARGO_BIN" test --workspace --locked
  pass "tests de Rust en verde"
fi

# --------------------------------------------------------- 9. build de release
if [[ "$SKIP_RUST" != "1" ]]; then
  section "cargo build --release · binario hecate-node"
  "$CARGO_BIN" build --release --locked -p hecate_node
  pass "binario de release compilado y enlazado"
fi

# --------------------------------------------- 10. documentación y sitio web
section "documentación y sitio · README, docs y site/"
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
for web in "${REQUIRED_SITE[@]}"; do
  if [[ ! -f "$web" ]]; then
    warn "falta $web"
    missing=1
    continue
  fi
  size=$(wc -c <"$web" | tr -d '[:space:]')
  if [[ "$size" -lt 40 ]]; then
    warn "$web tiene $size bytes: parece un esqueleto vacío"
    missing=1
    continue
  fi
  printf '  · %-38s %6s bytes\n' "$web" "$size"
done
# Una URL de relleno en la documentación es un enlace muerto publicado.
if grep -RIl -e 'hecate-forge-comparado' README.md docs site >/dev/null 2>&1; then
  warn "vuelve a haber una URL de relleno (hecate-forge-comparado) en README, docs o site"
  missing=1
fi
[[ "$missing" -eq 0 ]] || die "documentación o sitio incompletos"
pass "documentación y sitio completos"

printf '\n%s%sTODO EN VERDE%s — plano de datos (Python) y plano de control (Rust) verificados\n' \
  "$C_BOLD" "$C_GREEN" "$C_RESET"
printf 'la rama puede publicarse (hook pre-push satisfecho)\n\n'



