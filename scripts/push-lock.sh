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
#   bash scripts/push-lock.sh                          # toma el candado y ejecuta `git push`
#   bash scripts/push-lock.sh -- <comando...>          # toma el candado y ejecuta ESE comando
#   bash scripts/push-lock.sh --libre                  # solo comprueba si el candado esta libre
#   bash scripts/push-lock.sh --simular [seg]          # toma el candado y duerme `seg`
#
# Lo normal es `-- bash scripts/gate-worktree.sh --push`, que ya hace el `git push` dentro.
# La primera version pasaba los argumentos a `git push` y por eso
# `-- bash scripts/gate-worktree.sh --push` acababa en
# `git push bash scripts/gate-worktree.sh --push` -> «option `push-option' requires a value».
# Un candado que impide publicar no protege nada: el error era del candado, no del push.
#
# `--simular` existe porque la serializacion es lo unico que hay que probar y `git push` sale a la
# red: una prueba del candado que depende de GitHub no se puede correr cuando hace falta.
set -Eeuo pipefail

RAIZ="$(git rev-parse --show-toplevel)"
CANDADO="${HECATE_PUSH_LOCK:-$RAIZ/.push-lock}"
ESPERA_MAX="${HECATE_PUSH_WAIT:-1800}"   # 30 min: mas que la puerta de una fase

SIMULAR=""
if [[ "${1:-}" == "--simular" ]]; then
  SIMULAR="${2:-3}"
  set -- --simular
fi

# `--` significa «ejecuta lo que viene». Sin `--` se empuja con `git push` y sus argumentos.
if [[ "${1:-}" == "--" ]]; then
  shift
  ORDEN=("$@")
else
  ORDEN=(git push "$@")
fi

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
  local faltas=0
  while ! mkdir "$CANDADO" 2>/dev/null; do
    local duenio=""
    duenio="$(cat "$CANDADO/pid" 2>/dev/null || true)"
    # El duenio escribe su pid JUSTO DESPUES de crear el directorio, asi que existe una ventana en
    # la que el candado esta tomado y `pid` todavia no: tratarla como huerfano borraba el candado
    # de un push VIVO, y los dos publicaban a la vez -- exactamente lo que el candado impide. Un
    # `pid` ausente no es prueba de nada; diez segundos de `pid` ausente si.
    if [[ -z "$duenio" ]]; then
      faltas=$((faltas + 1))
      if (( faltas > 10 )); then
        printf 'candado sin duenio tras %ss: se retira\n' "$faltas" >&2
        rm -rf "$CANDADO"
        faltas=0
        continue
      fi
      sleep 1
      continue
    fi
    faltas=0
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
    # Sondeo de 2 s y no de 5: el sondeo es espera a fondo perdido, y con la puerta de una fase
    # (25-45 min) el candado se pide en rafaga, no una vez. Medido: con 5 s, una espera de 6 s
    # costaba 10 s de reloj (se midio en la prueba de T14).
    sleep 2
  done
  echo $$ > "$CANDADO/pid"
}

soltar() { rm -rf "$CANDADO"; }
trap soltar EXIT INT TERM

tomar || exit 1
printf 'candado tomado (pid %s)\n' "$$"

if [[ -n "$SIMULAR" ]]; then
  printf 'simulacion: ocupando el candado %ss sin empujar\n' "$SIMULAR"
  sleep "$SIMULAR"
  printf 'simulacion: soltando\n'
  exit 0
fi

printf 'ejecutando bajo el candado: %s\n' "${ORDEN[*]}"
"${ORDEN[@]}"
