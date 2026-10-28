#!/usr/bin/env bash
#
# HECATE · guardián de etiquetas de release.
#
# Impide publicar una etiqueta `vX.Y.Z` que no apunte al commit publicado. Es el fallo de la
# v2.0.0: la etiqueta se creó sobre `HEAD` cuando `HEAD` llevaba tres commits del sitio por
# delante de `origin/main`, así que publicaba un árbol que nadie había verificado.
#
# Lee de stdin las líneas que git pasa a `pre-push`, una por ref:
#     <sha local> <sha remoto> <ref remoto> <sha local del ref>
#
# Una etiqueta de release se acepta si su commit es:
#   · `origin/main` en este momento, o
#   · el `main` que va **en el mismo push** (publicar commit y etiqueta juntos es legítimo).
#
# Las etiquetas que no son de release (`v1.9.0-final` y similares) no se miran: son hitos
# internos de otro proceso y no publican nada.
#
# Uso:
#   <refs de git> | bash scripts/tag-guard.sh                  # contra origin/main
#   <refs de git> | bash scripts/tag-guard.sh --publicado SHA  # contra un sha dado
#
# Código de salida: 0 si todas las etiquetas de release son publicables; 1 si alguna no.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PUBLICADO=""
PUBLICADO_ESTABLECIDO=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --publicado)
            [[ $# -ge 2 ]] || {
                printf 'x --publicado necesita un sha\n' >&2
                exit 1
            }
            PUBLICADO="$2"
            PUBLICADO_ESTABLECIDO=1
            shift 2
            ;;
        -h | --help)
            sed -n '3,26p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            printf 'x argumento desconocido: %s\n' "$1" >&2
            exit 1
            ;;
    esac
done

if [[ "$PUBLICADO_ESTABLECIDO" -eq 0 ]]; then
    PUBLICADO="$(git rev-parse --verify --quiet 'origin/main^{commit}' || true)"
fi

MAIN_ENVIADO=""
REFS=()
while read -r sha_local _sha_remoto ref_remoto _sha_ref; do
    [[ -n "${ref_remoto:-}" ]] || continue
    REFS+=("$sha_local $ref_remoto")
    if [[ "$ref_remoto" == "refs/heads/main" ]]; then
        MAIN_ENVIADO="$sha_local"
    fi
done

for entrada in "${REFS[@]+"${REFS[@]}"}"; do
    sha="${entrada%% *}"
    ref="${entrada#* }"
    [[ "$ref" =~ ^refs/tags/v[0-9]+\.[0-9]+\.[0-9]+$ ]] || continue
    # Un borrado de etiqueta llega con el sha a ceros; no hay nada que comprobar.
    case "$sha" in *[!0]*) : ;; *) continue ;; esac
    [[ "$sha" == "$PUBLICADO" ]] && continue
    [[ -n "$MAIN_ENVIADO" && "$sha" == "$MAIN_ENVIADO" ]] && continue
    {
        printf '\n✘ la etiqueta %s apunta a %s, que no es el commit publicado\n' \
            "${ref#refs/tags/}" "${sha:0:7}"
        printf '  origin/main   %s\n' "${PUBLICADO:0:12}"
        printf '  main enviado  %s\n' "${MAIN_ENVIADO:0:12}"
        printf '  publica antes el commit, y luego: just release-tag\n'
        printf '  (una etiqueta que no está en main publica un árbol que nadie ha verificado)\n'
    } >&2
    exit 1
done

printf '✔ etiquetas de release coherentes con el commit publicado.\n'
