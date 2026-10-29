#!/usr/bin/env bash
#
# HECATE · verificación local (sustituto íntegro de cualquier CI en la nube).
#
# Cubre los DOS planos de la arquitectura híbrida:
#
#   Integridad y plano de datos — Python + PyTorch (`python/hecate`, `tests/python`)
#     1. guardas                 (los instrumentos del pipeline siguen intactos)
#     2. ruff check              (lint)
#     3. ruff format --check     (formato)
#     4. mypy                    (tipado estático estricto)
#     5. pytest + cobertura      (suite del plano de datos)
#     6. contrato Protobuf       (los stubs de Python no derivan del `.proto`)
#     7. fixture de paridad      (congela lo que hace el cuantizador de Python)
#     8. fixture de aceleración  (congela la política del ADR 0001 en los dos planos)
#
#   Contrato y plano de control — Rust + Tokio (`crates/core`)
#     9. cargo fmt --check       (formato de Rust)
#    10. cargo clippy::pedantic  (lints del workspace + pedantic, en UNA compilación)
#    11. cargo test --workspace  (tests de unidad + integración de Rust)
#    12. cargo build --release   (el binario `hecate-node` compila y enlaza)
#    13. bench sólo en release   (el binario debug se niega a medir, y se comprueba)
#
#   SCM, documentación y laboratorio
#    14. versión alineada        (Cargo.toml como fuente única)
#    15. andamiaje               (política, visibilidad y recetas del justfile)
#    16. sin sorpresas de git    (sin stashes ni cambios invisibles)
#    17. visibilidad para LLMs   (`llms.txt` y `.well-known/ai.txt` válidos)
#    18. laboratorio Docker      (coherencia estática: no levanta contenedores)
#    19. métricas                (la documentación coincide con el recuento)
#    20. clases CSS              (toda clase del HTML tiene regla)
#    21. enlaces internos        (resuelven dentro del repositorio, sin red)
#    22. README.md y docs/*.md existen y no están vacíos
#
# Uso:
#   ./scripts/verify.sh                 # verificación completa (ambos planos)
#   COVERAGE_MIN=80 ./scripts/verify.sh # umbral de cobertura del plano de datos
#   PYTHON=/ruta/a/python ./scripts/verify.sh
#   SKIP_RUST=1 ./scripts/verify.sh     # solo plano de datos (sin toolchain Rust)
#   SKIP_PYTHON=1 ./scripts/verify.sh   # solo plano de control (sin plano de datos)
#   VERIFY_HOOK=1 ./scripts/verify.sh   # invocado desde el hook: añade por paso
#   CARGO=/ruta/a/cargo ./scripts/verify.sh
#
# Código de salida: 0 si todo pasa, 1 si algo falla.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

COVERAGE_MIN="${COVERAGE_MIN:-70}"
MIN_DOC_BYTES="${MIN_DOC_BYTES:-200}"
SKIP_RUST="${SKIP_RUST:-0}"
SKIP_PYTHON="${SKIP_PYTHON:-0}"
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
  "docs/data-architecture/profiling.md"
  "docs/data-architecture/model-zoo.md"
  "docs/data-architecture/host-coexistence.md"
  "docs/data-architecture/modularity.md"
  "docs/audit/concurrency.md"
  "docs/audit/quantization-consistency.md"
  "docs/audit/network-security.md"
  "docs/incidents/git-authorship.md"
  "docs/benchmarks/hardware-real.md"
  "docs/benchmarks/host-guarantee.md"
  "docs/benchmarks/docker-lab.md"
  "docs/adr/0001-acceleration-ratio.md"
  "docs/adr/0002-host-guarantee.md"
  "docs/adr/README.md"
  "docs/hosting.md"
  "docs/portability.md"
  "docker/README.md"
  "docker/docker-compose.yml"
  "docs/roadmap.md"
  "docker/Dockerfile.node"
  "docker/Dockerfile.slm"
  "docker/apply-netem.sh"
  "docker/test-failover.sh"
  "docs/scm.md"
  "docs/hosting.md"
  "docs/performance/hot-paths.md"
  "docs/portability.md"
  "docs/benchmarks/methodology.md"
  "CONTRIBUTING.md"
  "CHANGELOG.md"
  "llms.txt"
)

if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_RED=$'\033[31m'
  C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'; C_BLUE=$'\033[34m'
else
  C_RESET=""; C_BOLD=""; C_RED=""; C_GREEN=""; C_YELLOW=""; C_BLUE=""
fi

STEP_TOTAL=22
[[ "$SKIP_RUST" == "1" ]] && STEP_TOTAL=17
# Plano de datos: los siete pasos 2-8 (ruff lint, ruff format, mypy, pytest, contrato
# Protobuf y los dos fixtures de paridad). Simétrico a SKIP_RUST, para que el hook pueda
# saltarse un plano entero cuando el push no lo ha tocado.
if [[ "$SKIP_RUST" == "1" && "$SKIP_PYTHON" == "1" ]]; then
  STEP_TOTAL=10
elif [[ "$SKIP_PYTHON" == "1" ]]; then
  STEP_TOTAL=15
fi
STEP=0
STEP_START=0

# Momento de arranque del paso, en milisegundos desde la epoch. Es lo que permite decir
# **cuánto** cuesta cada puerta en vez de suponerlo: la pregunta «por qué tarda tanto» se
# responde con esta columna, no con una estimación.
ahora_ms() { printf '%s' "$(( $(date +%s%N) / 1000000 ))"; }

section() {
  STEP=$((STEP + 1))
  STEP_START=$(ahora_ms)
  printf '\n%s%s[%d/%d] %s%s\n' "$C_BOLD" "$C_BLUE" "$STEP" "$STEP_TOTAL" "$1" "$C_RESET"
}

# El tiempo se imprime al cerrar el paso, así que un fallo también lo deja medido.
transcurrido() {
  if [[ -n "${VERIFY_HOOK:-}" && "$STEP_START" -gt 0 ]]; then
    printf '  %s(%d ms)%s\n' "$C_YELLOW" "$(( $(ahora_ms) - STEP_START ))" "$C_RESET"
  fi
}

pass() { transcurrido; printf '%s  ✔ %s%s\n' "$C_GREEN" "$1" "$C_RESET"; }
warn() { printf '%s  ! %s%s\n' "$C_YELLOW" "$1" "$C_RESET"; }
die()  { transcurrido; printf '%s  ✘ %s%s\n' "$C_RED" "$1" "$C_RESET" >&2; exit 1; }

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

# --------------------------------------------------- preflight · puntero `.git`
# El árbol vive en OneDrive y el repositorio real fuera, así que `.git` es un **fichero** de una
# línea que apunta a `C:/Users/josep/Projects/hecate-git`. OneDrive lo ha sustituido por un
# directorio vacío tres veces, y el síntoma es `fatal: not a git repository` estallando en medio de
# otro paso, lejos de la causa.
#
# Va antes que nada y **no es un `section`**: no verifica el código, verifica el entorno. Contarlo
# como paso obligaría a renumerar las 22 secciones del fichero cada vez que se añade un preflight,
# y lo que aporta un paso es su mensaje, no su número.
#
# El blindaje por atributos (`attrib +r +h +s`) **no** se comprueba aquí, y es deliberado: se midió
# que el atributo de sólo lectura impide sobrescribir el contenido pero **no** impide borrar el
# fichero, que es como lo reemplaza OneDrive. Fallar un push por un atributo que no evita el fallo
# sería teatro. Lo comprueba `fix-git-dir.ps1 -Check`, que es donde se repara.
preflight_git_pointer() {
  local puntero="$ROOT_DIR/.git"
  local linea gitdir

  # Un `.git` que es directorio **con** `HEAD` y `objects` es un clon normal: no hay nada que
  # comprobar. Un `.git` que es directorio y está vacío es exactamente el fallo de OneDrive, y hay
  # que distinguirlos: tratarlos igual dejaría pasar el caso que este preflight existe para cazar.
  if [[ -d "$puntero" ]]; then
    if [[ -f "$puntero/HEAD" && -d "$puntero/objects" ]]; then
      return 0
    fi
    printf '\n%s  ✘ %s es un DIRECTORIO vacío%s\n' "$C_RED" "$puntero" "$C_RESET" >&2
    printf '    eso no es un clon: es OneDrive habiendo reemplazado el puntero.\n' >&2
    printf '    el repositorio real no se ha tocado; el puntero cuesta un comando recrearlo:\n' >&2
    printf '      pwsh -File scripts/fix-git-dir.ps1\n' >&2
    exit 1
  fi
  if [[ ! -f "$puntero" ]]; then
    printf '\n%s  ✘ no existe %s%s\n' "$C_RED" "$puntero" "$C_RESET" >&2
    printf '    el repositorio no tiene ni puntero ni directorio .git.\n' >&2
    printf '    reparalo con:  pwsh -File scripts/fix-git-dir.ps1\n' >&2
    exit 1
  fi

  linea="$(head -n 1 -- "$puntero" 2>/dev/null | tr -d '\r' || true)"
  case "$linea" in
    gitdir:*) gitdir="${linea#gitdir: }" ;;
    *)
      printf '\n%s  ✘ %s no es un puntero válido%s\n' "$C_RED" "$puntero" "$C_RESET" >&2
      printf '    primera línea: %s\n' "${linea:-<vacío>}" >&2
      printf '    reparalo con:  pwsh -File scripts/fix-git-dir.ps1\n' >&2
      exit 1
      ;;
  esac

  # El destino tiene que existir y **ser un repositorio**: un `gitdir:` que apunta a la nada deja a
  # git con un error distinto y más confuso («not a git repository: <ruta>»).
  if [[ ! -d "$gitdir" || ! -f "$gitdir/HEAD" || ! -d "$gitdir/objects" ]]; then
    printf '\n%s  ✘ el puntero .git apunta a un repositorio que no está%s\n' "$C_RED" "$C_RESET" >&2
    printf '    destino: %s\n' "$gitdir" >&2
    printf '    comprueba que el repositorio real existe y sigue en su sitio.\n' >&2
    printf '    si existe en otra ruta:  pwsh -File scripts/fix-git-dir.ps1 -GitDir <ruta>\n' >&2
    exit 1
  fi

  printf '  gitdir: %s\n' "$gitdir"
}

preflight_git_pointer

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

# ------------------------------------------------------------- 1. integridad de los guardas
# Sin esto, borrar un guarda no rompe ninguna puerta: el pipeline se degrada en
# silencio. Va primero porque comprueba que los demas pasos siguen existiendo.
section "guardas · los instrumentos del pipeline siguen intactos"
# $NODE no existe en este script; node se resuelve por PATH como en check_site_ux.
command -v node >/dev/null 2>&1 || die "no se encontro node (necesario para check-guards.mjs)"
# Sin esta linea, un check-guards.mjs ausente se manifiesta como un error de node
# ("cannot find module") que parece un fallo del pipeline y no un guarda que falta.
[ -f "$ROOT_DIR/scripts/check-guards.mjs" ] || die "guarda ausente: scripts/check-guards.mjs (el pipeline no puede verificar la integridad de sus instrumentos)"
node "$ROOT_DIR/scripts/check-guards.mjs" || die "la integridad de los guardas no se cumple"
pass "los guardas del pipeline estan completos"

if [[ "$SKIP_PYTHON" == "1" ]]; then
  warn "SKIP_PYTHON=1: se omite el plano de datos (Python). Sólo es legítimo si el push no toca python/, tests/python/, pyproject.toml ni scripts/*.py"
else

# ------------------------------------------------------------- 2. lint (ruff)
section "ruff check · lint del plano de datos"
"$PY" -m ruff check --no-fix .
pass "sin avisos de lint"

# ------------------------------------------------------------- 3. formato (ruff)
section "ruff format --check · formato de Python"
"$PY" -m ruff format --check .
pass "formato consistente"

# ------------------------------------------------------------- 4. tipos (mypy)
section "mypy · tipado estático de src/hecate"
"$PY" -m mypy
pass "tipado correcto (modo estricto)"

# ------------------------------------------------------------- 5. tests + cobertura
section "pytest · suite del plano de datos (mínimo ${COVERAGE_MIN} %)"
"$PY" -m pytest --cov=hecate --cov-report=term-missing --cov-report=xml --cov-fail-under="$COVERAGE_MIN"
pass "tests en verde y cobertura suficiente"

# ------------------------------------------------------------- 6. contrato Protobuf
section "contrato Protobuf · stubs de Python alineados con proto/"
[[ -f "scripts/gen-proto.sh" ]] || die "falta scripts/gen-proto.sh: no se puede verificar la deriva del contrato"
bash scripts/gen-proto.sh --check
pass "los stubs generados coinciden con proto/hecate/mesh/v1/dataplane.proto"

# ------------------------------------------------------------- 7. fixture de paridad cuantización
# Rust no cuantiza: consume variantes ya cuantizadas. Lo que sí se puede comprobar —y es lo
# que protege la garantía— es que el fixture congelado sigue describiendo lo que hace el
# algoritmo de Python. Si alguien cambia el redondeo, el grupo o el orden de los nibbles sin
# regenerarlo, este paso falla antes de que el test de paridad de Rust dé un falso verde.
section "paridad de cuantización · el fixture coincide con el algoritmo de Python"
[[ -f "scripts/emit_quant_fixture.py" ]] || die "falta scripts/emit_quant_fixture.py"
"$PY" scripts/emit_quant_fixture.py --check
pass "el fixture de paridad de cuantización está al día"

# ------------------------------------------------------------- 8. fixture de aceleración (ADR 0001)
# El ADR 0001 hace que los dos planos tengan que calcular el mismo ratio de aceleración y la
# misma tabla de admisibilidad. El fixture congela la salida de Python; si cambia la política
# sin regenerarlo, el test de paridad de Rust daría un falso verde.
section "paridad de aceleración · el fixture coincide con el ADR 0001"
[[ -f "scripts/emit_acceleration_fixture.py" ]] || die "falta scripts/emit_acceleration_fixture.py"
"$PY" scripts/emit_acceleration_fixture.py --check
pass "el fixture de paridad de aceleración está al día"

fi  # SKIP_PYTHON

# ------------------------------------------------------------- 9. cargo fmt
if [[ "$SKIP_RUST" != "1" ]]; then
  section "cargo fmt --check · formato de Rust"
  "$CARGO_BIN" fmt --all -- --check
  pass "formato consistente"
fi

# ------------------------------------------------------------ 10. clippy pedantic
# `pedantic` completo con la lista de excepciones de `Cargo.toml` aplicada. Fuera de esa
# lista no puede quedar ni un aviso: si aparece uno, o se corrige o se documenta con su
# razón en `[workspace.lints.clippy]`.
#
# Por qué **no** hay además un paso aparte `clippy -- -D warnings`: se probó y no miraba
# nada que este no mire. `[workspace.lints.clippy]` declara `all = deny` y `pedantic = warn`,
# el `-D warnings` de aquí convierte el segundo en `deny`, y los diez `-A` de abajo son
# exactamente los diez `allow` del manifiesto. Dos invocaciones de clippy son, para cargo,
# dos compilaciones completas del workspace porque los argumentos forman parte de la huella
# de caché: el paso redundante costaba minutos en cada push y no podía fallar solo.
if [[ "$SKIP_RUST" != "1" ]]; then
  section "cargo clippy::pedantic · sin avisos no justificados"
  "$CARGO_BIN" clippy --workspace --all-targets --locked -- \
    -D warnings -W clippy::pedantic \
    -A clippy::module_name_repetitions -A clippy::missing_errors_doc \
    -A clippy::missing_panics_doc -A clippy::must_use_candidate \
    -A clippy::cast_precision_loss -A clippy::cast_possible_truncation \
    -A clippy::cast_sign_loss -A clippy::doc_markdown \
    -A clippy::too_many_lines -A clippy::items_after_statements
  pass "pedantic limpio fuera de la lista justificada"
fi

# ------------------------------------------------------------ 11. cargo test
if [[ "$SKIP_RUST" != "1" ]]; then
  section "cargo test · suite del plano de control (Rust + Tokio)"
  "$CARGO_BIN" test --workspace --locked
  pass "tests de Rust en verde"
fi

# ------------------------------------------------------------ 12. build de release
if [[ "$SKIP_RUST" != "1" ]]; then
  section "cargo build --release · binario hecate-node"
  "$CARGO_BIN" build --release --locked -p hecate_node
  pass "binario de release compilado y enlazado"
fi

# ------------------------------------------------------------ 13. los benchmarks exigen release
# Medir con el binario de debug da ~70x menos GFLOPS y clasifica mal el tier del nodo, que
# es lo que decide la variante de modelo. El binario se niega; aquí se comprueba que se
# niega de verdad, ejecutándolo (un test que no puede fallar no es un test).
if [[ "$SKIP_RUST" != "1" ]]; then
  section "bench · el binario de debug se niega a medir"
  "$CARGO_BIN" build --locked -p hecate_node 2>/dev/null
  debug_bin="target/debug/hecate-node"
  [[ -f "$debug_bin.exe" ]] && debug_bin="target/debug/hecate-node.exe"
  if [[ ! -x "$debug_bin" && ! -f "$debug_bin" ]]; then
    die "no se encontró el binario de debug en target/debug/"
  fi
  if "$debug_bin" bench --mock --nodes 1 --requests 1 >/dev/null 2>&1; then
    die "el binario de debug aceptó ejecutar bench: la guardia de release no funciona"
  fi
  release_bin="target/release/hecate-node"
  [[ -f "$release_bin.exe" ]] && release_bin="target/release/hecate-node.exe"
  if ! "$release_bin" bench --mock --nodes 1 --requests 5 --concurrency 1 >/dev/null 2>&1; then
    die "el binario de release no pudo ejecutar bench"
  fi
  pass "debug rechazado, release aceptado"
fi

# ------------------------------------------------------------ 14. versión alineada (fuente única)
section "versión · Cargo.toml como fuente única"
"$PY" scripts/check_versions.py
pass "versión alineada entre Rust, Python, CHANGELOG y CITATION"

# ------------------------------------------------------------ 15. andamiaje
section "andamiaje · política, visibilidad y recetas"
bash scripts/check-scaffolding.sh
pass "andamiaje completo"

# ------------------------------------------------------------ 16. estado de git sin sorpresas
#
# Un `git stash` olvidado deja trabajo invisible: el árbol está limpio, las puertas pasan y esas
# líneas no están en ningún commit. Pasó en `v1.8.0` — dos stashes de semanas antes, uno ya
# aplicado y otro superado por commits posteriores—. No se aborta porque un stash puede ser
# legítimo mientras se trabaja; se avisa para que nadie lo confunda con «no hay cambios».
section "git · sin stashes ni cambios invisibles"
stashes=$(git stash list 2>/dev/null | wc -l | tr -d ' ')
if [[ "$stashes" != "0" ]]; then
  warn "$stashes stash(es) pendientes: su contenido NO está en ningún commit"
  git stash list | sed 's/^/    /'
else
  pass "sin stashes pendientes"
fi
untracked=$(git status --porcelain --untracked-files=normal 2>/dev/null | grep -c '^??' || true)
if [[ "$untracked" != "0" ]]; then
  warn "$untracked fichero(s) sin seguimiento: no entrarán en el push"
  git status --porcelain --untracked-files=normal | grep '^??' | head -5 | sed 's/^/    /'
else
  pass "sin ficheros sin seguimiento"
fi

# ------------------------------------------------------------ 17. visibilidad para LLMs
section "llms.txt · estructura y enlaces"
bash scripts/check-llms-txt.sh
pass "llms.txt y .well-known/ai.txt válidos"

# ------------------------------------------------------------ 18. laboratorio Docker (sin ejecutarlo)
# El laboratorio no se puede levantar aquí —esta máquina no tiene Docker— pero sí se puede
# comprobar que es coherente: sintaxis de los dos scripts, estructura del compose, servicios
# que los scripts esperan, puertos en loopback y `.dockerignore`. Lo que no se comprueba —que
# los contenedores arranquen— está declarado como pendiente en docs/benchmarks/docker-lab.md.
section "laboratorio Docker · coherencia estática (no se ejecuta)"
[[ -f "scripts/check_docker_lab.py" ]] || die "falta scripts/check_docker_lab.py"
"$PY" scripts/check_docker_lab.py
pass "laboratorio Docker coherente"

# ------------------------------------------------------------ 19. cifras · coinciden con el recuento
# Los números del proyecto aparecen en el README, en `llms.txt`, en el manifiesto para
# máquinas y en el sitio. Escritos a mano derivan: el audit encontró `0.6.0` en dos de ellos
# cuando el workspace ya iba por otra versión. `examples/metrics.json` los centraliza; este
# paso comprueba que nadie se ha quedado atrás, y re-deriva lo que se puede leer del árbol
# para que un JSON escrito a mano tampoco cuele.
section "métricas · la documentación coincide con el recuento"
[[ -f "scripts/check_metrics.py" ]] || die "falta scripts/check_metrics.py"
[[ -f "examples/metrics.json" ]] || die "falta examples/metrics.json (bash scripts/count-tests.sh)"
"$PY" scripts/check_metrics.py
pass "cifras alineadas en README, llms.txt, ai.txt y el sitio"

# ------------------------------------------------------------ 20. clases del HTML con regla CSS
# Una clase sin regla no da error: el navegador aplica lo que hubiera por defecto y el bloque
# se ve distinto sin que nada avise. Así se encontró `.figure--md` usada y sin definir.
section "CSS · toda clase del HTML tiene regla"
[[ -f "scripts/check-css-classes.py" ]] || die "falta scripts/check-css-classes.py"
"$PY" scripts/check-css-classes.py
pass "toda clase del HTML tiene regla CSS"

# ------------------------------------------------------------ 21. enlaces internos (sin salir a Internet)
# Detecta un enlace del README o de llms.txt que apunta a un fichero que ya no existe. No
# comprueba los externos: la verificación obligatoria tiene que funcionar sin conexión.
section "enlaces internos · resuelven dentro del repositorio"
"$PY" scripts/check_hosting_links.py --offline
pass "todos los enlaces internos resuelven"

# ------------------------------------------------------------ 22. documentación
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

# El total que se anuncia tiene que ser el que se ha ejecutado. Un `[7/23]` cuando quedan
# 22 pasos es una cifra inventada en la salida que lee el operador, y este repositorio no
# publica cifras sin comprobarlas. Este guardián es el que faltaba: el 16b de más arriba
# nació de añadir un paso sin renumerar, y nadie se enteró.
if [[ "$STEP" -ne "$STEP_TOTAL" ]]; then
  die "se anunciaron $STEP_TOTAL pasos y se ejecutaron $STEP"
fi

printf '\n%s%sTODO EN VERDE%s — %s\n' \
  "$C_BOLD" "$C_GREEN" "$C_RESET" \
  "$(
    if [[ "$SKIP_RUST" == "1" && "$SKIP_PYTHON" == "1" ]]; then
      printf 'sólo SCM y documentación; NINGUNO de los dos planos se ha verificado aquí'
    elif [[ "$SKIP_RUST" == "1" ]]; then
      printf 'solo plano de datos (Python); el plano de control NO se ha verificado aquí'
    elif [[ "$SKIP_PYTHON" == "1" ]]; then
      printf 'solo plano de control (Rust); el plano de datos NO se ha verificado aquí'
    else
      printf 'plano de datos (Python) y plano de control (Rust) verificados'
    fi
  )"
printf 'la rama puede publicarse (hook pre-push satisfecho)\n\n'




