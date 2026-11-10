#!/usr/bin/env bash
#
# Genera `examples/metrics.json`: la fuente única de los números que aparecen en la
# documentación.
#
# # Por qué existe
#
# El audit de la fase anterior encontró deriva: el `README` decía `0.6.0` mientras el
# workspace iba por `0.8.0` mientras la documentación declaraba `404 rust, 128 python` cuando ya
# eran otros, y la documentación mostraba `v0.7.0`. Ninguna de esas cifras estaba mal por
# descuido: estaban mal porque **se escribían a mano** en seis lugares distintos.
#
# Este script no decide nada: cuenta. Los números salen de las herramientas que los producen
# (`cargo test --list`, `pytest --collect-only`, el propio `verify.sh`), y se escriben en un
# JSON que después consume la puerta de métricas, que comprueba que la documentación del
# repositorio diga lo mismo.
#
# # Qué cuenta y qué no
#
# Cuenta lo que se puede derivar **sin ejecutar la suite entera**:
#
#   rust_tests           `cargo test --workspace -- --list`, líneas terminadas en `: test`
#   python_tests         `pytest --collect-only -q`, última línea
#   verify_steps         invocaciones de `section "` en `scripts/verify.sh`
#   docs_count           ficheros `.md` versionados bajo `docs/`
#   adr_count            ADR numerados versionados bajo `docs/adr/`
#   control_plane_crates crates con `Cargo.toml` bajo `crates/core/`
#   version              `[workspace.package] version` de `Cargo.toml`
#
# **No** cuenta la cobertura: medirla exige ejecutar pytest con `--cov`, tarda un minuto y
# cambia con cada test que se añade. Una cifra que no se puede re-derivar en el mismo paso
# que las demás es una cifra que vuelve a derivar, así que la cobertura se queda fuera de la
# banda de métricas y sigue viviendo en `just check`, donde se mide de verdad.
#
# # Uso
#
#   bash scripts/count-tests.sh          # escribe examples/metrics.json
#   just metrics                         # lo mismo, con el intérprete del venv
#
# Código de salida: 0 si escribió el JSON, 1 si falta una herramienta o una cifra no se pudo
# obtener (nunca escribe un cero por defecto: un cero silencioso es peor que un fallo).

set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

OUT="examples/metrics.json"

die() {
    printf 'x %s\n' "$*" >&2
    exit 1
}

# --- deteccion del interprete ------------------------------------------------
#
# # Por que esto existe, y que NO puede hacer
#
# En este equipo, `where bash` desde PowerShell devuelve
# `%LOCALAPPDATA%\Microsoft\WindowsApps\bash.exe`, que es el **stub de WSL**. Ese stub no es un
# interprete: imprime «Subsistema de Windows para Linux no tiene distribuciones instaladas», **sale
# con codigo 1** y **nunca lee el script**. Comprobado:
#
#     $ bash prueba.sh          -> el mensaje del stub, exit 1
#     $ bash prueba.sh          -> jamas se ejecuta la primera linea de prueba.sh
#
# De ahi la conclusion incomoda que este comentario deja escrita: **ninguna comprobacion dentro de
# este fichero puede mejorar el mensaje del caso PowerShell**, porque en ese caso el fichero no se
# abre. Lo que si se puede hacer, y se hace:
#
#   1. Aqui: negarse a correr en un entorno donde las cifras saldrian mal (WSL con el venv de
#      Windows, que es la combinacion que produce recuentos silenciosamente incorrectos).
#   2. En `scripts/count-tests.ps1`: un envoltorio que localiza el bash de Git y delega en este
#      fichero, para que la invocacion correcta desde PowerShell sea comoda.
#   3. En `scripts/check_metrics.py`: cuando detecta cifras obsoletas, nombra esta causa y da la
#      receta. Es donde el usuario ve el sintoma, y ese codigo si corre.
entorno_de_shell() {
    local sistema
    sistema="$(uname -s 2>/dev/null || printf 'desconocido')"
    case "$sistema" in
        MINGW* | MSYS* | CYGWIN*)
            printf 'git-bash'
            ;;
        Linux*)
            if grep -qi microsoft /proc/version 2>/dev/null; then
                printf 'wsl'
            else
                printf 'linux'
            fi
            ;;
        *)
            printf 'desconocido'
            ;;
    esac
}

ENTORNO="$(entorno_de_shell)"
case "$ENTORNO" in
    git-bash | linux)
        ;;
    wsl)
        # WSL real es legitimo, pero con el venv de Windows al lado las rutas no cuadran y el
        # recuento sale mal sin avisar. Se comprueba explicitamente en vez de suponerlo.
        if [[ -x ".venv/Scripts/python.exe" ]]; then
            die "WSL con el venv de Windows al lado: las rutas no cuadran y el recuento saldria mal.
  Usa el bash de Git:  'C:/Program Files/Git/bin/bash.exe' scripts/count-tests.sh
  O desde PowerShell:  pwsh -File scripts/count-tests.ps1"
        fi
        ;;
    *)
        die "no se reconoce el interprete ('uname -s' no dio ni MINGW/MSYS ni Linux).
  Este script necesita el bash de Git en Windows o un bash de Linux de verdad.
  Desde PowerShell:  pwsh -File scripts/count-tests.ps1"
        ;;
esac
printf '  . interprete: %s\n' "$ENTORNO"

command -v git >/dev/null 2>&1 || die "falta git"
command -v cargo >/dev/null 2>&1 || die "falta cargo: rust_tests no se puede inventar"

# Intérprete de Python: el del venv si existe, si no el del PATH.
PY=""
for candidate in ".venv/Scripts/python.exe" ".venv/bin/python" "python3" "python"; do
    if [[ -x "$candidate" ]] || command -v "$candidate" >/dev/null 2>&1; then
        PY="$candidate"
        break
    fi
done
[[ -n "$PY" ]] || die "falta un intérprete de Python: python_tests no se puede inventar"

# --- versión: la fuente es Cargo.toml, no un literal de este script -------------
VERSION="$(
    sed -n '/^\[workspace\.package\]/,/^\[/p' Cargo.toml |
        grep -m1 '^version' |
        cut -d'"' -f2
)"
[[ -n "$VERSION" ]] || die "no se pudo leer [workspace.package] version de Cargo.toml"

# --- siguiente versión: se deriva, no se escribe a mano -------------------------
# Antes esto era un literal. Un literal que hay que recordar cambiar en cada release es
# exactamente la clase de cifra que deriva en silencio, y así ocurrió: mientras el workspace iba
# por `1.9.0`, esta línea seguía diciendo `1.9.0` como «siguiente». Nadie lo notó porque
# `check_metrics.py` comparaba el literal contra el roadmap, y los dos estaban de acuerdo en el
# valor equivocado: dos fuentes que se copian la una a la otra no son una verificación.
#
# Ahora se calcula subiendo el componente **menor** de `[workspace.package] version`, que es la
# única política que se puede deducir sin juicio humano. Un salto de mayor (`1.9.0` → `2.0.0`) es
# una decisión que se toma cambiando la versión, no la proyección: aquí no hay forma de adivinar
# si el próximo release rompe compatibilidad, y fingir que sí sería peor que no intentarlo.
#
# --- sufijos de pre-release (prompt 58, ticket 2) ---------------------------------
# Un release `3.10.0-rc1` tiene que poder pasar por aquí: si no, la única salida es mentir (poner
# `3.10.0` sin serlo) o no etiquetar. Lo que había antes NO se rompía con `-rc1` —el `awk` parte
# por puntos y sólo mira los dos primeros campos— pero sí con `-rc.1`, que es la forma que escribe
# cualquiera que respete semver al pie de la letra: cuatro campos, y el `awk` salía con 1.
#
# Así que se separa el sufijo ANTES de derivar. La línea que había después, comprobando
# `^[0-9]+\.[0-9]+\.0$` sobre la versión derivada, era **código muerto**: el `awk` sólo puede
# emitir `X.Y.0`, así que jamás podía fallar. Daba la falsa impresión de que validaba algo. Ahora
# se valida la versión de ENTRADA, que es lo que sí puede venir mal.
BASE_VERSION="${VERSION%%-*}"
SUFIJO=""
[[ "$VERSION" == *-* ]] && SUFIJO="-${VERSION#*-}"
[[ "$BASE_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] ||
    die "versión de Cargo.toml no válida: '$VERSION' (se espera X.Y.Z o X.Y.Z-algo)"
[[ -z "$SUFIJO" || "$SUFIJO" =~ ^-[A-Za-z0-9][A-Za-z0-9.]*$ ]] ||
    die "sufijo de versión no válido en '$VERSION'"

NEXT_VERSION="$(
    # Un `-rc1` no adelanta el número: despues de `3.9.0-rc1` viene `3.9.0`, no `3.10.0`.
    #
    # El derivador subia el componente menor sin mirar el sufijo, asi que un release candidate
    # declaraba como siguiente una version que no existe en el plan. Se detecto al emitir el
    # `v3.9.0-rc1`: `metrics.json` decia `next_version: 3.10.0` y `docs/roadmap.md` decia `3.9.0`.
    # La puerta de metricas no lo caza porque compara los dos ficheros entre si, y `sync_metrics.py`
    # habia copiado el valor derivado encima del correcto: dos fuentes de acuerdo en un error.
    #
    # Con sufijo, el siguiente es la MISMA version sin el. Sin sufijo, se sube el menor como siempre.
    if [[ -n "$SUFIJO" ]]; then
        printf '%s\n' "$BASE_VERSION"
    else
        # --- huecos declarados (ADR 0069) ---------------------------------------------------
        # La derivacion sube el menor y da `X.(Y+1).0`. Eso asume que todo numero intermedio se
        # emite alguna vez, y desde el ADR 0069 no es cierto: la `v4.1.0` esta **declarada
        # inexistente** —se decidio en el ADR 0065, nunca se ejecuto, y el ADR 0069 se niega a
        # resucitarla porque afirmaria que aquel commit paso la puerta de hoy—. Derivar `4.1.0`
        # como «siguiente» anuncia precisamente el numero que la politica declara hueco.
        #
        # Es la misma clase de defecto que el `3.10.0` del `-rc1`, y la puerta tampoco lo caza
        # sola: compara `metrics.json` contra el roadmap, y si los dos dicen `4.1.0` estan de
        # acuerdo en un error. Los huecos viven en `scripts/version-holes.txt`, que es el **unico**
        # sitio, y lo lee tambien `check_metrics.py`: si se duplicara la lista, tendriamos otra vez
        # dos fuentes copiandose.
        HUECOS_FICHERO="$ROOT_DIR/scripts/version-holes.txt"
        [[ -f "$HUECOS_FICHERO" ]] || die "falta scripts/version-holes.txt"
        HUECOS=" $(grep -vE '^[[:space:]]*(#|$)' "$HUECOS_FICHERO" | tr -d '\r' | tr '\n' ' ') "
        candidato="$(printf '%s' "$BASE_VERSION" | awk -F. '{ printf "%s.%d.0", $1, $2 + 1 }')"
        while [[ "$HUECOS" == *" $candidato "* ]]; do
            candidato="$(printf '%s' "$candidato" | awk -F. '{ printf "%s.%d.0", $1, $2 + 1 }')"
        done
        printf '%s\n' "$candidato"
    fi
)" || die "no se pudo derivar la siguiente versión de '$BASE_VERSION'"
[[ -n "$NEXT_VERSION" ]] || die "siguiente versión derivada vacía para '$BASE_VERSION'"

# --- tests de Rust: se listan, no se ejecutan -----------------------------------
RUST_TESTS="$(
    cargo test --workspace -- --list 2>/dev/null |
        grep -cE ': test$' || true
)"
[[ "$RUST_TESTS" =~ ^[0-9]+$ && "$RUST_TESTS" -gt 0 ]] ||
    die "cargo test --list no devolvió ningún test: la compilación falló"

# Los `#[ignore]` se cuentan con una segunda pasada, porque `--list` NO los marca: imprime
# `nombre: test` para todos y no hay forma de distinguirlos en la primera salida. Con
# `--list --ignored` libtest lista sólo los ignorados, así que la resta da los que corre la
# verificación por omisión.
#
# Se derivan en vez de escribirlos a mano en `STATUS.md` porque son justo las dos cifras que
# se quedan atrás en silencio: un `#[ignore]` nuevo cambia dos números y el que los lee no se
# entera hasta que alguien compara con `cargo test`.
RUST_IGNORED="$(
    cargo test --workspace -- --list --ignored 2>/dev/null |
        grep -cE ': test$' || true
)"
[[ "$RUST_IGNORED" =~ ^[0-9]+$ ]] ||
    die "cargo test --list --ignored no devolvió un recuento utilizable"
[[ "$RUST_IGNORED" -lt "$RUST_TESTS" ]] ||
    die "hay $RUST_IGNORED ignorados sobre $RUST_TESTS tests: eso no puede ser"
RUST_RUN_DEFAULT=$((RUST_TESTS - RUST_IGNORED))

# --- tests de Python: se recogen, no se ejecutan --------------------------------
#
# # Por qué se suman dos formatos (2026-10-29)
#
# Hasta `pytest` 8, `--collect-only -q` terminaba con `N tests collected` y bastaba un `grep`.
# `pytest` 9 **cambió ese resumen por un desglose por fichero** (`tests/python/test_x.py: 11`) y
# el `grep` de antes no encuentra nada: el script moría con «no devolvió ningún test» teniendo
# 328. Se comprobó con `pytest --collect-only -q | od -c`: la última línea es un `\r\n` vacío, no
# hay total en ninguna parte.
#
# El arreglo prefiere el resumen si algún día vuelve, y si no suma el desglose. Sumar es exacto
# aquí porque cada fichero aparece **una** vez y el desglose cuenta tests, no líneas de test.
PY_TESTS="$(
    "$PY" -m pytest --collect-only -q 2>/dev/null |
        awk '
            /^[0-9]+ tests? collected/ { resumen = $1 }
            /^[^ ]+\.py: [0-9]+$/     { suma += $NF }
            END { print (resumen != "" ? resumen : suma) }
        ' ||
        true
)"
[[ "$PY_TESTS" =~ ^[0-9]+$ && "$PY_TESTS" -gt 0 ]] ||
    die "pytest --collect-only no devolvió ningún test: revisa la recolección"

# --- pasos de verify.sh: se cuentan las invocaciones de `section` ----------------
VERIFY_STEPS="$(grep -cE '^[[:space:]]*section "' scripts/verify.sh || true)"
[[ "$VERIFY_STEPS" =~ ^[0-9]+$ && "$VERIFY_STEPS" -gt 0 ]] ||
    die "scripts/verify.sh no tiene invocaciones de \`section\`"

# Los pasos que quedan con SKIP_RUST=1 los deriva el propio verify.sh: `STEP_TOTAL` menos
# `STEPS_DE_RUST`. Se leen las dos constantes y se hace la resta aqui.
#
# **Ronda 90 · esta linea buscaba un literal y dejo de encontrarlo.** Antes era
# `grep -oE 'SKIP_RUST" == "1" \]\] && STEP_TOTAL=[0-9]+'`, y al convertir el total parcial en una
# resta (para que no se quedara atras, que es lo que tumbo el push de la fase 6) el grep se quedo sin
# nada y **tumbo la cascada de metricas entera** con «verify.sh no declara STEP_TOTAL para SKIP_RUST=1».
# Un extractor que depende de la FORMA de la linea se rompe en cuanto la linea mejora; se lee el dato,
# no la forma. Y de paso se comprueba que el total declarado es el que de verdad hay: si alguien anade
# un paso y no lo cuenta, salta aqui en vez de en el `[N/N]` de la salida.
STEPS_TOTAL_DECLARADO="$(grep -oE '^STEP_TOTAL=[0-9]+' scripts/verify.sh | grep -oE '[0-9]+$' || true)"
[[ "$STEPS_TOTAL_DECLARADO" =~ ^[0-9]+$ ]] ||
    die "scripts/verify.sh no declara STEP_TOTAL=<numero> en una linea propia"
if [[ "$STEPS_TOTAL_DECLARADO" -ne "$VERIFY_STEPS" ]]; then
    die "verify.sh declara STEP_TOTAL=$STEPS_TOTAL_DECLARADO y tiene $VERIFY_STEPS invocaciones de section"
fi
STEPS_DE_RUST="$(grep -oE '^STEPS_DE_RUST=[0-9]+' scripts/verify.sh | grep -oE '[0-9]+$' || true)"
[[ "$STEPS_DE_RUST" =~ ^[0-9]+$ ]] ||
    die "scripts/verify.sh no declara STEPS_DE_RUST=<numero> en una linea propia"
VERIFY_STEPS_NO_RUST=$((STEPS_TOTAL_DECLARADO - STEPS_DE_RUST))
if [[ "$VERIFY_STEPS_NO_RUST" -ge "$VERIFY_STEPS" ]]; then
    die "SKIP_RUST=1 no puede dejar más pasos ($VERIFY_STEPS_NO_RUST) que la verificación completa ($VERIFY_STEPS)"
fi

# --- documentos: `.md` versionados bajo docs/ ---------------------------------
# Se excluyen las comentadas: `grep -c` cuenta lineas, y una tarea comentada no existe.
BENCH_TASKS="$(grep -E '^[[:space:]]*tarea(_con_herramienta)?!\(' \
  "$ROOT_DIR/crates/core/mesh-quality/src/benchmark_quality.rs" | grep -vc '^[[:space:]]*//' || true)"
[[ "$BENCH_TASKS" =~ ^[0-9]+$ && "$BENCH_TASKS" -gt 0 ]] ||
    die "no se pudo contar el banco: BENCH_TASKS='$BENCH_TASKS'"

# --- el guardián que faltaba: documentos escritos pero sin versionar --------------
# `git ls-files` lee el ÍNDICE, no el disco. Un `.md` nuevo que aún no se ha añadido no cuenta,
# así que el recuento que se publica es el de antes de crearlo y **el commit queda mentiroso**:
# declara 201 documentos con 202 en el árbol. Pasó en el prompt 58 (commit `e48740c`) y dejó
# `verify.sh` en rojo en la punta publicada, con la cifra equivocada dentro del propio commit.
#
# Un guardián que avisa después no sirve: cuando `check_metrics.py` lo nota, el número ya está
# publicado. Este avisa **antes**, en el único momento en que arreglarlo es gratis.
SIN_VERSIONAR="$(
    git ls-files --others --exclude-standard 'docs/*.md' 'docs/**/*.md' 2>/dev/null | grep -c . || true
)"
if [[ "$SIN_VERSIONAR" =~ ^[0-9]+$ && "$SIN_VERSIONAR" -gt 0 ]]; then
    printf '  ! hay %s documento(s) bajo docs/ sin versionar:\n' "$SIN_VERSIONAR" >&2
    git ls-files --others --exclude-standard 'docs/*.md' 'docs/**/*.md' | sed 's/^/        /' >&2
    die "añádelos con \`git add\` antes de contar, o el recuento que publiques será falso"
fi

DOCS_COUNT="$(
    git ls-files 'docs/*.md' 'docs/**/*.md' | sort -u | grep -c . || true
)"
[[ "$DOCS_COUNT" =~ ^[0-9]+$ && "$DOCS_COUNT" -gt 0 ]] ||
    die "no se encontraron documentos bajo docs/"

# --- crates del plano de control ----------------------------------------------
CRATES="$(
    find crates/core -name Cargo.toml -mindepth 2 -maxdepth 2 2>/dev/null |
        grep -c . || true
)"
[[ "$CRATES" =~ ^[0-9]+$ && "$CRATES" -gt 0 ]] ||
    die "no se encontraron crates bajo crates/core/"

# --- ADRs: solo los numerados --------------------------------------------------
# `docs/adr/README.md` es el indice, no una decision, asi que no cuenta. El patron exige
# cuatro digitos para que un fichero suelto (`ideas.md`) no entre como ADR.
ADR_COUNT="$(
    git ls-files 'docs/adr/[0-9][0-9][0-9][0-9]-*.md' | sort -u | grep -c . || true
)"
[[ "$ADR_COUNT" =~ ^[0-9]+$ && "$ADR_COUNT" -gt 0 ]] ||
    die "no se encontraron ADR numerados bajo docs/adr/"

mkdir -p "$(dirname "$OUT")"
cat >"$OUT" <<JSON
{
  "_about": "Fuente unica de los numeros del proyecto. Generado por scripts/count-tests.sh; no editar a mano. Lo consume la puerta de metricas, que comprueba que la documentacion del repositorio diga lo mismo.",
  "_generated_by": "scripts/count-tests.sh",
  "version": "${VERSION}",
  "next_version": "${NEXT_VERSION}",
  "rust_tests": ${RUST_TESTS},
  "rust_tests_run_default": ${RUST_RUN_DEFAULT},
  "rust_tests_ignored": ${RUST_IGNORED},
  "python_tests": ${PY_TESTS},
  "verify_steps": ${VERIFY_STEPS},
  "verify_steps_without_rust": ${VERIFY_STEPS_NO_RUST},
  "docs_count": ${DOCS_COUNT},
  "adr_count": ${ADR_COUNT},
  "control_plane_crates": ${CRATES},
  "quality_bench_tasks": ${BENCH_TASKS}
}
JSON

printf 'escrito %s\n' "$OUT"
printf '  version               %s\n' "$VERSION"
printf '  next_version          %s\n' "$NEXT_VERSION"
printf '  rust_tests            %s\n' "$RUST_TESTS"
printf '  rust_tests_ignored    %s\n' "$RUST_IGNORED"
printf '  rust_tests_run        %s\n' "$RUST_RUN_DEFAULT"
printf '  python_tests          %s\n' "$PY_TESTS"
printf '  verify_steps          %s\n' "$VERIFY_STEPS"
printf '  verify_steps_no_rust  %s\n' "$VERIFY_STEPS_NO_RUST"
printf '  docs_count            %s\n' "$DOCS_COUNT"
printf '  adr_count             %s\n' "$ADR_COUNT"
printf '  control_plane_crates  %s\n' "$CRATES"
printf '  quality_bench_tasks   %s\n' "$BENCH_TASKS"
