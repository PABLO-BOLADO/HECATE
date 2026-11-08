#!/usr/bin/env bash
#
# HECATE · un push a la vez (T14 de la ronda 88).
#
# # Por que existe
#
# Dos `git push` en paralelo al mismo ref producen:
#
#   ! [remote rejected] main -> main (cannot lock ref 'refs/heads/main':
#     is at <sha-a> but expected <sha-b>)
#
# El segundo **no falla por un error**, falla porque el primero movio el ref. Leerlo como fallo lleva
# a reintentar y a perder una hora; leerlo como exito lleva a creer que se publico algo que no se
# publico. Las dos lecturas son malas. La defensa es no lanzar dos.
#
# # Como
#
# `mkdir` es atomico en los sistemas de ficheros que usamos: solo un proceso consigue crear el
# directorio. Ese es el candado. El segundo **espera**, no falla: esperar es lo correcto cuando el
# otro esta publicando lo mismo.
#
# Uso:
#   bash scripts/push-lock.sh                      # toma el candado y ejecuta `git push`
#   bash scripts/push-lock.sh -- <refspecs...>     # idem, con argumentos para git push
#   bash scripts/push-lock.sh --libre              # solo comprueba si el candado esta libre
set -Eeuo pipefail

RAIZ="$(git rev-parse --show-toplevel)"
CANDADO="${HECATE_PUSH_LOCK:-$RAIZ/.push-lock}"
ESPERA_MAX="${HECATE_PUSH_WAIT:-1800}"   # 30 min: mas que la puerta de una fase

if [[ "${1:-}" == "--libre" ]]; then
  if [[ -d "$CANDADO" ]]; then
    printf 'candado OCUPADO por %s\n' "$(cat "$CANDADO/pid" 2>/dev/null || echo '?')"
    exit 1
  fi
  printf 'candado libre\n'
  exit 0
fi

[[ "${1:-}" == "--" ]] && shift

tomar() {
  local inicio=$SECONDS
  while ! mkdir "$CANDADO" 2>/dev/null; do
    local duenio
    duenio="$(cat "$CANDADO/pid" 2>/dev/null || echo '?')"
    if ! kill -0 "$duenio" 2>/dev/null; then
      printf 'candado huerfano (pid %s ya no existe): se retira\n' "$duenio" >&2
      rm -rf "$CANDADO"
      continue
    fi
    if (( SECONDS - inicio > ESPERA_MAX )); then
      printf 'candado ocupado por %s desde hace %ss: se abandona\n' "$duenio" "$ESPERA_MAX" >&2
      return 1
    fi
    printf 'otro push en curso (pid %s): esperando...\n' "$duenio" >&2
    sleep 5
  done
  echo $$ > "$CANDADO/pid"
}

soltar() { rm -rf "$CANDADO"; }
trap soltar EXIT INT TERM

tomar || exit 1
printf 'candado tomado (pid %s)\n' "$$"
git push "$@"
