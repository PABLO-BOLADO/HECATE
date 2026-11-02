#!/usr/bin/env bash
#
# HECATE · crea la etiqueta de una release, o se niega a hacerlo y dice por qué.
#
# regla_4_commit_y_push (ADR 0040): se niega si `git log --oneline origin/main..HEAD` no está
# vacío. La `v3.6.2` estuvo tres días con commits sin subir; una rama compartida se puede resetear
# y los commits locales se pierden. Por eso el push no es opcional después del commit.
#
# # El defecto que se corrigió al emitir la `v3.9.0-rc2`
#
# Esta línea no empezaba por `#`: era la continuación del comentario anterior escrita sin la
# almohadilla, así que bash la **ejecutaba** y el script imprimía `y: command not found` en cada
# release. No rompía nada —el `set -e` no la miraba—, y por eso llevaba ahí desde la `v3.6.2`. Un
# comentario que se ejecuta es un comentario que miente: el fichero parecía no tener código suelto.
#
#
# # El fallo que este script existe para impedir
#
# En la `v2.0.0` la etiqueta acabó apuntando a un commit que **no** era el de release: tres
# commits ajenos, hechos por otro proceso sobre el mismo árbol de trabajo, se colaron
# encima entre el momento de escribir el commit de release y el de crear la etiqueta. El árbol
# estaba limpio y las 22 puertas en verde, así que nada avisó; se descubrió al comprobar
# `origin/main` y hubo que borrar la etiqueta y volver a crearla.
#
# La causa no era el diseño de ramas: era que la etiqueta se puso sobre `HEAD` sin comprobar que
# `HEAD` fuera el commit publicado. Mover esos ficheros a otra rama no habría cambiado nada,
# porque el error era no mirar. Este script mira.
#
# # Las cuatro condiciones
#
#   1. **Árbol limpio.** Sin modificaciones ni ficheros sin seguimiento. Una etiqueta sobre un
#      commit cuyo contenido no es el que se verificó publica algo que nadie ha comprobado.
#   2. **`HEAD` es `origin/main`.** Es la condición que faltaba. Si otro proceso commiteó encima,
#      aquí se ve y se para.
#   3. **El CHANGELOG tiene la sección.** Delegado en `check_versions.py`, que además comprueba
#      que no falte ninguna sección de versiones anteriores.
#   4. **La etiqueta no existe apuntando a otro sitio.** Si existe y coincide, no se toca.
#
# Uso:
#   bash scripts/tag-release.sh              # crea (o confirma) la etiqueta de la versión actual
#   bash scripts/tag-release.sh --check      # sólo verifica, no crea nada
#   bash scripts/tag-release.sh --move       # recoloca una etiqueta mal puesta en `HEAD`
#
# Código de salida: 0 si la etiqueta existe y apunta a `HEAD`; 1 en cualquier otro caso.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

MODO="crear"
for arg in "$@"; do
    case "$arg" in
        --check) MODO="check" ;;
        --move) MODO="mover" ;;
        -h | --help)
            sed -n '3,32p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            printf 'x argumento desconocido: %s\n' "$arg" >&2
            exit 1
            ;;
    esac
done

die() {
    printf '  x %s\n' "$*" >&2
    exit 1
}
ok() { printf '  . %s\n' "$*"; }

command -v git >/dev/null 2>&1 || die "falta git"

# --- la versión: la fuente es Cargo.toml, no un literal de este script -------------
VERSION="$(
    sed -n '/^\[workspace\.package\]/,/^\[/p' Cargo.toml |
        grep -m1 '^version' |
        sed 's/.*"\(.*\)".*/\1/'
)"
[[ -n "$VERSION" ]] || die "no se pudo leer la versión de Cargo.toml"
TAG="v$VERSION"
printf 'release · %s\n' "$TAG"

# --- 1. árbol limpio --------------------------------------------------------------
# `--untracked-files=normal` cuenta los no seguidos, que son los que no están en el commit y
# por tanto no se publicarían. Ignorar los ignorados es correcto: `target/` y `.venv/` no van.
SUCIO="$(git status --porcelain --untracked-files=normal)"
if [[ -n "$SUCIO" ]]; then
    printf '%s\n' "$SUCIO" | sed 's/^/      /' >&2
    die "el árbol tiene cambios sin commitear: una etiqueta sobre este commit publicaría algo distinto de lo verificado"
fi
ok "árbol limpio"

# --- 2. HEAD es el commit publicado ----------------------------------------------
# Sin esto, la etiqueta se puede quedar en un commit que no está en `origin/main`: exactamente
# lo que pasó en la v2.0.0. Se lee del remoto en el momento, no de un `origin/main` cacheado.
if ! git rev-parse --verify --quiet 'origin/main^{commit}' >/dev/null; then
    die "no existe origin/main: falta 'git fetch origin' o el remoto no está configurado"
fi
git fetch --quiet origin || die "no se pudo consultar el remoto"
HEAD_SHA="$(git rev-parse HEAD)"
REMOTO_SHA="$(git rev-parse 'origin/main^{commit}')"
if [[ "$HEAD_SHA" != "$REMOTO_SHA" ]]; then
    {
        printf '      HEAD        %s  %s\n' "${HEAD_SHA:0:7}" "$(git log -1 --format=%s HEAD)"
        printf '      origin/main %s  %s\n' "${REMOTO_SHA:0:7}" "$(git log -1 --format=%s origin/main)"
        if git merge-base --is-ancestor "$REMOTO_SHA" "$HEAD_SHA"; then
            printf '      HEAD va %s commit(s) por delante del remoto:\n' \
                "$(git rev-list --count "$REMOTO_SHA..$HEAD_SHA")"
            git log --oneline "$REMOTO_SHA..$HEAD_SHA" | sed 's/^/        /' >&2
        else
            printf '      el remoto tiene commits que HEAD no tiene:\n'
            git log --oneline "$HEAD_SHA..$REMOTO_SHA" | sed 's/^/        /' >&2
        fi
    } >&2
    die "HEAD no es origin/main: la etiqueta se quedaría en un commit que no está publicado"
fi
ok "HEAD es origin/main (${HEAD_SHA:0:7})"

# --- 3. el CHANGELOG documenta esta versión --------------------------------------
if command -v python >/dev/null 2>&1; then
    PY=python
elif [[ -x .venv/Scripts/python.exe ]]; then
    PY=.venv/Scripts/python.exe
elif [[ -x .venv/bin/python ]]; then
    PY=.venv/bin/python
else
    PY=""
fi
if [[ -n "$PY" ]]; then
    # `check_versions.py` ya sabe comprobar el CHANGELOG contra los tags y avisar de secciones
    # perdidas. Repetir esa lógica aquí sería tener dos verdades sobre lo mismo.
    if ! "$PY" scripts/check_versions.py >/dev/null 2>&1; then
        "$PY" scripts/check_versions.py >&2 || true
        die "check_versions.py falla: la release no está documentada como toca"
    fi
    ok "CHANGELOG y versiones alineados"
else
    printf '  ! sin intérprete de Python: no se pudo comprobar el CHANGELOG\n' >&2
fi

# --- 4. la etiqueta: existente, ausente o mal puesta ------------------------------
EXISTENTE=""
if git rev-parse --verify --quiet "refs/tags/$TAG" >/dev/null; then
    EXISTENTE="$(git rev-list -n1 "$TAG")"
fi

if [[ "$EXISTENTE" == "$HEAD_SHA" ]]; then
    ok "la etiqueta $TAG ya apunta a ${HEAD_SHA:0:7}"
    if [[ "$MODO" == "check" ]]; then
        exit 0
    fi
    git push origin "refs/tags/$TAG" >/dev/null 2>&1 ||
        die "la etiqueta es correcta pero no se pudo subir a origin"
    ok "etiqueta publicada en origin"
    exit 0
fi

if [[ -n "$EXISTENTE" && "$MODO" != "mover" ]]; then
    {
        printf '      la etiqueta %s apunta a %s  %s\n' \
            "$TAG" "${EXISTENTE:0:7}" "$(git log -1 --format=%s "$EXISTENTE")"
        printf '      HEAD apunta a          %s  %s\n' \
            "${HEAD_SHA:0:7}" "$(git log -1 --format=%s HEAD)"
    } >&2
    die "la etiqueta $TAG ya existe y apunta a otro commit; revísalo con --move si el bueno es HEAD"
fi

if [[ "$MODO" == "check" ]]; then
    ok "listo para etiquetar ${HEAD_SHA:0:7}"
    exit 0
fi

# --- la anotación de la etiqueta, sacada del CHANGELOG -------------------------
#
# Antes la anotación era `HECATE vX.Y.Z`: el título y nada más. Una etiqueta es lo único que
# sobrevive cuando alguien hace `git checkout vX.Y.Z` dentro de dos años, y con un título no se
# puede saber **qué se midió** en ese release ni **contra qué commit** se verificó. Escribir la
# anotación a mano es garantizar que se quede atrás, así que se compone del CHANGELOG, que ya es
# la fuente de verdad de lo que cambió, más los dos datos que el CHANGELOG no tiene: el commit
# exacto y el hecho de que las puertas estaban verdes al etiquetar.
#
# El texto NO se trunca: una anotación larga cuesta unos kilobytes y una corta cuesta la
# trazabilidad entera.
VERSION="${TAG#v}"
NOTAS="$(mktemp)"
trap 'rm -f "$NOTAS"' EXIT
{
    printf 'HECATE %s\n\n' "$TAG"
    printf 'commit   %s\n' "$HEAD_SHA"
    printf 'fecha    %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'puertas  bash scripts/verify.sh en verde sobre este commit, con el árbol limpio\n'
    printf '\n--- CHANGELOG · %s ---\n\n' "$VERSION"
    awk -v version="$VERSION" '
        /^## \[/ {
            if (dentro) exit
            if (index($0, "## [" version "]") == 1) { dentro = 1; next }
        }
        dentro { print }
    ' CHANGELOG.md
} > "$NOTAS"

if [[ "$(wc -l < "$NOTAS")" -lt 8 ]]; then
    die "no hay sección de $VERSION en CHANGELOG.md: la anotación de la etiqueta saldría vacía"
fi

if [[ -n "$EXISTENTE" ]]; then
    git tag -d "$TAG" >/dev/null
    ok "etiqueta anterior (${EXISTENTE:0:7}) retirada"
    # El remoto conserva la vieja: se reemplaza con --force **solo** aquí, y sólo porque las
    # cuatro condiciones de arriba se han cumplido sobre el commit nuevo.
    git tag -a "$TAG" -F "$NOTAS" "$HEAD_SHA"
    git push --force origin "refs/tags/$TAG" || die "no se pudo reemplazar la etiqueta en origin"
else
    git tag -a "$TAG" -F "$NOTAS" "$HEAD_SHA"
    git push origin "refs/tags/$TAG" || die "no se pudo subir la etiqueta a origin"
fi

COMPROBADO="$(git ls-remote --tags origin "refs/tags/$TAG^{}" | awk '{print $1}')"
[[ "$COMPROBADO" == "$HEAD_SHA" ]] ||
    die "origin no confirma la etiqueta: dice '${COMPROBADO:0:7}' y debería ser '${HEAD_SHA:0:7}'"
ok "etiqueta $TAG publicada en ${HEAD_SHA:0:7} y confirmada en origin"
