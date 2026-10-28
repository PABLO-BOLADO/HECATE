#!/usr/bin/env bash
#
# HECATE · guardián de etiquetas de release.
#
# Impide publicar una etiqueta `vX.Y.Z` que no apunte al commit publicado. Es el fallo de la
# v2.0.0: la etiqueta se creó sobre `HEAD` cuando `HEAD` llevaba tres commits del sitio por
# delante de `origin/main`, así que publicaba un árbol que nadie había verificado.
#
# Lee de stdin las líneas que git pasa a `pre-push`. **El orden de los campos no es el que
# parece**: git escribe `<ref local> <sha local> <ref remoto> <sha remoto>`, es decir el nombre
# del ref PRIMERO y su sha después. La primera versión de este script los leyó al revés y
# comparó el nombre del ref contra el sha publicado; el fallo solo apareció al empujar la
# etiqueta de verdad, porque un test que construye sus propias líneas copia el error.
# Forma real, capturada de git 2.51:
#
#     refs/tags/v2.1.0 367a295f... refs/tags/v2.1.0 0000000...
#
# El sha local de una etiqueta anotada es el del **objeto etiqueta**, no el del commit, así que
# hay que desreferenciarlo antes de comparar.
#
# Una etiqueta de release se acepta si su commit es:
#   · `origin/main` en este momento, o
#   · el `main` que va **en el mismo push** (publicar commit y etiqueta juntos es legítimo), o
#   · un **ancestro** de `origin/main`.
#
# La tercera condición no reabre el fallo que este guardián existe para impedir. En la v2.0.0 la
# etiqueta se puso sobre commits que estaban **por delante** de `origin/main`, y un commit por
# delante no es ancestro de la punta: se sigue rechazando. Lo que la condición sí permite es
# recolocar una etiqueta histórica sobre el commit de release que le corresponde, que ya está
# dentro de `main` y por tanto ya pasó estas puertas cuando `main` lo publicó. Sin ella, corregir
# una etiqueta mal puesta obligaba a saltarse el hook con `--no-verify`, que es peor: deja el
# proceso sin ninguna comprobación en vez de con una comprobación correcta.
#
# Las etiquetas que no son de release (`v1.9.0-final` y similares) no se miran: son hitos
# internos de otro proceso y no publican nada.
#
# Uso:
#   <refs de git> | bash scripts/tag-guard.sh                  # contra origin/main
#   <refs de git> | bash scripts/tag-guard.sh --publicado SHA  # contra un commit dado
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
            sed -n '3,32p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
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

# Desreferencia un sha que puede ser el de un objeto etiqueta anotada.
commit_de() {
    git rev-parse --verify --quiet "$1^{commit}" 2>/dev/null || printf '%s' "$1"
}

# ¿`$1` está contenido en la historia de `$2`?
#
# Se usa `merge-base --is-ancestor`, que responde 0 (sí), 1 (no) o 128 (algún sha no
# existe). Los dos últimos casos se tratan igual: no se acepta lo que no se puede situar.
es_ancestro_de() {
    git merge-base --is-ancestor "$1" "$2" 2>/dev/null
}

MAIN_ENVIADO=""
REFS=()
while read -r _ref_local sha_local ref_remoto _sha_remoto; do
    [[ -n "${ref_remoto:-}" ]] || continue
    REFS+=("$sha_local $ref_remoto")
    if [[ "$ref_remoto" == "refs/heads/main" ]]; then
        MAIN_ENVIADO="$(commit_de "$sha_local")"
    fi
done

for entrada in "${REFS[@]+"${REFS[@]}"}"; do
    sha="${entrada%% *}"
    ref="${entrada#* }"
    [[ "$ref" =~ ^refs/tags/v[0-9]+\.[0-9]+\.[0-9]+$ ]] || continue
    # Un borrado llega con el sha a ceros; no hay etiqueta que comprobar.
    case "$sha" in *[!0]*) : ;; *) continue ;; esac

    commit="$(commit_de "$sha")"
    [[ "$commit" == "$PUBLICADO" ]] && continue
    [[ -n "$MAIN_ENVIADO" && "$commit" == "$MAIN_ENVIADO" ]] && continue

    # Un commit ya contenido en `main` se publicó y pasó las puertas: recolocar sobre él una
    # etiqueta histórica no publica nada sin verificar. Un commit *por delante* de `main` no es
    # ancestro y sigue rechazándose.
    if [[ -n "$PUBLICADO" ]] && es_ancestro_de "$commit" "$PUBLICADO"; then
        continue
    fi
    if [[ -n "$MAIN_ENVIADO" ]] && es_ancestro_de "$commit" "$MAIN_ENVIADO"; then
        continue
    fi

    {
        printf '\n✘ la etiqueta %s apunta a %s, que no es el commit publicado\n' \
            "${ref#refs/tags/}" "${commit:0:7}"
        printf '  origin/main   %s\n' "${PUBLICADO:0:12}"
        printf '  main enviado  %s\n' "${MAIN_ENVIADO:0:12}"
        printf '  el commit tampoco es ancestro de ninguno de los dos\n'
        printf '  publica antes el commit, y luego: just release-tag\n'
        printf '  (una etiqueta que no está en main publica un árbol que nadie ha verificado)\n'
    } >&2
    exit 1
done

printf '✔ etiquetas de release coherentes con el commit publicado.\n'
