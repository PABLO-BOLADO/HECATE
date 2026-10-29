#!/usr/bin/env bash
#
# HECATE · deja el arbol como dice git, y borra las copias de conflicto de OneDrive.
#
# ## Por que existe
#
# OneDrive sincroniza en las dos direcciones. Cuando la nube tiene una version anterior a
# la ultima reescritura del repositorio, la escribe encima del arbol y deja la buena
# apartada como `<nombre>-PABLO_BOLADO.<ext>`. Medido el 2026-10-29: 11 ficheros
# revertidos en una sola pasada, incluidos `client.rs`, `tag-guard.sh` y `Cargo.toml`.
#
# La parte peligrosa de esa reversion es que `git status` puede no verla si los mtime
# cambiaron de una forma que git considera irrelevante, y entonces el arbol queda con
# codigo viejo que parece limpio. Este script no se fia: compara el contenido de cada
# fichero versionado contra su blob en HEAD, con los filtros de `.gitattributes`
# aplicados.
#
# ## La regla
#
# **git manda.** La copia `-PABLO_BOLADO` nunca es la buena por ser mas nueva: cuando
# OneDrive revierte, la copia es la version de HEAD y el fichero del arbol es la vieja.
# Por eso el script restaura desde git y borra la copia, y no al reves.
#
# Uso:
#   ./scripts/drive-normalizar.sh            # informa de lo que haria
#   ./scripts/drive-normalizar.sh --apply    # restaura y borra las copias
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

APPLY=0
for argument in "$@"; do
  case "$argument" in
    --apply) APPLY=1 ;;
    --help | -h)
      sed -n '2,26p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      printf 'x opcion desconocida: %s\n' "$argument" >&2
      exit 1
      ;;
  esac
done

printf 'HECATE - normalizar el arbol contra git\n'
printf '  arbol: %s\n' "$ROOT_DIR"

# --- 1. puntero .git ---------------------------------------------------------------
if [[ ! -e .git ]]; then
  printf '\n  x no existe .git en %s\n' "$ROOT_DIR" >&2
  printf '    el arbol sin repositorio no se puede normalizar. Restauralo con:\n' >&2
  printf '      git clone --no-checkout <remoto> C:/Users/josep/Projects/hecate-git\n' >&2
  printf '      grep .git  (el puntero debe decir: gitdir: C:/Users/josep/Projects/hecate-git)\n' >&2
  exit 1
fi
if [[ -f .git ]]; then
  printf '  puntero: %s\n' "$(tr -d '\r' < .git)"
fi

# --- 2. ficheros del arbol que NO coinciden con HEAD -------------------------------
# Se recorre `git ls-tree`, no `git status`: el indice puede mentir despues de una
# reversion, el contenido no.
desviados=()
mientras=""
while IFS= read -r -d '' ruta; do
  if [[ ! -f "$ruta" ]]; then
    desviados+=("AUSENTE  $ruta")
    continue
  fi
  esperado="$(git rev-parse "HEAD:$ruta")"
  real="$(git hash-object --stdin --path "$ruta" <"$ruta")"
  if [[ "$esperado" != "$real" ]]; then
    desviados+=("DISTINTO $ruta")
  fi
done < <(git ls-tree -r --name-only -z HEAD)

printf '\n  ficheros versionados : %s\n' "$(git ls-tree -r --name-only HEAD | wc -l | tr -d ' ')"
printf '  no coinciden con HEAD: %s\n' "${#desviados[@]}"
for linea in "${desviados[@]:-}"; do
  [[ -n "$linea" ]] && printf '    %s\n' "$linea"
done

# --- 3. copias de conflicto de OneDrive --------------------------------------------
copias=()
while IFS= read -r -d '' ruta; do
  copias+=("$ruta")
done < <(find . -name '*PABLO_BOLADO*' -not -path './.git/*' -print0 2>/dev/null || true)

printf '  copias de conflicto  : %s\n' "${#copias[@]}"
for ruta in "${copias[@]:-}"; do
  [[ -n "$ruta" ]] && printf '    %s\n' "$ruta"
done

# --- 4. aplicar --------------------------------------------------------------------
if [[ "${#desviados[@]}" -eq 0 && "${#copias[@]}" -eq 0 ]]; then
  printf '\n  . nada que hacer: el arbol coincide con el commit y no hay copias\n'
  exit 0
fi

if [[ "$APPLY" -ne 1 ]]; then
  printf '\n  esto es un informe. Para arreglarlo:\n'
  printf '    ./scripts/drive-normalizar.sh --apply\n'
  exit 1
fi

printf '\n  restaurando desde git (%s fichero(s))\n' "${#desviados[@]}"
for linea in "${desviados[@]:-}"; do
  [[ -z "$linea" ]] && continue
  ruta="${linea#* }"
  git checkout -- "$ruta"
  printf '    restaurado  %s\n' "$ruta"
done

printf '  borrando copias (%s)\n' "${#copias[@]}"
for ruta in "${copias[@]:-}"; do
  [[ -z "$ruta" ]] && continue
  rm -f -- "$ruta"
  printf '    borrada     %s\n' "${ruta#./}"
done

printf '\n  . arbol normalizado contra %s\n' "$(git rev-parse --short HEAD)"
