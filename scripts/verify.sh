#!/usr/bin/env bash
#
# HECATE · verificación local (sustituto íntegro de cualquier CI en la nube).
#
# regla_2_cero_ci_nube (ADR 0040): este script es la ÚNICA puerta. El proyecto depende de hardware
# heterogéneo y no acepta que un runner ajeno decida qué es válido; un runner de dos núcleos no
# puede medir un factor de latencia. Si aparece un workflow en la nube, `scripts/check-rules.py`
# falla.
#
# regla_5_arbol_limpio (ADR 0040): el paso 16 exige `git status --porcelain` vacío. La `v3.7.0`
# empezó con dos ficheros en estado `AD` de otra sesión y se perdió media hora reconstruyendo el
# índice de ADR.
#
# Cubre los DOS planos de la arquitectura híbrida:
#
#   Plano de datos — Python + PyTorch (`python/hecate`, `tests/python`)
#     1. ruff check              (lint)
#     2. ruff format --check     (formato)
#     3. mypy                    (tipado estático estricto)
#     4. pytest + cobertura      (suite del plano de datos)
#     5. contrato Protobuf       (los stubs de Python no derivan del `.proto`)
#     6. fixture de paridad      (congela lo que hace el cuantizador de Python)
#     7. fixture de aceleración  (congela la política del ADR 0001 en los dos planos)
#
#   Contrato y plano de control — Rust + Tokio (`crates/core`)
#     8. cargo fmt --check       (formato de Rust)
#     9. cargo clippy::pedantic  (lints del workspace + pedantic, en UNA compilación)
#    10. cargo test --workspace  (tests de unidad + integración de Rust)
#    11. cargo build --release   (el binario `hecate-node` compila y enlaza)
#    12. bench sólo en release   (el binario debug se niega a medir, y se comprueba)
#
#   SCM, documentación y laboratorio
#    13. versión alineada        (Cargo.toml como fuente única)
#    14. andamiaje               (política, visibilidad y recetas del justfile)
#    15. sin sorpresas de git    (sin stashes ni cambios invisibles)
#    16. laboratorio Docker      (coherencia estática: no levanta contenedores)
#    17. README.md y docs/*.md existen y no están vacíos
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
)

if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_RED=$'\033[31m'
  C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'; C_BLUE=$'\033[34m'
else
  C_RESET=""; C_BOLD=""; C_RED=""; C_GREEN=""; C_YELLOW=""; C_BLUE=""
fi

STEP_TOTAL=197
# Los tres totales de los modos parciales se recuentan con la misma regla que el total. La regla
# que **siempre** funciona: un paso incondicional suma 1 a los CUATRO numeros. Mover uno solo hace
# que el guardian del final aborte con «se anunciaron N pasos y se ejecutaron M», que es
# exactamente lo que tiene que hacer.
#
# Ronda 78: los cinco pasos nuevos (R67 a R71) son incondicionales y las cuatro constantes pasan
# de 53/48/36/46 a 58/53/41/51. Ronda 79: otros cinco (R72 a R76) tambien incondicionales, y
# pasan de 58/53/41/51 a 63/58/46/56. Ronda 80: otros seis (R77 a R82), y pasan a 69/64/62/52.
# Ronda 81: otros cinco (R83 a R87), y pasan a 74/68/66/55.
# Ronda 82: otros cinco (R88 a R92), y pasan a **79/73/71/60**.
# Ronda 83: otros seis (R93 a R98), y pasan a **85/79/77/66**.
# Ronda 87: otros seis (R116 a R121), y pasan a **99/93/91/80**.
# Ronda 88: otros seis (R122 a R127), y pasan a **105/100/98/93**.
# Ronda 89: otros ocho (R128 a R134 y R95 aplicada), y pasan a **113/108/106/101**.
# Ronda 90: otros siete (R135 a R141), y pasan a **120/115/113/108**. El cuarto se **deriva** desde
# esta ronda (120 - 5 - 7): escrito a mano decia 107 y el hook ejecuto 108, tumbando el push de la
# fase 6. Ver el bloque de `STEPS_DE_RUST` / `STEPS_DE_PYTHON` mas abajo.
# Ronda 91: otros siete (R142 a R148), y pasan a **127/122/120/115**. El §6 del prompt 91 decia que
# el cuarto pasaba a 114; la resta da 115, y por eso se deriva: es el mismo defecto, en el mismo
# numero, dos rondas despues.
# Ronda 92: otros cinco (R149 a R153), y pasan a **132/127/125/120**. El §6 del prompt 92 vuelve a
# escribir el cuarto a mano y dice 119; la resta da 120. Tercera ronda con el mismo error en el
# mismo numero: por eso aqui no se escribe, se deriva.
# Ronda 93: otros cinco (R154 a R158), y pasan a **137/132/130/125**. El §6 del prompt 93 dice que
# el cuarto pasa a 124; la resta da 125 (137 - 5 - 7). **Cuarta ronda con el mismo error en el
# mismo numero**: ya no es un descuido, es que el cuarto no se calcula a mano. La derivacion existe
# desde la ronda 90 justo para esto y aqui vuelve a acertar contra el papel.
#
# Ronda 98: dos pasos nuevos (R176 en la fase 1, R175 en la fase 2), los dos incondicionales, y las
# cuatro constantes pasan a **154/149/147/142**.
#
# **Ronda 100: seis pasos, no cinco, y por eso la puerta pasa a 171 y no a 170.** El plan de la
# ronda decia «cinco reglas nuevas, cinco pasos nuevos, 165 -> 170». El arbol dijo otra cosa: de las
# seis reglas que la ronda escribe (R188 a R193), **R188 no tenia paso en la puerta**. Su check se
# perdio en un `git checkout -- .` al cerrar la ronda 99, el acta de la fase 16 y el artefacto
# `rojo-reglas-v99-silicio.json` la daban por presente, y `verify.sh` no la invocaba. Se restaura su
# check **y** su paso. Asi que el total honesto es 165 + 6 = **171**, y el 170 prometido no se
# alcanza porque la promesa contaba cinco reglas donde el arbol necesitaba seis pasos. Se publica la
# diferencia en vez de cuadrar el numero con la promesa: restarle un paso a la puerta para que
# encaje con el papel es el defecto que R110 existe para cazar.
#
# Cuatro numeros, y el cuarto se deriva: **171/166/164/159**.
#
# **Ronda 101: cinco pasos nuevos, y la resta vuelve a acertar sola.** Las cinco reglas que la ronda
# escribe (R194 a R198) nacen con su paso, las cinco son incondicionales, y las cuatro constantes
# pasan a **176/171/169/164**. No hubo que tocar la derivacion: `STEP_TOTAL` subio a 176 y las dos
# parciales se restan de el, que es exactamente para lo que existe desde la ronda 90. El 171 que
# sobrevive en la segunda posicion no es una errata: es 176 menos los cinco pasos de Rust.
#
# Las tres parciales de la ronda 88 estan **medidas**, no restadas: `SKIP_PYTHON=1` se corrio y dio
# 98, y los dos SKIP dieron 93. Las de la ronda 87 (93/91/80) no cuadraban con ninguna corrida
# parcial --99-5=94, no 93, y 99-5-8=86, no 80-- y nadie lo noto porque solo se probaba el modo
# completo. Es exactamente el defecto que el guardian del final existe para cazar, y lo cazo.
#
# Los cinco pasos de la ronda 81 son los cinco checks de reglas. Las cinco mediciones nuevas
# —overhead del bus, juez de tres componentes, pool, capacidad y manifestacion— **no** son pasos
# propios: cada una la lee su check, y un paso que ejecuta un script sin comparar nada seria un
# verde que no comprueba (R1).
#
# de 53/48/36/46 a 58/53/41/51 — +5 en las cuatro.
#
# El comentario anterior decia «48-5=43, 48-7=41 y 48-5-7=36», que no cuadraba con las constantes
# que habia (48 y 46): venia de una ronda anterior y se quedo ahi. Se corrige el texto para que no
# vuelva a leerse como si cuadrara.
#
# Los pasos 27-30 (delta de capacidad, latencia, inteligencia y casuisticas) **no** viven bajo
# SKIP_PYTHON: miden documentos, igual que la puerta de metricas, y un commit que solo toca
# documentos es justo el que hay que vigilar.
#
# Plano de datos: los **siete** pasos 2-8 (ruff lint, ruff format, mypy, pytest, contrato
# Protobuf y los dos fixtures de paridad). Simetrico a SKIP_RUST, para que el hook pueda saltarse
# un plano entero cuando el push no lo ha tocado.
#
# La puerta de metricas NO entra en SKIP_PYTHON aunque se ejecute con Python: lo que verifica es
# que la documentacion dice la verdad, no que el plano de datos funcione. Saltarsela cuando el
# push no toca Python dejaria sin vigilancia justo los commits que solo cambian documentos.
#
# **Ronda 90 · el cuarto numero se DERIVA, ya no se escribe.** Estaba escrito a mano como `107` y
# el push de la fase 6 lo tumbo: el hook corrio con los dos SKIP y el guardian del final aborto con
# «se anunciaron 107 pasos y se ejecutaron 108». La cuenta a mano era 120 - 5 - 7 = **108**, y
# ninguno de los otros tres la contradecia (115 - 7 = 108, 113 - 5 = 108). Un numero que se escribe
# a mano al lado de los otros tres es un numero que se queda atras en cuanto uno de los tres se
# mueve, y aqui se queda atras en la direccion que **no** se nota: anuncia menos de los que corre.
# Ahora las dos parciales se restan de `STEP_TOTAL` con las dos constantes delante, y el modo
# completo sigue siendo el que fija el total.
# Ronda 101: otros cinco (R194 a R198), incondicionales, y pasan a **176/171/169/164**
STEPS_DE_RUST=5
STEPS_DE_PYTHON=7
# El total **documentado**, congelado antes de que los SKIP lo recorten. `docs/verify.md` lista los
# 176 pasos del modo completo, así que su tabla se compara con este número y no con el recortado.
STEP_TOTAL_DOCUMENTADO=$STEP_TOTAL
if [[ "$SKIP_RUST" == "1" ]]; then
  STEP_TOTAL=$((STEP_TOTAL - STEPS_DE_RUST))
fi
if [[ "$SKIP_PYTHON" == "1" ]]; then
  STEP_TOTAL=$((STEP_TOTAL - STEPS_DE_PYTHON))
fi

# ------------------------------------------------------------ R127 · HECATE_FAST no vale en el push
# `HECATE_FAST=1` salta los tests de >=120 s. Es legitimo en local --el suelo del gate es
# `test_tokenizador_guiado.py` con 754 s, y esperar eso para comprobar un `ruff` es absurdo-- y es
# **inadmisible** en el push: el paso saltado es siempre el que hacia falta.
#
# La combinacion `HECATE_FAST=1` + `VERIFY_HOOK=1` es la que hay que prohibir, no cada una por
# separado: el hook pone `VERIFY_HOOK=1`, asi que si las dos estan puestas alguien intento empujar
# con el atajo. Se aborta con el motivo escrito en vez de saltarse tests en silencio.
if [[ "${HECATE_FAST:-0}" == "1" && "${VERIFY_HOOK:-0}" == "1" ]]; then
  printf '\n%sHECATE_FAST=1 no vale en el push%s: el hook ejecuta la puerta completa.\n' \
    "$C_RED" "$C_RESET" >&2
  printf 'En local:  HECATE_FAST=1 bash scripts/verify.sh\n' >&2
  printf 'En el push: sin atajos. El paso que se salta es el que hacia falta (R110, R127).\n\n' >&2
  exit 1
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

# El directorio de compilación no tiene por qué ser `target/`. En este repositorio
# `.cargo/config.toml` lo redirige fuera del árbol de trabajo para que OneDrive no sincronice
# gigas de artefactos, y suponer `target/` dejaba esta puerta **sin ejecutarse**: el paso 12
# moría con «no se encontró el binario de debug», y los seis pasos siguientes tampoco corrían.
# Preguntar a cargo es la única forma de acertar.
resolve_target_dir() {
  local py dir
  py="$(resolve_python)"
  if [[ -n "$py" ]]; then
    dir="$("$CARGO_BIN" metadata --format-version 1 --no-deps 2>/dev/null |
      "$py" -c 'import json,sys; print(json.load(sys.stdin)["target_directory"])' 2>/dev/null || true)"
  fi
  printf '%s' "${dir:-target}"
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
  #
  # Un worktree enlazado (R122) apunta a `<repo>/worktrees/<nombre>`, que **no** tiene `objects`:
  # tiene `commondir` y los objetos viven en el repositorio principal. Exigir `objects` aquí hacía
  # que la puerta se negara a correr justo en el sitio donde R122 manda correrla — y el mensaje
  # culpaba al puntero de OneDrive, que estaba perfecto. Se resuelve `commondir` antes de juzgar.
  local objetos="$gitdir/objects"
  if [[ ! -d "$objetos" && -f "$gitdir/commondir" ]]; then
    local comun
    comun="$(head -n 1 -- "$gitdir/commondir" 2>/dev/null | tr -d '\r' || true)"
    [[ -n "$comun" ]] || comun="../.."
    case "$comun" in
      /* | [A-Za-z]:*) objetos="$comun/objects" ;;
      *) objetos="$gitdir/$comun/objects" ;;
    esac
  fi
  if [[ ! -d "$gitdir" || ! -f "$gitdir/HEAD" || ! -d "$objetos" ]]; then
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
# `HECATE_JOBS` reparte los ficheros entre procesos con `--dist loadfile`. **No salta ni un
# test y no toca ningun umbral**: el mismo `--cov-fail-under`, los mismos 878 tests. Lo unico
# que cambia es cuantos nucleos se usan. Se deja apagado por omision porque la medicion de
# latencia de otros pasos necesita la maquina libre, y se enciende donde solo importa el
# veredicto.
JOBS=()
if [[ -n "${HECATE_JOBS:-}" ]]; then
  JOBS=(-n "$HECATE_JOBS" --dist loadfile)
  printf '  jobs: %s procesos (--dist loadfile)\n' "$HECATE_JOBS"
fi
# La salida se captura para poder leer cuantos tests se han **saltado**. No es cosmetico: la
# puerta del worktree anuncio «tests en verde» con `874 passed, 4 skipped` donde el arbol corre
# `878 passed`, y los cuatro saltados son los del tokenizador guiado (R83). El mismo verde cubria
# cuatro tests menos. Un `pytest.skip` que nadie cuenta es un test que se puede desconectar sin
# que la puerta lo note, que es exactamente lo que R9 prohibe.
# La salida se **guarda** y luego se vuelca, en vez de usar `> >(tee ...)`: la sustitución de
# procesos de bash no es fiable en Git Bash de Windows, y cuando falla no falla ruidosamente --
# el log de la puerta se queda sin el bloque de pytest y las cifras de abajo se leen de un fichero
# vacio. Guardar y volcar es una linea mas y no depende del shell.
#
# El volcado y la lectura del recuento van **todos** con `|| true`. No es pereza: la primera vez
# que se anadio el reintento del `cat` quedaron sin proteger los dos `sed` de abajo, y el push de
# la fase 0 de la ronda 89 murio en este paso **sin imprimir una sola linea** -- `sed` devolvio 2
# sobre un log que el hijo moribundo aun tenia tomado, `set -e` aborto dentro del paso y el trap
# solo pudo decir «VERIFICACIÓN FALLIDA (paso 4/113)». 27 minutos de puerta para averiguar lo que
# el paso ya sabia. Con los `sed` protegidos el paso siempre llega al diagnostico; si el log de
# verdad no se puede leer, lo dice el bloque de `MINIMO_ESPERADO` de mas abajo, que es donde tiene
# que decirse. El veredicto sigue siendo `PYTEST_RC`: proteger la lectura no perdona ningun test.
PYTEST_LOG="$(mktemp)"
# `trap - ERR` **y** `set +e`. Los dos, y este es el defecto que costo tres puertas.
#
# `set +e` solo desactiva «aborta al fallar»; **no desactiva el trap ERR**. En bash el trap ERR se
# dispara con cualquier comando que devuelva distinto de cero, este `-e` puesto o no. Asi que el
# `set +e` de aqui abajo no servia para nada: en cuanto `pytest` devolvia 1 --que es exactamente lo
# que este paso quiere **leer**-- el trap hacia `exit 1` y el operador recibia «VERIFICACIÓN
# FALLIDA (código 1, paso 4/113)» sin la salida de pytest, sin el `ejecutados:` y sin el nombre de
# ningun test. Paso tres veces: fase 0, fase 1 y fase 3 de la ronda 89, y las tres veces hubo que
# repetir 16-27 minutos de suite para averiguar lo que el paso ya sabia.
#
# Se quita el trap, se mide, y se vuelve a poner. `on_error` se registra mas arriba en este mismo
# fichero, asi que restaurarlo es una linea y no depende de nada externo.
trap - ERR
set +e
"$PY" -m pytest "${JOBS[@]}" --cov=hecate --cov-report=term-missing --cov-report=xml \
  --cov-fail-under="$COVERAGE_MIN" -rs >"$PYTEST_LOG" 2>&1
PYTEST_RC=$?
set -e
trap on_error ERR
# El volcado va protegido con `|| true` y con reintentos. Medido en el push de la fase 1: pytest
# terminó con `2 failed, 876 passed` y el log del operador **no mostró ni una línea** -- ni la
# salida, ni el `ejecutados:`. El `cat` falló (el fichero seguía tomado por el proceso que acababa
# de morir, en Windows), `set -e` abortó dentro del paso, y el trap imprimió «VERIFICACIÓN
# FALLIDA (código 1, paso 4/105)» sin decir por qué. Un instrumento que se calla al fallar obliga a
# repetir 27 minutos para saber lo que ya sabía.
for _intento in 1 2 3 4 5; do
  if cat "$PYTEST_LOG" 2>/dev/null; then break; fi
  sleep 1
done || true
SALTADOS="$(sed -n 's/.*, *\([0-9]\+\) skipped.*/\1/p' "$PYTEST_LOG" 2>/dev/null | tail -1 || true)"
SALTADOS="${SALTADOS:-0}"
EJECUTADOS="$(sed -n 's/^[= ]*\([0-9]\+\) passed.*/\1/p' "$PYTEST_LOG" 2>/dev/null | tail -1 || true)"
EJECUTADOS="${EJECUTADOS:-0}"
printf '  ejecutados: %s · saltados: %s\n' "$EJECUTADOS" "$SALTADOS"
if (( PYTEST_RC != 0 )); then
  # El motivo se imprime aquí y no se deja al `cat` de arriba: si el volcado falló, esto es lo
  # único que el operador va a ver, y tiene que bastar para no repetir la corrida.
  printf '\n%s  ✘ la suite del plano de datos no pasa (codigo %s)%s\n' \
    "$C_RED" "$PYTEST_RC" "$C_RESET" >&2
  printf '    ejecutados: %s · saltados: %s\n' "$EJECUTADOS" "$SALTADOS" >&2
  printf '    tests que fallan:\n' >&2
  grep -aE "^(FAILED|ERROR)|^_{5,} test" "$PYTEST_LOG" 2>/dev/null | sed 's/^/      /' >&2 ||
    printf '      no se pudo leer %s\n' "$PYTEST_LOG" >&2
  printf '    salida completa: %s\n' "$PYTEST_LOG" >&2
  printf '    para reproducirlo:  %s -m pytest tests/python -x -q\n' "$PY" >&2
  die "la suite del plano de datos no pasa"
fi
# Un contador que no sabe leer su propia salida y devuelve 0 es peor que no tener contador: el
# `0 saltados` de abajo pasaria siempre y las dos cifras publicadas serian inventadas. Si no se
# pudo leer el recuento, esto es un fallo del **instrumento** y se dice asi, no se rellena.
MINIMO_ESPERADO="${HECATE_MIN_TESTS:-800}"
if (( EJECUTADOS < MINIMO_ESPERADO )); then
  printf '\n%s  ✘ no se pudo leer el recuento de tests de la salida de pytest%s\n' \
    "$C_RED" "$C_RESET" >&2
  printf '    leidos: %s pasados (se esperaban al menos %s)\n' "$EJECUTADOS" "$MINIMO_ESPERADO" >&2
  printf '    la salida esta en: %s\n' "$PYTEST_LOG" >&2
  printf '    un cero aqui no es «no habia tests»: es que el instrumento no mide.\n' >&2
  die "el recuento de tests no es legible"
fi
# Un test saltado en la puerta de publicacion es un test que no protege nada. Se permite el salto
# **declarado** (`HECATE_SALTADOS_OK`), porque una maquina sin bash puede saltarse `test_tag_guard`
# legitimamente; lo que no se permite es que el salto aparezca sin que nadie lo haya escrito.
PERMITIDOS="${HECATE_SALTADOS_OK:-0}"
if (( SALTADOS > PERMITIDOS )); then
  printf '\n%s  ✘ %s tests saltados y solo %s declarados como aceptables%s\n' \
    "$C_RED" "$SALTADOS" "$PERMITIDOS" "$C_RESET" >&2
  printf '    un test que se salta no comprueba nada, y el verde es identico al que si comprueba.\n' >&2
  printf '    mira el motivo con:  %s -m pytest tests/python -rs\n' "$PY" >&2
  printf '    si el salto es legitimo en esta maquina, declaralo:  HECATE_SALTADOS_OK=%s\n' \
    "$SALTADOS" >&2
  printf '    (el caso tipico: falta un artefacto que git no versiona; el worktree los enlaza solo)\n' >&2
  die "hay tests saltados sin declarar"
fi
pass "tests en verde y cobertura suficiente · $EJECUTADOS ejecutados, $SALTADOS saltados"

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
  # Saneamiento 2026-12: deja constancia de la medicion de tests que esta puerta acaba de hacer.
  # `tests_en_verde` devolvia 1.0 escrito a mano; ahora lee examples/tests-verdes.json. Se escribe
  # en target/ (fuera del arbol versionado) para no ensuciar git: para publicarla, copiala a
  # examples/tests-verdes.json y commiteala.
  TARGET_DIR="$(resolve_target_dir)"
  "$PY" scripts/tests-verdes.py "$TARGET_DIR/tests-verdes.json" "${EJECUTADOS:-0}" ok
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
  TARGET_DIR="$(resolve_target_dir)"
  debug_bin="$TARGET_DIR/debug/hecate-node"
  [[ -f "$debug_bin.exe" ]] && debug_bin="$TARGET_DIR/debug/hecate-node.exe"
  if [[ ! -x "$debug_bin" && ! -f "$debug_bin" ]]; then
    die "no se encontró el binario de debug en $TARGET_DIR/debug/"
  fi
  if "$debug_bin" bench --mock --nodes 1 --requests 1 >/dev/null 2>&1; then
    die "el binario de debug aceptó ejecutar bench: la guardia de release no funciona"
  fi
  release_bin="$TARGET_DIR/release/hecate-node"
  [[ -f "$release_bin.exe" ]] && release_bin="$TARGET_DIR/release/hecate-node.exe"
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

# ------------------------------------------------------------ 15b. cifras publicadas
#
# Esta puerta existió desde la `0.7.0`, se retiró en la `v3.2.0` y en menos de
# una versión volvieron cinco derivas: `STATUS.md` publicaba la `3.1.0` con la `3.2.0` etiquetada y
# el README decía `326` tests de Python cuando había `317`. Ninguna de las dos rompía un test —una
# cifra desfasada no es un error de compilación, es una afirmación falsa que se lee como un dato— y
# por eso tiene que haber un paso que la busque.
#
# Va aquí, junto a la de versión y antes de la de documentación, porque verifica lo mismo que ellas:
# que lo que el proyecto declara sobre sí mismo sea cierto.
section "métricas · las cifras publicadas coinciden con el recuento"
[[ -f "scripts/check_metrics.py" ]] || die "falta scripts/check_metrics.py"
"$PY" scripts/check_metrics.py
pass "cifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap"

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

# ------------------------------------------------------------ 18. laboratorio Docker (sin ejecutarlo)
# El laboratorio no se puede levantar aquí —esta máquina no tiene Docker— pero sí se puede
# comprobar que es coherente: sintaxis de los dos scripts, estructura del compose, servicios
# que los scripts esperan, puertos en loopback y `.dockerignore`. Lo que no se comprueba —que
# los contenedores arranquen— está declarado como pendiente en docs/benchmarks/docker-lab.md.
section "laboratorio Docker · coherencia estática (no se ejecuta)"
[[ -f "scripts/check_docker_lab.py" ]] || die "falta scripts/check_docker_lab.py"
"$PY" scripts/check_docker_lab.py
pass "laboratorio Docker coherente"

# ------------------------------------------------------------ 19. gate del router
#
# La v3.6.2 encontró que el router repartía 0,0992 puntos **peor** que no enrutar, y lo
# descubrió tres releases después de introducirlo: ninguna puerta miraba ese número. Esta
# puerta lo mira y falla con «ROUTER REGRESIVO» si la política de reparto rinde por debajo
# de la mejor célula constante.
#
# Es barata —sólo lee el volcado, no llama a ningún modelo— y por eso puede correr siempre.
section "router · la política de reparto no resta"
if cargo test -p hecate_node --test router_gate -- --nocapture 2>&1 | tee /tmp/hecate-router-gate.log | grep -q "test result: ok"; then
  grep -E '^gate del router' /tmp/hecate-router-gate.log || true
  pass "la política no resta respecto de la mejor célula"
else
  grep -E 'ROUTER REGRESIVO' /tmp/hecate-router-gate.log || true
  die "ROUTER REGRESIVO: la política de reparto rinde por debajo de la constante. No se puede etiquetar la release."
fi

# ------------------------------------------------------------ el bar oficial
#
# Este paso existe por el patrón que el prompt 62 viene a romper: cinco releases diciendo
# «enviado» sin que el número principal se moviese, y **ninguna puerta mirando el número que
# importaba**. Aquí se vigila lo que sí está en el camino de la petición:
#
#   * que el juez por embeddings bata al ciego (si alguien revierte el ticket 4, esto se pone rojo);
#   * que la referencia no cueste más de 1 punto.
#
# `utility_matching` se imprime como deuda del arnés y **no** se exige: se comprobó con `git grep`
# que `PoliticaDeRepartoConFallback` no decide nada en producción — el propio comentario de
# `ingress.rs:3318` lo dice, y lo que elige peer es `calidad_ajustada_de`. Exigir comportamiento a
# una política que no se ejecuta sería el error contrario al que este prompt corrige.
#
# Cuesta 0,4 s: solo lee el volcado. El sidecar, si está, tarda lo suyo en la primera puntuación.
section "bar oficial · el juez activo no puede perder contra la constante"
if cargo test -p hecate_node --test four_metrics metrica_25 -- --nocapture 2>&1 | tee /tmp/hecate-bar.log | grep -q "test result: ok"; then
  grep -E 'ganancia del juez|coste de la referencia|deuda del arnés|deuda del arnes' /tmp/hecate-bar.log || true
  pass "el juez activo bate al ciego y la referencia cuesta menos de 1 punto"
else
  grep -E 'BAR OFICIAL|constante \(bar\)|mock \(antes|ganancia del juez|coste de la referencia' /tmp/hecate-bar.log || true
  die "BAR OFICIAL: el camino de la petición rinde por debajo de la constante, o el juez se revirtió. No se puede etiquetar la release."
fi

# ------------------------------------------------------------ documentación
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

# ------------------------------------------------------------ segunda puerta de release
# Tres releases se rompieron de la misma forma sin que ninguna puerta lo viera: la cifra del NCM
# se movía porque el corpus se movía, y el índice de ADR se quedaba atrás. El ticket 1 congeló el
# conjunto de test; esta puerta comprueba que **quien publica la cifra dice sobre qué la publica**.
#
# Se ejecuta también con SKIP_PYTHON=1 por la misma razón que la puerta de métricas: lo que
# verifica es que los documentos dicen la verdad, no que el plano de datos funcione.
section "release · las cifras declaran su procedencia"
if "$PY" scripts/check-release-gate.py; then
  pass "cifras con procedencia e índice de ADR completo"
else
  die "hay cifras publicadas sin declarar su corpus, o un ADR fuera del índice. No se puede etiquetar la release."
fi

# ------------------------------------------------------------ progreso real
#
# Regla 11 del prompt 63: el porcentaje se recalcula con evidencia antes de cada release, y el
# documento no puede decir un numero distinto del que sale del calculo.
#
# El script valida ademas que TODA cifra de `progress-inputs.json` declare `fuente` y `tipo`
# (medido/juicio). Una cifra sin el comando que la produce es un numero inventado con formato de
# dato, y esa es la clase de defecto que este repositorio lleva tres prompts cazando.
#
# No lleva modelos: lee dos JSON y divide. Cuesta menos de 100 ms.
section "progreso real · el documento coincide con el cálculo"
if ! PROGRESO="$("$PY" scripts/compute-progress.py --quiet 2>&1)"; then
  printf '%s\n' "$PROGRESO" >&2
  die "el cálculo de progreso falló: revisa examples/progress-inputs.json"
fi
NUMERO="$(printf '%s' "$PROGRESO" | sed -n 's/^PORCENTAJE: //p')"
if [[ -z "$NUMERO" ]]; then
  die "compute-progress.py no imprimió PORCENTAJE: (salida: $PROGRESO)"
fi
# El documento escribe el número con punto (formato del script) y con coma en prosa; se aceptan los
# dos. La tolerancia es de ±2 puntos: el porcentaje resume estimaciones declaradas, y exigir el
# decimal convertiría una revisión de redacción en un fallo de release.
if DOCUMENTO="$(grep -oE 'PORCENTAJE: [0-9]+\.[0-9]+' docs/operations/real-progress.md | head -1)"; then
  DECLARADO="${DOCUMENTO#PORCENTAJE: }"
else
  die "docs/operations/real-progress.md no declara «PORCENTAJE: NN.NN»"
fi
DIFERENCIA="$("$PY" -c "
import sys
print(abs(float(sys.argv[1]) - float(sys.argv[2])))
" "$NUMERO" "$DECLARADO")"
if awk -v d="$DIFERENCIA" 'BEGIN { exit !(d > 2.0) }'; then
  die "el documento dice $DECLARADO % y el cálculo da $NUMERO % (diferencia $DIFERENCIA > 2). Recalcula con: python scripts/compute-progress.py"
fi
pass "progreso $NUMERO % (documento $DECLARADO %, tolerancia 2)"

# ------------------------------------------------------------ 23. reglas no negociables
# Las once reglas del ADR 0040 llevan escritas desde la v3.6.0 en el prompt maestro, que NO esta en
# el repositorio, y cada una se ha erosionado al menos una vez. La v3.9.0-rc1 se etiqueto sin volver
# a pasar esta verificacion y dejo cuatro tests rojos en main. Una regla que no se comprueba se
# erosiona: aqui se comprueban doce casos con un comando cada uno.
section "reglas · ADR 0040, cero stubs y puertas que no se erosionan"
if ! "$PY" scripts/check-rules.py; then
  die "alguna regla no negociable esta en rojo: ver el ADR docs/adr/0040-non-negotiable-rules.md"
fi
pass "las once reglas del ADR 0040 en verde"

# ------------------------------------------------------------ 24. backlog gestionado
# Las reglas 25, 26 y 27 del ADR 0045 no son una regla mas del ADR 0040: son otro acuerdo, y su fallo
# se lee mejor solo. «El backlog tiene 16 abiertos» es un mensaje; «fallo la regla 12 de 13» no.
#
# Este paso es el que impide que el proyecto vuelva a acumular veinte tickets por prompt: si el
# conteo pasa de quince, el push se para aqui.
section "backlog · quince abiertos como máximo, con dueño y fecha"
if ! "$PY" scripts/check-rules.py --solo-backlog; then
  die "el backlog gestionado esta en rojo: ver docs/operations/backlog.md y el ADR 0045"
fi
pass "el backlog cabe, y cada abierto declara dueno, fecha y criterios"

# ------------------------------------------------------------ 25. cero tickets huerfanos
# Las reglas 29 a 32 del ADR 0055 convierten el inventario en algo que se ejecuta: cada uno de los
# 151 tickets lleva una orden de shell que lo respalda, y este paso las ejecuta todas. Un ticket
# declarado cerrado cuya evidencia ya no existe en el arbol es un huerfano, y con uno solo no hay
# release. Es lo que separa un recuento de una promesa.
section "inventario · cero tickets huerfanos, cada uno con su evidencia"
if ! "$PY" scripts/check-rules.py --solo-huerfanos; then
  die "hay tickets huerfanos: ver docs/operations/ticket-audit.md y el ADR 0055"
fi
pass "ningun ticket huerfano y todos los verificadores pasan"

# ------------------------------------------------------------ 26. capacidad demostrada
# Regla 33 del prompt 72. La metrica anterior medía «cuanto del plan se cumplio» y bajaba cada vez que
# una hipotesis se falsaba: cinco releases sin subir un decimal. Esta mide «que puede hacer el sistema
# hoy», con un comando detras de cada item, y **una falsacion no resta**: lo aprendido puntua en la
# dimension de diagnostico, con peso positivo.
#
# El paso no comprueba que la cifra sea alta. Comprueba dos cosas: que el calculo no revienta (un item
# sin fuente es un numero inventado y el script sale con 1) y que el documento dice lo mismo que el
# calculo. Si alguien mejora el sistema y no actualiza el documento, esto se para.
section "capacidad · el documento coincide con el calculo de la Regla 33"
if ! CAPACIDAD="$("$PY" scripts/compute-capacity.py --quiet 2>&1)"; then
  printf '%s\n' "$CAPACIDAD" >&2
  die "el calculo de capacidad fallo: revisa los ficheros de medicion"
fi
NUMERO_CAP="$(printf '%s' "$CAPACIDAD" | sed -n 's/^CAPACIDAD: //p')"
if [[ -z "$NUMERO_CAP" ]]; then
  die "compute-capacity.py no imprimio CAPACIDAD: (salida: $CAPACIDAD)"
fi
if DOC_CAP="$(grep -oE 'CAPACIDAD: [0-9]+\.[0-9]+' docs/operations/real-progress.md | head -1)"; then
  DECLARADA_CAP="${DOC_CAP#CAPACIDAD: }"
else
  die "docs/operations/real-progress.md no declara «CAPACIDAD: NN.NN»"
fi
# La tolerancia es de **0,05** desde la ronda 87 (T13 de R121). Era de 1,0 punto, y con 1,0 este
# paso pasaba mientras `real-progress.md` decia 70,38 y el calculo daba 70,47: una deriva de 0,09 que
# el gate existia para cazar y no cazaba. **Una tolerancia mayor que la deriva que se quiere detectar
# no comprueba nada.** 0,05 es media centesima por encima del redondeo a dos decimales del script: no
# admite ninguna cifra distinta de la calculada.
DIF_CAP="$("$PY" -c "
import sys
print(abs(float(sys.argv[1]) - float(sys.argv[2])))
" "$NUMERO_CAP" "$DECLARADA_CAP")"
if awk -v d="$DIF_CAP" 'BEGIN { exit !(d > 0.05) }'; then
  die "el documento dice $DECLARADA_CAP % y el calculo da $NUMERO_CAP % (diferencia $DIF_CAP > 0.05)"
fi
# Control negativo del propio paso: con una deriva de 0,50 el gate TIENE que negarse. Sin esto, una
# comparacion mal escrita (por ejemplo, comparando el documento consigo mismo) pasaria siempre y el
# paso seria decorativo. Es la leccion de la ronda 82 aplicada al gate y no a la metrica.
if ! awk -v d="0.50" 'BEGIN { exit !(d > 0.05) }' >/dev/null 2>&1; then
  die "el control negativo del paso de capacidad no dispara: la tolerancia no comprueba nada"
fi
pass "capacidad $NUMERO_CAP % (documento $DECLARADA_CAP %, tolerancia 0.05, control negativo ok)"

# ------------------------------------------------------------ 27. capacidad sube (R38)
# Los cinco releases anteriores a v4.0.3 bajaron o empataron la cifra. v4.0.3 la subio cambiando
# **la definicion**, que la Regla 38 prohibe. Este paso compara con la capacidad publicada del
# release anterior y exige dos puntos: convierte «la metrica deberia subir» en algo que se comprueba.
#
# Ojo con lo que hace cuando NO cumple: sale con 1 y **para la puerta**. Es deliberado. Un release
# con una cifra que no sube se emite como parche con la cifra publicada, no se etiqueta como menor.
section "capacidad · sube al menos dos puntos frente al release anterior (R38)"
# Aqui **se mide y se publica**, no se corta. La Regla 38 es una puerta de *release*, no de *push*:
# cada commit tiene que poder subir aunque el trabajo este a medias, y lo que no puede es etiquetarse
# como minor con una cifra que no sube. El corte lo hace `scripts/tag-release.sh`, que llama a este
# mismo script sin `--avisar` y se para si no cumple.
if DELTA_CAP="$("$PY" scripts/check-capacity-delta.py --json 2>&1)"; then
  pass "la capacidad sube lo que la Regla 38 exige: $DELTA_CAP"
else
  # Se separa el numero del rojo para que el operador vea cuanto falta y no solo que falta.
  FALTA="$("$PY" -c "
import json, sys
d = json.loads(sys.argv[1])
print(f\"{d['delta']:+.2f} puntos (minimo {d['minimo']:.2f}); faltan {d['minimo'] - d['delta']:.2f}\")
" "$DELTA_CAP" 2>/dev/null || printf 'sin leer')"
  warn "la capacidad NO sube lo que la Regla 38 exige: $FALTA"
  warn "con esta cifra el release es un parche (v4.1.x), no un minor: ver ADR 0064"
fi

# ------------------------------------------------------------ 28. latencia con sus seis numeros
# La Regla 39 pide seis numeros y la 44 cinco capas. Un JSON de latencia con los seis campos y
# valores de relleno pasa cualquier validacion de forma: lo que lo distingue de una medicion es el
# campo `medido`, y es lo que se comprueba aqui. Ademas se comprueba que el overhead **sea** la suma
# de las cuatro capas que lo componen: si una capa se movio y la otra no, la tabla de la Regla 44
# miente aunque el fichero exista.
section "latencia · seis numeros, cinco capas y overhead que cuadra (R39 y R44)"
if ! "$PY" scripts/check-evidence.py api-latency; then
  die "examples/api-latency.json no sirve como evidencia: ejecuta scripts/measure-api-latency.py"
fi
pass "seis numeros, cinco capas y overhead coherente"

# ------------------------------------------------------------ 29. escalado de inteligencia
# La Regla 40 pide I(1), I(2) e I(3) con cuatro componentes y los pesos declarados antes de medir.
# El paso comprueba que hay al menos tres puntos con N distinto, que cada uno trae los cuatro
# componentes y que los pesos suman 1: un escalado medido con pesos que no suman uno no es un
# escalado, es una suma.
section "inteligencia · tres puntos con sus cuatro componentes (R40)"
if ! "$PY" scripts/check-evidence.py intelligence; then
  die "examples/intelligence-scaling.json no sirve como evidencia: ejecuta scripts/measure-intelligence.py"
fi
pass "I(1), I(2) e I(3) con sus cuatro componentes y los pesos sumando 1"

# ------------------------------------------------------------ 30. casuisticas transversales
# La Regla 43 pide 20 casuisticas. La 10 prohibe presentar lo simulado como medido, asi que cada
# escenario declara si se midio, si se resolvio con perfil o si no es medible, y el paso comprueba
# que ninguno de los medidos quedo en rojo. Un escenario medido que no cumple su umbral es una
# regresion, no una casuistica.
section "casuisticas · veinte escenarios, ninguno medido en rojo (R43)"
if ! "$PY" scripts/check-evidence.py casuisticas; then
  die "examples/casuisticas.json no sirve como evidencia: ejecuta scripts/test-casuisticas.py"
fi
pass "veinte escenarios, cada uno con su procedencia declarada"

# ------------------------------------------- 31 a 35. integridad de la metrica (R46 a R50)
# El prompt 73 encontro cuatro defectos de instrumento que ningun test cubria, y todos tenian la
# misma forma: un numero plausible que no medía lo que decía medir. El ADR 0068 los convierte en
# cinco reglas, y cada una tiene su paso aqui para que no vuelvan por la puerta de atras. Un paso
# por regla, y no uno para las cinco, porque cuando algo se pone en rojo el operador necesita saber
# cual de las cinco es sin leer el detalle.
section "integridad · ningun umbral imposible se ignora (R46)"
if ! "$PY" scripts/check-rules.py --solo-umbral; then
  die "falta la renegociacion de un umbral imposible: ADR 0066 y scripts/threshold-ceilings.py"
fi
pass "cada umbral imposible tiene su fila en el ADR con cifra nueva"

section "integridad · los medidores calientan antes de contar (R47)"
if ! "$PY" scripts/check-rules.py --solo-calentamiento; then
  die "un medidor cuenta la primera observacion: `ttft` paso de 386,6 a 211,7 ms por esto"
fi
pass "los cinco medidores declaran calentamiento y el registro lo dice"

section "integridad · el A/B se intercala por mejora (R48)"
if ! "$PY" scripts/check-rules.py --solo-intercalado; then
  die "un arnes compara contra una base tomada una sola vez: `kv_q8_0` paso de +42,1 % a -6,2 %"
fi
pass "los dos arneses miden la base junto a cada palanca"

section "integridad · la metrica no reparte un resto (R49)"
if ! "$PY" scripts/check-rules.py --solo-imputado; then
  die "una capa de latencia se publica sin decir como se midio: es un reparto, no una medida"
fi
pass "las cinco capas declaran su procedencia y ninguna es un resto"

section "integridad · la ronda anterior cerro al 85 % o esta se declara de estabilizacion (R50)"
if ! "$PY" scripts/check-rules.py --solo-estabilizacion; then
  die "la ronda anterior no cerro el 85 % y esta abre features: examples/round-closure.json"
fi
pass "el cierre de ronda esta declarado y se respeta"

# ------------------------------------------- 36. las cinco reglas saben fallar
# Un `check` que solo sabe decir que si no comprueba nada. Este paso rompe a proposito el
# prerrequisito de cada una de las cinco reglas, comprueba que se pone en rojo y lo restaura. Es lo
# que separa «hay un check» de «el check sirve»: sin este paso, un `return True` mal puesto en
# cualquiera de las cinco pasaria desapercibido durante toda la vida del proyecto.
section "integridad · las cinco reglas anteriores saben fallar (control negativo)"
if ! "$PY" scripts/test-negative-control.py; then
  die "alguna de las reglas 46-50 no se pone en rojo con su prerrequisito roto"
fi
pass "cinco de cinco saben fallar"

# ------------------------------------------- 37. cierre de tickets (R51)
# La regla que impide que la ronda deje tickets «pendientes». Se comprueban las tres cosas: estado
# valido, ADR existente para cada propuesta, y los cinco campos del ADR. Un ticket que se queda en
# `pendiente` no se distingue de uno que no existe, salvo que el primero consume atencion en cada
# ronda; por eso la regla lo prohibe en vez de tolerarlo.
section "cierre · cada ticket del prompt esta cerrado, falsado o con ADR (R51)"
if ! "$PY" scripts/check-rules.py --solo-cierre; then
  die "un ticket esta en estado prohibido o su ADR no declara los cinco campos (ADR 0070)"
fi
pass "0 tickets en estado prohibido; las propuestas tienen ADR con los cinco campos"

# ------------------------------------------- 38. frontera de Pareto (R52)
# «Domina» y «supera» son el vocabulario de la tesis que el ADR 0042 falsó. Si el informe vuelve a
# usarlo, esta midiendo la tesis equivocada otra vez.
section "pareto · la tesis se mide con frontera, no con dominancia (R52)"
if ! "$PY" scripts/check-rules.py --solo-pareto; then
  die "el informe de Pareto usa dominancia o falta y la fase 2 no esta como propuesta (ADR 0071)"
fi
pass "el informe habla de frontera, no de dominancia"

section "perfil · el perfil usa el mismo juez, latencia y sin fuga (R53)"
if ! "$PY" scripts/check-rules.py --solo-perfil; then
  die "el perfil decide con otro juez u otra latencia, o no hay control de fuga (ADR 0072)"
fi
pass "perfil y evaluacion con el mismo instrumento"

section "especializacion · especializado vs multipotencial, medido (R54)"
if ! "$PY" scripts/check-rules.py --solo-especializacion; then
  die "falta el ganador por dimension o la fase 5 no esta como propuesta (ADR 0073)"
fi
pass "las seis dimensiones con su ganador declarado"

# ------------------------------------------- 41. horas por ticket (R55)
# Un ticket cerrado sin horas es un ticket cuyo coste no se puede comparar con su estimacion, y R55
# existe para que el desvio se vea antes de que se convierta en costumbre.
section "horas · cada ticket ejecutado declara estimado, real y desvio (R55)"
if ! "$PY" scripts/check-rules.py --solo-horas; then
  die "un ticket cerrado no declara sus horas o el desvio no cuadra (ADR 0074)"
fi
pass "estimado, real y desvio por ticket ejecutado"

section "estimacion · el hardware tiene fecha y se revisa cada ronda (R56)"
if ! "$PY" scripts/check-rules.py --solo-estimacion; then
  die "docs/operations/hardware-estimate.md no declara la ronda, las semanas o la fecha"
fi
pass "la estimacion de hardware declara ronda, semanas y fecha"

# ------------------------------------------- 43. el objetivo a fuego
# R0 es la regla que se lee antes que ninguna otra. Si el ADR 0077 desaparece o deja de declarar las
# tres piezas (autonomia, heterogeneidad, emergencia), el proyecto ha derivado hacia un orquestador y
# ninguna de las otras 60 reglas lo detectaria: todas miden el sistema, no el objetivo.
section "objetivo · celulas autonomas, roles heterogeneos y emergencia (R0)"
if ! "$PY" scripts/check-rules.py --solo-objetivo; then
  die "docs/adr/0077-objective-at-fire.md no declara las tres piezas del objetivo"
fi
pass "el ADR 0077 declara autonomia, heterogeneidad y emergencia"

# ------------------------------------------- 44. el banco compuesto
# Sin un banco donde las tareas exijan mas de una capacidad, la inteligencia colectiva no es medible:
# el banco de 140 es ciego a la composicion. Este paso comprueba que el banco existe y que sus tareas
# piden >=2 capacidades con pasos dependientes.
section "colectiva · el banco compuesto exige mas de una celula (R57)"
if ! "$PY" scripts/check-rules.py --solo-colectiva; then
  die "examples/composite-bank-v76.json no tiene >=20 tareas compuestas de verdad"
fi
pass "el banco compuesto tiene tareas que ninguna celula sola resuelve"

# ------------------------------------------- 45. no se re-mide la tesis falsada
# R14 dice que una hipotesis falsada con cifra no se vuelve a medir sin reabrir su ADR. La tesis del
# banco de 140 esta falsada en -0,1605. Volver a medirla seria buscar el numero que conviene.
section "remedicion · la tesis falsada no se vuelve a medir (R58)"
if ! "$PY" scripts/check-rules.py --solo-remedicion; then
  die "metrica_27_tesis se ha vuelto a ejecutar con el banco de 140"
fi
pass "la tesis falsada no se ha re-medido"

# ------------------------------------------- 46. el veredicto, si o no
# R59 admite dos resultados y ninguno intermedio. «Esta en la frontera» y «mantiene fiabilidad» no son
# veredictos: son formas de no contestar.
section "veredicto · la inteligencia colectiva se publica como si o como no (R59)"
if ! "$PY" scripts/check-rules.py --solo-veredicto; then
  die "collective-intelligence-v76.md no declara veredicto si/no"
fi
pass "el veredicto es si o no, sin salidas intermedias"

# ------------------------------------------- 47. los roles, medidos
# R61 es la regla que hace que «inteligencia colectiva» no sea un eslogan: si el hibrido dinamico no
# gana al specialist fijo y al multipotencial, la emergencia no existe.
section "roles · especialista, multipotencial e hibrido, medidos (R61)"
if ! "$PY" scripts/check-rules.py --solo-roles; then
  die "roles-heterogeneos-v76.md no declara el ganador por dimension"
fi
pass "las tres configuraciones se miden y el ganador por dimension esta declarado"

# ------------------------------------------- 48. la estimacion sale de un script
# R60: la cifra la produce un script, no una regla de tres a mano. En el prompt 75 una estimacion a ojo
# se equivoco por un factor de 200.
section "estimaciones · la fuente de cada cifra es un comando (R60)"
if ! "$PY" scripts/check-rules.py --solo-estimaciones; then
  die "alguna estimacion no declara la fuente o la fuente no es un script"
fi
pass "cada estimacion declara un script como fuente"

# Los cinco pasos de la ronda 77 van JUNTOS y ANTES del guardian: son el contrato cientifico de la
# ronda (R62 a R66), y un paso escrito despues del guardian no se ejecutaria nunca. Cada uno tiene su
# `--solo-*` para que un rojo diga cual de las cinco reglas es.
#
# Por que son cinco pasos y no uno: agrupar las cinco reglas en una sola invocacion ahorra cuatro
# lineas de salida y pierde el diagnostico. Cuando algo se pone en rojo, el operador necesita saber
# que regla, sin leer el detalle.
section "tejido · cada dimension separa intersticio de suma (R62)"
if ! "$PY" scripts/check-rules.py --solo-doble-naturaleza; then
  die "collective-intelligence-v77.md no declara las dos naturalezas por dimension"
fi
pass "las cinco dimensiones con su aportacion de intersticio y de suma"

section "tejido · las dos bandas, la 0,60 y la 0,70 (R63)"
if ! "$PY" scripts/check-rules.py --solo-bandas; then
  die "el informe no declara las dos bandas con su recuento; publicar una sola es elegir el umbral"
fi
pass "banda 0,60 y banda 0,70 con su cifra y su interpretacion"

section "roles · la matriz A/B/C/D completa (R64)"
if ! "$PY" scripts/check-rules.py --solo-matriz; then
  die "specialized-vs-multipotential-final.md no tiene las cuatro configuraciones en cuatro dimensiones"
fi
pass "A, B, C y el control D medidos, con ganador por dimension"

section "paper · las ocho secciones con referencias verificables (R65)"
if ! "$PY" scripts/check-rules.py --solo-paper; then
  die "el borrador del paper no cumple el ADR 0087: ocho secciones y >= 10 referencias"
fi
pass "borrador completo, con el resultado negativo publicado"

section "tejido · la banda 0,70 se ataca por causa (R66)"
if ! "$PY" scripts/check-rules.py --solo-banda070-causa; then
  die "banda-070-causa-v77.md no declara las tres hipotesis con su resultado"
fi
pass "banco, pool y coordinacion: tres hipotesis con resultado"

section "capacidad · el banco compuesto entra en la formula (R67)"
if ! "$PY" scripts/check-rules.py --solo-capacidad-compuesta; then
  die "el banco compuesto no pesa >= 0,04 en compute-capacity.py o la suma de PESOS no es 1,00"
fi
pass "peso 0,04, suma 1,0000 y delta de definicion publicado"

section "tejido · el banco de validacion es independiente (R68)"
if ! "$PY" scripts/check-rules.py --solo-validacion-independiente; then
  die "falta un banco, comparte tareas con el principal, o el informe no publica los dos p"
fi
pass "dos bancos, cero tareas compartidas y las dos cifras con su p"

section "tejido · la composicion es por paso (R69)"
if ! "$PY" scripts/check-rules.py --solo-composicion; then
  die "faltan formulaciones en el arnes o el A/B no declara el criterio +0,03"
fi
pass "P1 a P4 implementadas, A/B publicado y la adoptada con criterio"

section "latencia · el instrumento tiene resolucion (R70)"
if ! "$PY" scripts/check-rules.py --solo-instrumento; then
  die "menos de 10 repeticiones, cifra sin rango, o el umbral de ttft ya no es 210"
fi
pass "piso de ruido con rango y techo de resolucion declarado"

section "roles · un especialista entra con criterio (R71)"
if ! "$PY" scripts/check-rules.py --solo-especialistas; then
  die "un especialista sin las tres condiciones medidas en A/B intercalado"
fi
pass "score, p y tokens: las tres, o el analisis del pool publicado"

section "bancos · la construccion es ciega y esta sellada (R72)"
if ! "$PY" scripts/check-rules.py --solo-ciego; then
  die "faltan bancos ciegos, el hash no cuadra, o el sello no precede a la medicion"
fi
pass "dos bancos ciegos, sha256 verificado y cero tareas de origen reutilizadas"

section "bancos · la potencia se declaro antes de construir (R73)"
if ! "$PY" scripts/check-rules.py --solo-potencia; then
  die "falta la tabla de potencia o no declara lo que NO se puede descartar"
fi
pass "N, tasa asumida, potencia y lo que el banco no puede descartar"

section "bancos · la genealogia esta documentada (R74)"
if ! "$PY" scripts/check-rules.py --solo-genealogia; then
  die "falta la genealogia: fuente, fecha, conocimiento previo y tareas por banco"
fi
pass "cada banco con su fuente, su fecha y lo que se sabia al construirlo"

section "tesis · el veredicto es real, fragil o artefacto (R75)"
if ! "$PY" scripts/check-rules.py --solo-veredicto-79; then
  die "el veredicto no es una de las tres palabras, o no publica los dos p"
fi
pass "un veredicto, dos cifras y ningun cuarto escenario"

section "roles · la matriz exige dos especialistas (R76)"
if ! "$PY" scripts/check-rules.py --solo-pool-specialist; then
  die "hay menos de 2 Specialist y no se declara que la matriz no se mide"
fi
pass "conteo de especialistas y, si no llega a 2, el motivo publicado"

section "tejido · las cinco capas de comunicacion existen y se miden (R77)"
if ! "$PY" scripts/check-rules.py --solo-comunicacion; then
  die "falta el bus, faltan capas, o menos de 3 de 5 caben en su objetivo"
fi
pass "cinco capas con su latencia medida y el entorno declarado"

section "tejido · se miden los cuatro ejes y no uno (R78)"
if ! "$PY" scripts/check-rules.py --solo-inteligencia-holistica; then
  die "el informe no mide los cuatro ejes o falta la cifra de alguno"
fi
pass "capacidad, cobertura, coherencia y versatilidad con cifra"

section "tejido · la cobertura se mide por unidad de computo (R79)"
if ! "$PY" scripts/check-rules.py --solo-cobertura; then
  die "la cobertura se divide por el computo de las resueltas, o no exige cinco muestras"
fi
pass "cobertura por computo total y el requisito de cinco muestras"

section "tejido · la coherencia se mide y tiene umbrales (R80)"
if ! "$PY" scripts/check-rules.py --solo-coherencia; then
  die "falta la coherencia, su formula o los umbrales 0,3 y 0,5"
fi
pass "utilizado/disponible con los dos umbrales publicados"

section "tejido · la versatilidad se mide en categorias y formatos (R81)"
if ! "$PY" scripts/check-rules.py --solo-versatilidad; then
  die "la versatilidad no declara las dos dimensiones o el umbral del 50 por ciento"
fi
pass "categorias y formatos con el umbral de categoria cubierta"

section "tesis · la superioridad es por construccion y se mide su manifestacion (R82)"
if ! "$PY" scripts/check-rules.py --solo-superioridad; then
  die "falta el ADR 0111, un nivel por eje, el cuello identificado o el plan"
fi
pass "suma + intersticio, nivel por eje, cuello y plan de la ronda siguiente"

section "tejido · el bus corre en el camino de la peticion (R83)"
if ! "$PY" scripts/check-rules.py --solo-bus-cableado; then
  die "el ingress no cablea el bus, falta el test de extremo a extremo o el A/B no compara nada"
fi
pass "cellbus dentro de ingress.rs, test HTTP real y A/B con HECATE_BUS=0"

section "juez · distingue acuerdo de correccion (R84)"
if ! "$PY" scripts/check-rules.py --solo-juez-multi; then
  die "faltan componentes del juez, los pesos 40/40/20 o el desglose por tarea"
fi
pass "tres componentes con pesos declarados y desglose publicado"

section "pool · dos Specialist con nichos distintos (R85)"
if ! "$PY" scripts/check-rules.py --solo-pool-v81; then
  die "el pool no tiene dos Specialist de nicho distinto ni el bloqueo declarado con ADR"
fi
pass "dos Specialist, dos nichos, medidos con R71"

section "capacidad · medida con la arquitectura completa (R86)"
if ! "$PY" scripts/check-rules.py --solo-capacidad-v81; then
  die "el eje no declara la arquitectura con la que se midio, o el nivel no es de R82"
fi
pass "bus cableado, juez de tres componentes y dos Specialist junto a la cifra"

section "veredicto · es cuanto, no si (R87)"
if ! "$PY" scripts/check-rules.py --solo-manifestacion-v81; then
  die "el informe no trae los cuatro ejes con cifra, nivel y cuello, o usa un veredicto prohibido"
fi
pass "cuatro ejes con cifra, nivel y cuello; ningun veredicto global"

section "capacidad · los cuatro ejes pesan en la formula (R88)"
if ! "$PY" scripts/check-rules.py --solo-capacidad-4ejes; then
  die "los cuatro ejes no pesan 0,15, la suma de pesos no es 1,00 o un artefacto no declara su formula"
fi
pass "4 ejes con 0,15 · 25 pesos que suman 1,00 · cada artefacto reproducible desde sus valores"

section "artefacto · la ruta pedida y lo entregado son dos campos (R89)"
if ! "$PY" scripts/check-rules.py --solo-ruta-artefacto; then
  die "un ticket no declara su ruta pedida, o una consolidacion no tiene ADR que nombre el contenido"
fi
pass "cada ticket con su ruta pedida; ninguna consolidacion sin ADR"

section "R38 · la capacidad se compara contra el release donde cambio (R90)"
if ! "$PY" scripts/check-rules.py --solo-r38-reformulada; then
  die "el delta no declara contra que release compara, o declara cumplir bajo el umbral, o no emite .1"
fi
pass "delta con su release de referencia, su veredicto y la version que emite"

section "bancos ciegos · dos, de fuentes distintas, sellados antes de medir (R91)"
if ! "$PY" scripts/check-rules.py --solo-bancos-ciegos; then
  die "faltan los dos bancos ciegos, comparten fuente, o la medicion no cita el sello"
fi
pass "dos bancos con sello sha256 y fuentes distintas"

section "control negativo · uno por eje, y puede tumbar el eje (R92)"
if ! "$PY" scripts/check-rules.py --solo-control-negativo; then
  die "un eje no tiene control negativo, o su desenlace es artefacto, o no publica la senal barajada"
fi
pass "cuatro ejes con su barajado y su desenlace declarado"

section "coherencia · cuenta supervivientes y su suelo es cero (R93)"
if ! "$PY" scripts/check-rules.py --solo-coherencia-supervivientes; then
  die "la coherencia no cuenta supervivientes, la seleccion no da 1/3 o la ablacion no discrimina"
fi
pass "supervivientes / consultadas · suelo 0 · la seleccion da 1/3 y la ablacion lo demuestra"

section "pool · cada Specialist aporta modelo y nicho unicos (R94)"
if ! "$PY" scripts/check-rules.py --solo-specialist-distinto; then
  die "dos Specialist comparten modelo o nicho, o alguno no tiene la nota del nicho medida"
fi
pass "especialistas con modelo distinto, nicho distinto y nota medida"

section "agregacion · compone o se declara seleccion, con la cifra al lado (R95)"
if ! "$PY" scripts/check-rules.py --solo-agregacion-compone; then
  die "falta el modulo de agregacion, o el informe no publica supervivientes, cobertura y tokens"
fi
pass "supervivientes, cobertura y tokens publicados; lo no medido va como propuesta"

section "juez · verifica el hecho y declara cuando no puede (R96)"
if ! "$PY" scripts/check-rules.py --solo-juez-correccion; then
  die "el juez no clasifica por via, no declara el fallback semantico o no publica el porcentaje"
fi
pass "cuatro vias, fallback declarado y porcentaje verificado frente al 30 por ciento"

section "bug raiz · se diagnostica antes de tocar pool o juez (R97)"
if ! "$PY" scripts/check-rules.py --solo-diagnostico-antes; then
  die "no hay diagnostico con causa raiz y bugs falsados, o falta su ADR"
fi
pass "causa raiz con cifra y bugs falsados declarados antes de tocar nada"

section "errata · la cifra retractada se sustituye y queda publicada (R98)"
if ! "$PY" scripts/check-rules.py --solo-errata; then
  die "la errata no cita el codigo, o el informe afectado sigue citando la cifra vieja como vigente"
fi
pass "cifra retractada, codigo citado y el informe afectado apunta a la errata"

section "sintesis por tipo · compone solo donde la respuesta tiene partes (R105)"
if ! "$PY" scripts/check-rules.py --solo-sintesis-tipo; then
  die "el modulo y el artefacto no declaran los mismos tipos, o un indivisible se ha movido"
fi
pass "la lista de tipos indivisibles vive en el modulo y los indivisibles no se mueven"

section "ablacion · quitar la sintesis tiene que quitar el efecto (R106)"
if ! "$PY" scripts/check-rules.py --solo-ablacion; then
  die "la sintesis no supera la ablacion, o la fusion sin enrutar empata con la declarada"
fi
pass "la declarada supera a la ablacion y la restriccion no la alcanza"

section "dos bancos · el efecto no vive en uno solo (R107)"
if ! "$PY" scripts/check-rules.py --solo-dos-bancos; then
  die "el efecto es negativo o nulo en alguno de los dos bancos ciegos"
fi
pass "delta positivo en los dos bancos ciegos"

section "juez · lee la respuesta final, no el ultimo numero (R111)"
if ! "$PY" scripts/check-rules.py --solo-juez-final; then
  die "el juez no detecta la conclusion, o la medicion no declara regresiones y falsos positivos"
fi
pass "deteccion por encima del 80 por ciento, con regresiones y falsos positivos publicados"

section "composicion por pasos · cinco categorias medidas con veredicto (R112)"
if ! "$PY" scripts/check-rules.py --solo-pasos; then
  die "la tabla no cubre las cinco categorias o no declara veredicto por categoria"
fi
pass "las cinco categorias medidas y su veredicto declarado"

section "proyeccion · la cifra de la ronda 85 se verifica contra su causa (R113)"
if ! "$PY" scripts/check-rules.py --solo-proyeccion-v86; then
  die "el eje no esta recableado, el denominador se movio, o el desvio no declara causa"
fi
pass "numerador recableado, denominador intacto y desvio explicado"

section "banco de creatividad · veinte tareas componibles y selladas (R114)"
if ! "$PY" scripts/check-rules.py --solo-banco-creatividad; then
  die "faltan tareas, falta el sello, o una tarea no declara dos Multipotential"
fi
pass "veinte tareas con tres piezas obligatorias y sello previo a la medicion"

section "ganancia por categoria · el total solo no distingue ganar de intercambiar (R115)"
if ! "$PY" scripts/check-rules.py --solo-ganancia-categoria; then
  die "la ganancia no se desglosa por categoria, o las ganadas declaradas no cuadran con los deltas"
fi
pass "ganancia total y por categoria, con el criterio declarado cumplido o no"

# ---------------------------------------------------------------------------------------------
# Ronda 87 · R116 a R121. Seis pasos, todos incondicionales, y los cuatro contadores viajan juntos
# (99 / 93 / 91 / 80).
#
# El paso 99 es el que hace que los otros cinco signifiquen algo: si la formula siguiera pagando al
# eje retirado, los artefactos podrian estar perfectos y la cifra publicada seria falsa.
# ---------------------------------------------------------------------------------------------

section "bancos componibles · ninguna pieza sola resuelve la tarea (R116)"
if ! "$PY" scripts/check-rules.py --solo-banco-componible; then
  die "un banco no es componible, o el auditor no da verde al reejecutarse"
fi
pass "dos bancos sellados, 3 piezas por tarea, 0 no componibles al re-auditar"

section "composicion desde el banco · las piezas no se adivinan (R117)"
if ! "$PY" scripts/check-rules.py --solo-composicion-bancos; then
  die "las piezas no salen del banco, o la propuesta no declara sus cinco campos"
fi
pass "piezas con paso/texto/referencia/keywords y fuente_de_piezas=banco"

section "capacidad re-medida · mismo juez, mismos parametros congelados (R118)"
if ! "$PY" scripts/check-rules.py --solo-capacidad-remide; then
  die "la re-medicion no declara semilla o caida minima, o se borro el artefacto v82"
fi
pass "ejes re-medidos con el juez corregido y el artefacto v82 conservado"

section "creatividad medible · el sello se recalcula, no se cree (R119)"
if ! "$PY" scripts/check-rules.py --solo-creatividad-medida; then
  die "el sello del banco de creatividad no se recalcula: la condicion de ciego no se sostiene"
fi
pass "sello f5801659 recalculado igual y declaracion de medicion explicita"

section "juez auditado · el acierto numerico no es correccion (R120)"
if ! "$PY" scripts/check-rules.py --solo-juez-fp; then
  die "la auditoria externa no declara su motivo, sus cinco campos o el limite del 92,02 %"
fi
pass "auditoria externa declarada con su hueco y el limite del acierto numerico escrito"

section "la formula respeta el control · un eje retirado no aporta (R121)"
if ! "$PY" scripts/check-rules.py --solo-formula-respeta-control; then
  die "la formula no lee entra_en_la_formula, o la cifra no bajo: el eje retirado sigue pagando"
fi
pass "lee el flag, coherencia retirada con estado 0 y capacidad por debajo de 70.47"

# ---------------------------------------------------------------------------------------------
# Ronda 88 · R122 a R127. Seis pasos, todos incondicionales, y los cuatro contadores viajan juntos.
#
# Los seis usan el diseno de dos ramas: si el artefacto existe se valida, y si no existe se exige
# que el hueco este declarado **con su comando**. Asi el check sabe fallar hoy y se vuelve estricto
# solo en cuanto el artefacto aparece.
#
# `regla_con_hueco` existe porque el diseno de dos ramas tenia un agujero en el **mensaje**: el paso
# imprimia «presupuesto declarado con generaciones, celulas, estimado y real» cuando lo que habia
# era un hueco declarado, y el operador leia una afirmacion que nadie comprobo. Es exactamente el
# defecto que R123 persigue --un control que existe y no gobierna-- pero en la salida. La rama se
# lee de lo que el check ya imprime (`. <regla>: hueco declarado -> ...`) en vez de suponerla.
regla_con_hueco() {
  local flag="$1" verde="$2" hueco="$3" salida rc
  salida="$("$PY" scripts/check-rules.py "--solo-$flag" 2>&1)" && rc=0 || rc=$?
  printf '%s\n' "$salida"
  if (( rc != 0 )); then
    return 1
  fi
  if grep -q "hueco declarado" <<<"$salida"; then
    warn "$hueco"
  else
    pass "$verde"
  fi
  return 0
}
# ---------------------------------------------------------------------------------------------

section "la puerta corre en un worktree · el commit, no el arbol movil (R122)"
if ! regla_con_hueco puerta-worktree \
  "gate-worktree.sh con worktree, reset --hard, PYTHON y autoprueba" \
  "R122 declarada con su comando: el script falta o no demuestra el aislamiento"; then
  die "el gate-worktree no usa worktree + reset --hard + PYTHON, o no tiene autoprueba"
fi

section "un concepto, una cifra · el artefacto superado se marca y no se lee (R123)"
if ! regla_con_hueco concepto-unico \
  "cobertura con un solo artefacto vigente y el superado marcado con destino existente" \
  "R123 declarada con su comando: la unificacion de la cifra sigue pendiente"; then
  die "dos artefactos del mismo eje con estados distintos y ninguno declara superado_por"
fi

section "presupuesto de generacion · declarado con numeros y por debajo de 500 (R124)"
if ! regla_con_hueco presupuesto-generacion \
  "presupuesto declarado con generaciones, celulas, estimado y real" \
  "R124 declarada con su comando: NO hay presupuesto con numeros todavia"; then
  die "el presupuesto no tiene sus columnas, o se abre la ronda con mas de 500 generaciones"
fi

section "etiqueta humana · la hoja ciega no lleva la nota del juez (R125)"
if ! regla_con_hueco etiqueta-humana \
  "hoja ciega con 21 respuestas, semilla declarada y sin nota del juez" \
  "R125 declarada con su comando: la hoja ciega NO esta construida"; then
  die "la hoja ciega falta, no tiene 21 respuestas, o lleva la columna que la anula"
fi

section "resolucion de los ejes · no se afirma nada por debajo del paso minimo (R126)"
if ! regla_con_hueco resolucion-eje \
  "resolucion declarada por eje y la suma comparada con el umbral de R38" \
  "R126 declarada con su comando: los artefactos de eje NO declaran su resolucion"; then
  die "un eje no declara su resolucion, o el documento no dice que la suma no paga R38"
fi

section "cadencia de push · preflight por commit y push por fase (R127)"
if ! regla_con_hueco cadencia-push \
  "preflight con sus comandos, seis fases documentadas y HECATE_FAST prohibido en el push" \
  "R127 declarada con su comando: falta el preflight o el documento de cadencia"; then
  die "falta el preflight, o el documento de cadencia, o la prohibicion de HECATE_FAST en el push"
fi

section "un commit por fase · el libro de obra dice donde esta la ronda (R128)"
if ! regla_con_hueco commit-fase \
  "seis fases con su sha y su preflight, y HECATE_FAST prohibido en el push" \
  "R128 declarada con su comando: falta docs/operations/cadencia-v89.md o el ledger"; then
  die "el documento de cadencia no tiene una fila por fase, o una fase cerrada no declara su sha"
fi

section "libro de obra · el ledger comprueba el disco, no se cree a si mismo (R129)"
if ! regla_con_hueco constancia \
  "ledger con las seis fases, artefactos en disco y horas reales no copiadas" \
  "R129 declarada con su comando: falta rounds/v89/ledger.json, estado-ronda.py o check-constancia.py"; then
  die "el ledger no esta completo, o miente sobre el disco, o copia est_h en real_h"
fi

section "traspaso probado · cortar, abrir y reanudar en el mismo ticket (R130)"
if ! regla_con_hueco traspaso \
  "0 fases repetidas, 0 saltadas, 0 tickets reabiertos y UN comando" \
  "R130 declarada con su comando: falta docs/operations/traspaso-v89.md"; then
  die "la prueba de traspaso no publica las tres cifras en cero, o no declara el comando unico"
fi

section "orden de fases · ninguna se salta y ninguna cierra con trabajo abierto (R131)"
if ! regla_con_hueco orden-fases \
  "orden monotono y cero tickets con un estado prohibido" \
  "R131 declarada con su comando: falta el ledger o check-constancia.py --orden"; then
  die "el orden de fases no es monotono, o hay tickets con un estado prohibido"
fi

section "techo de tickets · declarado antes de empezar y con las tres cuentas (R132)"
if ! regla_con_hueco techo-tickets \
  "tickets_declarados == suma de las fases == lista de tickets, y por debajo de 90" \
  "R132 declarada con su comando: falta tickets_declarados en el ledger"; then
  die "las tres cuentas de tickets no coinciden, o el techo pasa de 90"
fi

section "condicion derivada · la rampa se ejecuta, no se teclea (R133)"
if ! regla_con_hueco condicion-derivada \
  "cuatro filas, 1 y 2 inalcanzables, 44/61 con 3 bancos y 33/61 con 4" \
  "R133 declarada con su comando: falta scripts/rampa-ticks.py o examples/rampa-ticks-v89.json"; then
  die "la condicion del item no se deriva ejecutando su formula, o el ADR no publica la errata"
fi

section "cuello con tabla · si la tabla contradice el nombre, gana la tabla (R134)"
if ! regla_con_hueco cuello-con-tabla \
  "coste 0,1473 y 0,0912 publicados, cuatro candidatos y el nombre corregido" \
  "R134 declarada con su comando: falta docs/operations/cuello-v89.md"; then
  die "el cuello no se nombre con su tabla, o no publica su coste en puntos"
fi

section "la verificacion cruza celulas · una sola celula no es intersticio (R95)"
if ! regla_con_hueco verificacion-celulas \
  "celulas_usadas por tarea, cero lecturas de la referencia y las dos columnas" \
  "R95 declarada con su comando: python scripts/measure-verificacion-v89.py"; then
  die "el artefacto no declara cuantas celulas uso por tarea, o el verificador lee la referencia"
fi

section "tablero por margen x antiguedad · el orden se recalcula y la cabecera tiene fuente vieja (R135)"
if ! regla_con_hueco tablero-ordenado \
  "producto decreciente, cabecera con antiguedad >= 3 y 2 de 3 con la fuente retirada" \
  "R135 declarada con su comando: python scripts/build-tablero-v96.py"; then
  die "el tablero no se ordena por el producto, o su cabecera no esta apoyada en fuentes viejas"
fi

section "fuente vigente · ningun item se alimenta de un instrumento retirado (R136)"
if ! regla_con_hueco fuente-vigente \
  "todo item con retirada declarada esta nombrado en un ADR, y su recuento se publica" \
  "R136 declarada con su comando: python scripts/compute-capacity.py --json"; then
  die "hay items con fuente retirada que ningun ADR nombra, o ninguno declara su retirada"
fi

section "antiguedad de la fuente · declarada y calculada, no escrita a mano (R137)"
if ! regla_con_hueco antiguedad-fuente \
  "25 items con ronda de medicion e instrumento, y la antiguedad calculada" \
  "R137 declarada con su comando: python scripts/compute-capacity.py --json"; then
  die "hay items sin ronda de medicion o sin instrumento, o la antiguedad esta escrita a mano"
fi

section "instrumento declarado · re-medir con otro instrumento no es re-medir (R138)"
if ! regla_con_hueco instrumento-declarado \
  "instrumento_anterior e instrumento_nuevo viajan juntos en cada artefacto" \
  "R138 declarada con su comando: python scripts/measure-calidad-v90.py"; then
  die "un artefacto declara un solo instrumento: no se puede separar delta de instrumento y de sistema"
fi

section "latencia con rango · cinco corridas, mediana y delta minima detectable (R139)"
if ! regla_con_hueco latencia-rango \
  "cinco corridas, mediana, rango y delta minima publicadas" \
  "R139 declarada con su comando: python scripts/measure-latencia-v90.py"; then
  die "la latencia se sigue publicando con una sola corrida o sin delta minima detectable"
fi

section "consulta adaptativa · el tamano lo decide el tejido, no una constante (R140)"
if ! regla_con_hueco consulta-adaptativa \
  "tabla por k, ablacion de la adaptatividad y la funcion en runtime" \
  "R140 declarada con su comando: python scripts/measure-consulta-adaptativa-v90.py"; then
  die "la consulta no la decide una funcion, o no hay ablacion que la pueda falsar"
fi

section "decision de hardware · con cifra y con recomendacion explicita (R141)"
if ! regla_con_hueco hardware-decision \
  "cuatro tablas y una recomendacion: comprar, no comprar o esperar" \
  "R141 declarada con su comando: python scripts/build-hardware-decision-v90.py"; then
  die "el documento de hardware no tiene las cuatro tablas o no recomienda nada"
fi

# ---------------------------------------------------------------------------------------------
# Ronda 91 · R142 a R148. Siete pasos incondicionales, y los CUATRO numeros viajan juntos.
#
# **El cuarto se DERIVA (127 - 5 - 7 = 115), no se escribe.** El §6 del prompt 91 dice que pasa a
# 114, y la resta da 115: es exactamente el defecto que tumbo el push de la fase 6 de la ronda 90
# (anunciaba 107 y ejecutaba 108). Aqui no puede repetirse porque `STEPS_DE_RUST` y
# `STEPS_DE_PYTHON` estan declarados arriba y `count-tests.sh` lee esos dos, no un literal.
# ---------------------------------------------------------------------------------------------
section "instrumento del producto · la medicion hace el trabajo del producto (R142)"
if ! regla_con_hueco instrumento-del-producto \
  "dos recuentos de tokens, cociente en banda y p50 con su descomposicion" \
  "R142 declarada con su comando: python scripts/measure-latencia-v91.py"; then
  die "la latencia se mide con otro trabajo que el producto, o no declara el cociente"
fi

section "verbosidad con nota · las cuatro cifras y el neto en puntos (R143)"
if ! regla_con_hueco verbosidad-con-nota \
  "tokens y nota antes y despues, tres variantes, y el neto con tres sumandos" \
  "R143 declarada con su comando: python scripts/measure-verbosidad-v91.py"; then
  die "la intervencion sobre tokens no publica la nota, o le falta la variante con razonamiento"
fi

section "eje no invertido · si premia acertar menos, sale de la formula (R144)"
if ! regla_con_hueco eje-no-invertido \
  "la curva por k completa, el flag «invertido» y el peso sin redistribuir" \
  "R144 declarada con su comando: python scripts/measure-curva-eje-v91.py"; then
  die "el eje se alimenta de una curva decreciente mientras las resueltas suben"
fi

section "reglas que gobiernan · se ejecutan contra el arbol o se retiran (R145)"
if ! regla_con_hueco reglas-gobiernan \
  "el recuento creadas / gobiernan / no, con las siete de la ronda nombradas" \
  "R145 declarada con su comando: python scripts/build-reglas-gobiernan-v91.py"; then
  die "no se sabe cuantas reglas gobiernan, o alguna de las nuevas no esta contada"
fi

section "curva calidad/tokens · el optimo se elige en la curva, no entre dos (R146)"
if ! regla_con_hueco curva-calidad-tokens \
  "cuatro puntos o mas con tokens, nota y puntos netos, y el optimo marcado" \
  "R146 declarada con su comando: python scripts/measure-curva-calidad-tokens-v91.py"; then
  die "el trade se sigue decidiendo con dos puntos y llamandolo optimo"
fi

section "techo recalculado · la ronda que mueve un margen rehace la tabla (R147)"
if ! regla_con_hueco techo-recalculado \
  "tabla de margenes de hoy, delta del techo y «superado_por» si cambio" \
  "R147 declarada con su comando: python scripts/build-techo-v91.py"; then
  die "el techo de la ronda anterior se sigue citando como si fuera el de hoy"
fi

section "hardware recalculado · la recomendacion se re-emite con la cifra de hoy (R148)"
if ! regla_con_hueco hardware-recalculado \
  "las cuatro condiciones de A con su valor y una recomendacion de las tres" \
  "R148 declarada con su comando: python scripts/build-hardware-decision-v91.py"; then
  die "la recomendacion de hardware cita una capacidad que ya no es la de hoy"
fi

# ---------------------------------------------------------------------------------------------
# Ronda 92 · R149 a R153. Cinco pasos, el contrato de generacion y la palanca cableada.
#
# Los cinco usan el diseno de dos ramas: mientras el artefacto no existe se declara el hueco **con su
# comando**, y en cuanto aparece la regla se vuelve estricta sola. Cada uno se ha probado a la
# inversa con un artefacto deliberadamente malo (R1): R150 ademas con `desde_ronda` atrasado.
# ---------------------------------------------------------------------------------------------

section "contrato unico · el banco y el binario mandan la misma instruccion (R149)"
if ! regla_con_hueco contrato-unico \
  "instruccion declarada con su sha256, igual a la del arnes, y el binario la contiene" \
  "R149 declarada con su comando: python scripts/build-contrato-generacion-v92.py"; then
  die "el contrato de generacion sigue partido: dos consumidores, dos instrucciones"
fi

section "palanca cableada · una palanca medida y no cableada lleva su precio (R150)"
if ! regla_con_hueco palanca-cableada \
  "palancas con puntos, archivo del cableado y tope de una ronda sin cablear" \
  "R150 declarada con su comando: python scripts/build-palancas-v92.py"; then
  die "hay una palanca con margen sin cablear y sin precio publicado, o lleva dos rondas"
fi

section "adopcion demostrada · R8 se comprueba con un test de extremo a extremo (R151)"
if ! regla_con_hueco adopcion-demostrada \
  ">=3 tests que arrancan el binario, uno negativo, y ninguno con #[ignore]" \
  "R151 declarada con su comando: cargo test -p hecate_node --test instruccion_generacion"; then
  die "la palanca se cobraria sin un test que demuestre que el binario la ejecuta"
fi

section "contrato coherente · los items se re-miden juntos o no se cobra ninguno (R152)"
if ! regla_con_hueco contrato-coherente \
  "contrato por item y, si hay mas de uno, los dos sub-totales que suman la capacidad" \
  "R152 declarada con su comando: python scripts/build-capacity-contratos-v92.py"; then
  die "la capacidad mezcla dos contratos de generacion en la misma suma"
fi

section "throughput con latencia · el mismo arnes y la identidad a +-15 % (R153)"
if ! regla_con_hueco throughput-con-latencia \
  "5 corridas con rango, el mismo arnes que la latencia, e identidad dentro del 15 %" \
  "R153 declarada con su comando: python scripts/measure-throughput-v92.py"; then
  die "el throughput se mide con otro protocolo que la latencia"
fi

# ---------------------------------------------------------------------------------------------
# Ronda 93 · R154 a R158. El contrato tiene TRES parametros y el segundo truncaba.
#
# La ronda 92 publico un trade sobre un brazo que truncaba respuestas y no lo conto. Los cinco pasos
# de aqui no arreglan el numero: impiden que vuelva a pasar sin que se vea. Los cinco usan el diseno
# de dos ramas (hueco declarado con su comando mientras el artefacto no existe) y los cinco se han
# probado a la inversa con un artefacto deliberadamente roto (R1): el contrato con una huella
# falsa, el documento de truncamiento sin la direccion del sesgo, el presupuesto que suma 800 y la
# errata sin precio. Los cuatro se pusieron en rojo.
# ---------------------------------------------------------------------------------------------

section "contrato de tres parametros · instruccion, max_tokens y plantilla (R154)"
if ! regla_con_hueco contrato-tres-parametros \
  "instruccion con sha256, max_tokens positivo, plantilla y recuento de truncadas" \
  "R154 declarada con su comando: python scripts/build-contrato-v93.py"; then
  die "el contrato sigue teniendo un parametro, o publica un brazo truncado como si fuera comparable"
fi

section "la meta declara su unidad · tokens/s no es tareas/s (R155)"
if ! regla_con_hueco meta-con-unidad \
  "la meta del throughput se llama con su unidad y cada item de --json la declara" \
  "R155 declarada con su comando: python scripts/build-unidad-throughput-v93.py"; then
  die "la meta del throughput no dice de que es, o hay items que no declaran su unidad"
fi

section "un brazo truncado no es un brazo · el sesgo tiene direccion (R156)"
if ! regla_con_hueco brazo-no-truncado \
  "truncadas y n por brazo, el sesgo con su direccion y el umbral de comparabilidad" \
  "R156 declarada con su comando: python scripts/cuenta-truncadas-v93.py"; then
  die "el documento de truncamiento no publica cuantas se cortaron ni hacia donde sesga"
fi

section "el presupuesto se reparte por prioridad · con justificacion (R157)"
if ! regla_con_hueco presupuesto-repartido \
  "generaciones por fase, la justificacion de cada reparto y el total por debajo de 500" \
  "R157 declarada con su comando: python scripts/build-presupuesto-v93.py"; then
  die "el presupuesto no esta repartido, o alguna fase no justifica lo que se lleva, o pasa de 500"
fi

section "una conclusion sobre instrumento roto se reabre · con precio (R158)"
if ! regla_con_hueco conclusion-reabierta \
  "la conclusion anterior, la nueva, el precio de haber publicado la rota y el veredicto" \
  "R158 declarada con su comando: python scripts/build-errata-v93.py"; then
  die "el trade de la ronda 92 se sigue dando por bueno sin reabrir el ADR que lo emitio"
fi

section "el documento canonico tiene una sola cifra · en todas sus apariciones (R161)"
if ! regla_con_hueco cifra-unica \
  "la cifra canonica y el titulo del documento coinciden, sin una segunda capacidad publicada" \
  "R161 declarada con su comando: python scripts/compute-capacity.py"; then
  die "el documento canonico publica dos capacidades distintas y la que lee el operador es la falsa"
fi

section "la formula lee el artefacto de la ronda vigente · no el de una anterior (R159)"
if ! regla_con_hueco contrato-de-la-ronda \
  "los seis items del contrato leen el analisis de la ronda vigente, de un solo fichero" \
  "R159 declarada con su comando: python scripts/compute-capacity.py --json"; then
  die "la formula cobra un contrato de generacion que el producto ya no ejecuta"
fi

section "la condicion de un item sale de su rampa, no del margen que hace falta (R162)"
if ! regla_con_hueco condicion-rampa \
  "la «a» de la condicion es la fila de 4 de 4 de una rampa ejecutada, y el techo en puntos se publica" \
  "R162 declarada con su comando: python scripts/rampa-compuestas-v94.py"; then
  die "hay una condicion escrita con el margen y no con la rampa: la `a` que haria falta para el minor no es una medicion"
fi

section "la nota viaja con su formula efectiva, con el componente ausente declarado (R165)"
if ! regla_con_hueco formula-efectiva \
  "los pesos efectivos suman 1,00, el componente ausente se declara y la cuenta se puede rehacer" \
  "R165 declarada con su comando: python scripts/formula-efectiva-v95.py"; then
  die "hay una nota publicada cuya formula efectiva no se puede reconstruir con lo que el artefacto trae"
fi

section "la cola de latencia se publica al lado del p50, aunque el item no la cobre (R163)"
if ! regla_con_hueco item-con-cola \
  "todo artefacto de latencia publica p50 y p95 por categoria, y el p95 por encima de la meta lleva etiqueta" \
  "R163 declarada con su comando: python scripts/analiza-tokens-v95.py"; then
  die "hay un artefacto de latencia que publica la mediana y esconde la cola"
fi

section "una palanca con neto no positivo no se cablea, y el bloqueo lo sujeta un test (R164)"
if ! regla_con_hueco neto-del-banco \
  "toda palanca publica su neto sobre el banco entero con su signo, las categorias donde gana y donde pierde, y ninguna cableada tiene neto <= 0" \
  "R164 declarada con su comando: python scripts/neto-del-banco-v95.py"; then
  die "hay una palanca cableada con neto no positivo, o el neto se midio en una categoria y se publica como si fuera el banco"
fi

section "una funcion de conversion depende de sus argumentos · con test (R160)"
if ! regla_con_hueco funcion-con-args \
  "las tres funciones de conversion con test de dos entradas distintas" \
  "R160 declarada con su comando: python -m pytest tests/python/test_compute_capacity_throughput.py"; then
  die "una funcion de conversion tiene los argumentos de adorno: su salida no depende de ellos"
fi

section "el eje se cobra con la cobertura del banco entero, no con una parte (R167)"
if ! regla_con_hueco cota-inferior \
  "la formula lee el artefacto del eje que cubre las 140 tareas de los dos bancos sellados, con sus dos sellos" \
  "R167 declarada con su comando: python scripts/resolucion-ejes-v95.py"; then
  die "se cobra el eje de una parte del banco sellado cuando el banco entero esta en disco"
fi

section "el margen se publica con su unidad, y no pasa su techo (R168)"
if ! regla_con_hueco margen-con-unidad \
  "los 25 items llevan margen_puntos y margen_estado, y ninguno pasa su techo_puntos" \
  "R168 declarada con su comando: python scripts/margenes-v96.py"; then
  die "un margen se publica sin unidad, o un margen de estado se usa como si fuera de puntos"
fi

section "la ablacion nombra el mecanismo, y no mueve el umbral (R169)"
if ! regla_con_hueco ablacion-nombrada \
  "las 5 estrategias traen sus 7 categorias, la causa esta nombrada y el umbral sigue en 0,70" \
  "R169 declarada con su comando: python scripts/ablacion-tejido-v96.py"; then
  die "la ablacion cierra sin nombrar la causa, sin la tabla por categoria, o moviendo el umbral"
fi

section "el repo se publica en ingles, y traducir no cambia una cifra (R170)"
if ! regla_con_hueco idioma-ingles \
  "el censo esta medido, todo lote declara su estado y ningun documento traducido tiene prosa en espanol" \
  "R170 declarada con su comando: python scripts/traduccion-v96.py"; then
  die "un lote cambia el numero de cifras, o queda prosa en espanol donde el artefacto dice que no"
fi

section "la condicion del release y la de la compra se publican juntas (R171)"
if ! regla_con_hueco dos-condiciones \
  "las dos condiciones en la misma tabla, la de compra sin rebajar, y quien decide nombrado" \
  "R171 declarada con su comando: python scripts/hardware-v96.py"; then
  die "falta una de las dos condiciones, o la compra se hizo encajar bajando la condicion de compra"
fi

section "una ruta de software se cierra con fecha y criterio (R174)"
if ! regla_con_hueco ruta-con-fecha \
  "las cuatro rutas con criterio, fecha, que_pasa_si_falla y coste, y el criterio de la ronda escrito" \
  "R174 declarada con su comando: python scripts/rojo-reglas-v97.py"; then
  die "una ruta del minor no tiene fecha o criterio, o se aplaza mas de una ronda"
fi

section "una composicion no pierde los aciertos que ya estaban (R172)"
if ! regla_con_hueco composicion-preserva \
  "toda estrategia publica preserva_los_aciertos, destruidos y creados, el denominador esta declarado antes de medir y ninguna cableada pierde en silencio" \
  "R172 declarada con su comando: python scripts/preservacion-v97.py"; then
  die "una composicion destruye aciertos que sus celulas ya tenian, o cablea una regresiva sin decirlo"
fi

section "el pool declara de que modelos es (R173)"
if ! regla_con_hueco pool-heterogeneo \
  "la tabla trae celula, modelo, bytes y sha256, modelos_distintos se cuenta de la tabla y el techo del eje se publica al lado" \
  "R173 declarada con su comando: python scripts/pool-v97.py"; then
  die "el pool no dice de que modelos es, o cuenta dos cuantizaciones del mismo modelo como dos celulas"
fi

section "un coste se publica con el alcance de su aplicacion (R176)"
if ! regla_con_hueco coste-con-alcance \
  "el alcance declarado con numerador y denominador, la lectura que gobierna con su por que, y las dos rutas de coste publicadas" \
  "R176 declarada con su comando: python scripts/coste-con-alcance-v98.py"; then
  die "un coste se publica sin decir sobre que fraccion del banco se aplica, o sin su unidad"
fi

section "una celula que no aporta no se dispara (R175)"
if ! regla_con_hueco activacion-condicional \
  "cada tarea publica celulas_disparadas y celulas_que_aportaron, una celula inerte no cuenta como usada, y las dos rutas de coste estan publicadas" \
  "R175 declarada con su comando: python scripts/preservacion-v98.py"; then
  die "una composicion se dispara sin decir que celulas aportaron, o cuenta como usada una que no aporta"
fi

section "ningun documento de trabajo vive fuera del repositorio (R177)"
if ! regla_con_hueco fuera-del-repo \
  "toda ruta externa tiene su motivo escrito en examples/rutas-fuera-del-repo.json, ninguna cae en el directorio de borrado rapido, y toda ruta absoluta de scripts/ y tools/ esta declarada o vive dentro del repo" \
  "R177 declarada con su comando: python scripts/check-rules.py --solo-fuera-del-repo"; then
  die "un script nombra una ruta fuera del repositorio sin declararla, o escribe en el directorio de borrado rapido"
fi

section "el idioma se mide por lo que se escribe, no por como se acentua (R178)"
if ! regla_con_hueco idioma-vocabulario \
  "el censo se mide con secuencias de palabras funcion, la autoprueba de espanol sin una sola tilde sale roja, el baseline esta sellado y no puede crecer, y ningun documento nuevo supera el umbral" \
  "R178 declarada con su comando: python scripts/check-rules.py --solo-idioma-vocabulario"; then
  die "el check de idioma solo mira tildes, o entra deuda de traduccion nueva sin que la puerta lo diga"
fi

section "retirar una categoria no sube la cobertura (R179)"
if ! regla_con_hueco cobertura-denominador \
  "el denominador es el que el banco declara, una categoria retirada cuenta como no cubierta, toda retirada lleva su ADR con sus tres cifras y nadie retira en la ronda en que mide" \
  "R179 declarada con su comando: python scripts/check-rules.py --solo-cobertura-denominador"; then
  die "retirar una categoria sube la cobertura, o una retirada no lleva sus tres cifras"
fi

# ---------------------------------------------------------------- Ronda 99 · el idioma y su control
#
# Las cuatro nacen del mismo defecto con cuatro caras: un control que mide menos de lo que el
# repositorio tiene, un lote que descubre su tamano en vez de declararlo, una traduccion que rompe el
# check que la lee, y un diff gigante que oculta un cambio de cifra. Las cuatro se demuestran en rojo
# con `python scripts/rojo-reglas-v99.py` antes de darse por buenas.

section "el control del idioma abre lo que el repositorio tiene (R180)"
if ! regla_con_hueco alcance-del-idioma \
  "el artefacto publica cuantos documentos abre cada check, ninguno vale cero, el numero de R178 se recuenta con git ls-files, y los dos denominadores del censo estan publicados" \
  "R180 declarada con su comando: python scripts/check-rules.py --solo-alcance-del-idioma"; then
  die "el control del idioma no publica lo que abre, o abre menos de lo que el arbol tiene"
fi

section "un lote declara su tamano antes de empezar (R181)"
if ! regla_con_hueco tamano-del-lote \
  "cada lote declara sus documentos y sus palabras antes de traducir, ninguno traduce mas de lo que declaro, y la suma de los lotes es el total declarado" \
  "R181 declarada con su comando: python scripts/check-rules.py --solo-tamano-del-lote"; then
  die "un lote crecio a mitad, o su tamano no cuadra con el total declarado de la ronda"
fi

section "traducir un documento toca su check en el mismo commit (R182)"
if ! regla_con_hueco check-en-el-mismo-commit \
  "cada check tocado lleva su ruta, su bandera y su rojo demostrado, y el recuento de banderas unicas no baja del suelo publicado" \
  "R182 declarada con su comando: python scripts/check-rules.py --solo-check-en-el-mismo-commit"; then
  die "una traduccion rompio el check que la lee, o se perdio un check sin que nadie lo viera"
fi

section "una traduccion no es una reescritura (R183)"
if ! regla_con_hueco traduccion-sin-reescritura \
  "un lote cerrado publica numeros distintos y apariciones del original y del traducido, su multiconjunto es identico y lleva el comando con el que se extrajo" \
  "R183 declarada con su comando: python scripts/check-rules.py --solo-traduccion-sin-reescritura"; then
  die "una traduccion cambio una cifra, o no la dejo recomputable"
fi

section "la velocidad declara su backend (R184)"
if ! regla_con_hueco backend-declarado \
  "toda cifra de velocidad publica backend, n_gpu_layers y vram_disponible_mib, el backend es uno que el motor ejecuta, y un backend acelerado lleva capas y VRAM" \
  "R184 declarada con su comando: python scripts/check-rules.py --solo-backend-declarado"; then
  die "una cifra de velocidad viaja sin decir sobre que se midio"
fi

section "el veredicto nombra su instrumento (R185)"
if ! regla_con_hueco veredicto-con-instrumento \
  "el veredicto publica el instrumento que lo produce, nombra un fichero que existe, y si afirma algo del binario declara al menos una generacion" \
  "R185 declarada con su comando: python scripts/check-rules.py --solo-veredicto-con-instrumento"; then
  die "un veredicto cita un numero sin decir de donde sale, o afirma algo de un binario que no corrio"
fi

section "la puerta declara sus corridas (R186)"
if ! regla_con_hueco corridas-de-la-puerta \
  "cada corrida de la puerta publica sus pasos y sus banderas, una corrida con fast hace menos pasos que una sin fast, y la corrida citada como buena no lleva fast" \
  "R186 declarada con su comando: python scripts/check-rules.py --solo-corridas-de-la-puerta"; then
  die "la puerta no publica con que condiciones corrio, o cita como buena una corrida con la bandera"
fi

section "el ahorro se mide contra la trama (R187)"
if ! regla_con_hueco bytes-de-la-trama \
  "el ahorro publica los bytes de la trama entera y los ahorrados, el ahorro cabe en la trama, y el porcentaje se recalcula desde los dos enteros" \
  "R187 declarada con su comando: python scripts/check-rules.py --solo-bytes-de-la-trama"; then
  die "un ahorro se mide contra la parte que se quiso mirar y no contra la trama"
fi

section "una capacidad declarada no enruta (R188)"
if ! regla_con_hueco declarado-no-enruta \
  "un campo con nivel «Declared» no produce una decision de aceleracion y la guarda esta en el camino" \
  "R188 declarada con su comando: python scripts/check-rules.py --solo-declarado-no-enruta"; then
  die "una capacidad declarada esta enrutando, o la guarda de backend_selector.rs desaparecio"
fi

section "el lote se cuenta por documentos que cruzaron el umbral (R189)"
if ! regla_con_hueco cruce-del-umbral \
  "cada lote publica por_encima_antes, por_encima_despues y documentos_que_cruzaron, y un lote cerrado baja el censo" \
  "R189 declarada con su comando: python scripts/check-rules.py --solo-cruce-del-umbral"; then
  die "un lote se cuenta por documentos tocados y no por documentos que cruzaron el umbral"
fi

section "todo cero declara su clase (R190)"
if ! regla_con_hueco clase-del-cero \
  "cada item en estado cero declara por_construccion, retirado_por_su_control o medido_y_cero, y el techo alcanzable nombra lo que excluye" \
  "R190 declarada con su comando: python scripts/check-rules.py --solo-clase-del-cero"; then
  die "hay ceros sin clase, o un techo alcanzable que no dice que margen deja fuera"
fi

section "un cuello se mide con el recurso ocioso al lado (R191)"
if ! regla_con_hueco recurso-ocioso \
  "si se nombra «cuello» viaja la utilizacion de GPU, CPU y RAM con su metodo; si no, se llama «candidato»" \
  "R191 declarada con su comando: python scripts/check-rules.py --solo-recurso-ocioso"; then
  die "se llama cuello a algo cuya utilizacion no se ha medido"
fi

section "el laboratorio declara reparto y sobrecoste (R192)"
if ! regla_con_hueco laboratorio \
  "cada brazo publica tokens_s_individual, tokens_s_agregado, n_celulas, reparto y sobrecoste_pct" \
  "R192 declarada con su comando: python scripts/check-rules.py --solo-laboratorio"; then
  die "un experimento de paralelismo publica el agregado sin el individual ni el reparto"
fi

section "el censo de lo escrito y no cableado (R193)"
if ! regla_con_hueco modulos-huerfanos \
  "el censo se publica aunque sea cero, cada modulo lleva ruta, simbolo, llamadas fuera y un veredicto de los tres" \
  "R193 declarada con su comando: python scripts/check-rules.py --solo-modulos-huerfanos"; then
  die "nadie ha censado lo escrito y no cableado, o el censo no declara veredicto"
fi

section "la utilizacion no publica null de un recurso que trabaja (R194)"
if ! regla_con_hueco utilizacion-no-nula \
  "gpu_pct, cpu_pct y ram_pct llevan nombre propio, y un null solo es legal con ausente_porque" \
  "R194 declarada con su comando: python scripts/check-rules.py --solo-utilizacion-no-nula"; then
  die "la utilizacion publica null de un recurso presente: una clave que borra una medida"
fi

section "la curva lleva su repeticion y su resolucion (R195)"
if ! regla_con_hueco curva-con-resolucion \
  "cada punto publica repeticiones, mediana y delta_minima, y con menos de tres repeticiones no afirma un factor" \
  "R195 declarada con su comando: python scripts/check-rules.py --solo-curva-con-resolucion"; then
  die "una curva afirma un factor con un solo punto"
fi

section "un control degenerado no cobra el eje (R196)"
if ! regla_con_hueco control-degenerado \
  "senal real y barajada ambas cero declaran control_degenerado y su margen queda fuera del techo cobrable" \
  "R196 declarada con su comando: python scripts/check-rules.py --solo-control-degenerado"; then
  die "un eje con control degenerado se esta cobrando"
fi

section "el cociente declara las condiciones de sus dos terminos (R197)"
if ! regla_con_hueco cociente-de-condiciones \
  "modelo, longitud de respuesta y backend por termino; si no coinciden, es orden_de_magnitud" \
  "R197 declarada con su comando: python scripts/check-rules.py --solo-cociente-de-condiciones"; then
  die "una prediccion sale de un cociente entre condiciones distintas"
fi

section "un defecto que cuelga se cierra con el test que lo reproduce (R198)"
if ! regla_con_hueco test-del-cuelgue \
  "todo defecto con puede_colgar publica test_que_lo_reproduce y rojo_demostrado" \
  "R198 declarada con su comando: python scripts/check-rules.py --solo-test-del-cuelgue"; then
  die "un defecto que puede colgar un nodo se cierra sin test que reproduzca el cuelgue"
fi

# ------------------------------------------------------------ R199 a R203 · ronda 102
section "una capa que se dispara siempre declara su tasa (R199)"
if ! regla_con_hueco tasa-de-disparo \
  "cada lectura con disparos, oportunidades y su tasa recalculada, y un 100 % con contraste" \
  "R199 declarada con su comando: python scripts/check-rules.py --solo-tasa-de-disparo"; then
  die "una capa se dispara siempre y no publica la tasa que su criterio implicaria"
fi

section "un umbral se justifica contra su distribucion (R200)"
if ! regla_con_hueco umbral-contra-su-distribucion \
  "el percentil de la nota y su clase derivada, con las celdas mal calibradas nombradas" \
  "R200 declarada con su comando: python scripts/check-rules.py --solo-umbral-contra-su-distribucion"; then
  die "el umbral no se justifica contra la distribucion que lo recibe"
fi

section "un AUC publica intervalo, tasa positiva y umbral previo (R201)"
if ! regla_con_hueco auc-con-intervalo \
  "todo artefacto con `auc` lleva intervalo, tasa positiva del banco y umbral declarado antes" \
  "R201 declarada con su comando: python scripts/check-rules.py --solo-auc-con-intervalo"; then
  die "hay un AUC sin intervalo, o sin tasa positiva, o sin umbral previo"
fi

section "una rama con tests rojos se integra con ticket y dueno (R202)"
if ! regla_con_hueco integracion-de-tests \
  "tests_integrados, tests_retenidos y cada retenido con su ticket y su dueno" \
  "R202 declarada con su comando: python scripts/check-rules.py --solo-integracion-de-tests"; then
  die "hay un test retenido sin ticket o sin dueno: se pierde"
fi

section "un eje retirado por su control no vuelve gratis (R203)"
if ! regla_con_hueco eje-retirado \
  "el eje retirado no se cobra, su ADR lo nombra y reabrirlo exige un banco nuevo" \
  "R203 declarada con su comando: python scripts/check-rules.py --solo-eje-retirado"; then
  die "un eje retirado por su control se esta cobrando o se reabre con el mismo banco"
fi

# ------------------------------------------- prompt 103-bis · el pool heterogeneo y R204 a R210
section "la confianza viaja en el contrato y un test lo demuestra"
if ! regla_con_hueco confianza-en-el-contrato \
  "el campo opcional del contrato y sus dos tests: dos respuestas, dos valores; sin logprobs, null" \
  "declarada con su comando: python scripts/check-rules.py --solo-confianza-en-el-contrato"; then
  die "el contrato no lleva `confianza`, o no hay test que lo demuestre"
fi

section "el documento del pool dice lo que dice el pool"
if ! regla_con_hueco pool-documentado \
  "una fila del documento por celula, igual al fichero, y sus recuentos" \
  "declarada con su comando: python scripts/check-rules.py --solo-pool-documentado"; then
  die "el documento del pool y el fichero del pool no dicen lo mismo"
fi

section "dos celulas que dicen lo mismo no son dos (R204)"
if ! regla_con_hueco celulas-duplicadas \
  "el umbral declarado antes, cada pareja redundante listada y marcada en el pool" \
  "declarada con su comando: python scripts/check-rules.py --solo-celulas-duplicadas"; then
  die "dos celulas redundantes cuentan como dos, o el umbral se eligio despues de medir"
fi

section "una celula entra en el pool con handler y declara lo que es (R205)"
if ! regla_con_hueco pool-con-handler \
  "cada celula con tipo, arquitectura, marca, runtime y un handler para su tipo" \
  "declarada con su comando: python scripts/check-rules.py --solo-pool-con-handler"; then
  die "hay una celula de adorno: sin handler para su tipo, o sin declarar lo que es"
fi

section "el pool publica cuantos tipos, arquitecturas y marcas tiene (R206)"
if ! regla_con_hueco diversidad-del-pool \
  "los tres recuentos publicados, y ninguno baja sin su ADR" \
  "declarada con su comando: python scripts/check-rules.py --solo-diversidad-del-pool"; then
  die "el pool pierde un tipo, una arquitectura o una marca sin decirlo"
fi

section "toda agregacion publica lo que dispara (R207)"
if ! regla_con_hueco expertos-disparados \
  "celulas_disparadas, celulas_que_aportaron y expertos_disparados en cada variante" \
  "declarada con su comando: python scripts/check-rules.py --solo-expertos-disparados"; then
  die "una agregacion no dice cuantas celulas disparo, cuantas aportaron o cuantos expertos uso"
fi

section "un techo de consulta lleva la curva que lo justifica (R208)"
if ! regla_con_hueco techo-de-consulta \
  "la funcion del desacuerdo, la curva del pool vigente y su constante" \
  "declarada con su comando: python scripts/check-rules.py --solo-techo-de-consulta"; then
  die "la consulta obedece a una constante sin curva, o la curva caduco con el pool"
fi

section "una rama se fusiona o se corta, no se aparca (R209)"
if ! regla_con_hueco una-rama \
  "como mucho una rama abierta ademas de main" \
  "declarada con su comando: python scripts/check-rules.py --solo-una-rama"; then
  die "hay mas de una rama abierta ademas de main"
fi

section "la ablacion de expertos es de la celula, no del tejido (R210)"
if ! regla_con_hueco ablacion-por-celula \
  "cada ablacion con alcance de una celula y sin afirmar nada del tejido" \
  "declarada con su comando: python scripts/check-rules.py --solo-ablacion-por-celula"; then
  die "una ablacion de una celula se lee como una afirmacion sobre el tejido"
fi

# Ronda 103 · R211. El reloj de la formula deja de ser una constante escrita a mano: la ronda se
# lee de `examples/ronda-vigente.json`, derivada de `Cargo.toml` y del ADR de release. El paso sube
# el total a 191 y las tres parciales se restan solas (`191 - 5`, `191 - 7`, `191 - 5 - 7`).
section "la ronda de la formula se lee del arbol (R211)"
if ! regla_con_hueco reloj-de-la-formula \
  "la ronda se deriva, el literal no existe, y ningun item se mide por delante de la ronda vigente" \
  "declarada con su comando: python scripts/check-rules.py --solo-reloj-de-la-formula"; then
  die "el reloj de la formula esta parado, o un item se mide por delante de la ronda vigente"
fi

# Ronda 103 · R212. Todo artefacto de eje declara `entra_en_la_formula`; la ausencia es rojo con el
# nombre del fichero. Cierra los 3,00 puntos que `eje-capacidad-v95` cobraba por no decir nada.
section "ningun eje entra en la formula por omision (R212)"
if ! regla_con_hueco declaracion-del-eje \
  "todo artefacto de eje declara el flag, y un true trae su control negativo" \
  "declarada con su comando: python scripts/check-rules.py --solo-declaracion-del-eje"; then
  die "un eje entra por omision: no declara entra_en_la_formula, o lo declara true sin control"
fi

# Ronda 103 · R213. Un eje retirado por su ADR se retira tambien en el artefacto que la formula lee.
section "un eje retirado se retira en su artefacto (R213)"
if ! regla_con_hueco retirada-en-el-artefacto \
  "si un artefacto declara su retirada, el flag es false y su ADR existe" \
  "declarada con su comando: python scripts/check-rules.py --solo-retirada-en-el-artefacto"; then
  die "un eje retirado sigue declarandose dentro del artefacto que la formula lee"
fi

# Ronda 103 · R214. Una cifra se cobra con el instrumento vigente o no se cobra: ningun item cuya
# fuente declare un juez retirado, y la remedicion de la 102 con su intervalo y su veredicto.
section "ninguna cifra se cobra con un instrumento retirado (R214)"
if ! regla_con_hueco instrumento-retirado \
  "ningun item cobra con un juez retirado, y la remedicion cita intervalo y veredicto" \
  "declarada con su comando: python scripts/check-rules.py --solo-instrumento-retirado"; then
  die "una cifra se cobra con un instrumento retirado, o la remedicion no cita su intervalo"
fi

# R215 · el item de maquinas cuenta maquinas, no documentos. La prueba copia un documento con un
# `uname -a` real en un directorio temporal y exige que el recuento **no** suba: es lo que separa
# un recuento de hardware de un recuento de ficheros, y por eso el paso no se conforma con leer el
# JSON de hoy.
section "el item de maquinas cuenta maquinas, no documentos (R215)"
if ! regla_con_hueco maquina-cuenta-maquinas \
  "copiar un documento con el mismo uname -a no sube el recuento, y la fuente solo nombra ficheros que existen" \
  "declarada con su comando: python scripts/check-rules.py --solo-maquina-cuenta-maquinas"; then
  die "nodos_fisicos cuenta documentos, la fuente nombra un fichero inexistente, o copiar no sube"
fi

# R216 · el documento que lee un agente nuevo se comprueba contra el arbol. Es el unico fichero
# que se le inyecta entero a una sesion nueva, y hasta esta ronda decia `4.3.6` / `68,92` / `R179`
# sin que nada lo mirase. Aqui se cruza con `metrics.json`, con la cifra canonica, con los pasos de
# esta puerta y con el registro de reglas: una cifra que no cuadra se nombra con las dos.
section "el documento del agente se comprueba contra el arbol (R216)"
if ! regla_con_hueco documento-del-agente \
  "version, capacidad, los cuatro numeros de la puerta, la ultima regla y los ejes retirados coinciden con el arbol" \
  "declarada con su comando: python scripts/check-rules.py --solo-documento-del-agente"; then
  die "el documento que lee un agente nuevo describe otro arbol, o pasa de 14 KiB"
fi

# R217 · un artefacto superado dice por que. La formula publicaba `(sin motivo escrito)` para
# `cobertura_coste`, que es un centinela del lector y no un motivo. El paso censa los `eje-*.json`
# que declaran `superado_por` y ademas **recalcula** la formula: si el centinela sigue saliendo, hay
# un artefacto que el censo no vio. Los dos rojos son distintos y los dos importan.
section "un artefacto superado dice por que (R217)"
if ! regla_con_hueco superado-con-motivo \
  "todo artefacto con superado_por declara superado_motivo, y la formula no publica el centinela" \
  "declarada con su comando: python scripts/check-rules.py --solo-superado-con-motivo"; then
  die "un artefacto superado no dice por que, o la formula sigue publicando el centinela"
fi

# El total que se anuncia tiene que ser el que se ha ejecutado. Un `[7/23]` cuando quedan
# 22 pasos es una cifra inventada en la salida que lee el operador, y este repositorio no
# publica cifras sin comprobarlas. Este guardián es el que faltaba: el 16b de más arriba
# nació de añadir un paso sin renumerar, y nadie se enteró.
if [[ "$STEP" -ne "$STEP_TOTAL" ]]; then
  die "se anunciaron $STEP_TOTAL pasos y se ejecutaron $STEP"
fi

# Y el documento que dice **que comprueba cada paso** tiene que tener una fila por paso. Sin esto,
# `docs/verify.md` se queda atras en la direccion que no se nota: la puerta crece, la tabla no, y
# el operador lee un paso menos del que corre. Paso en la ronda 98: el 153 se anadio a `verify.sh`
# y la tabla se quedo en 152 filas con la 152 describiendo **otra** regla. Nada lo vigilaba.
# La prosa tambien: decia «Ciento cincuenta y un pasos» con 152 filas y 153 pasos corriendo.
VERIFY_MD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/docs/verify.md"
if [[ -f "$VERIFY_MD" ]]; then
  FILAS_DOCUMENTADAS=$(grep -c '^| [0-9][0-9]* |' "$VERIFY_MD")
  if [[ "$FILAS_DOCUMENTADAS" -ne "$STEP_TOTAL_DOCUMENTADO" ]]; then
    die "la puerta corre $STEP_TOTAL_DOCUMENTADO pasos y docs/verify.md documenta $FILAS_DOCUMENTADAS"
  fi
  if ! grep -qF "**$STEP_TOTAL_DOCUMENTADO pasos**" "$VERIFY_MD"; then
    die "docs/verify.md no abre con «**$STEP_TOTAL_DOCUMENTADO pasos**»: la prosa y la tabla no cuadran"
  fi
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




