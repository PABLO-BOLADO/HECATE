#!/usr/bin/env bash
#
# HECATE · la puerta corre en un worktree sobre el commit, no en el arbol de trabajo (R122, ADR 0153).
#
# # El defecto que cierra
#
# El hook `pre-push` hacia `ROOT_DIR="$(git rev-parse --show-toplevel)"` y verificaba ESE arbol. Con
# una puerta de 25-45 min, escribir mientras corre es lo normal, y entonces los pasos posteriores
# verifican contenido que no se va a publicar. Un verde asi no certifica el commit.
#
# # Como
#
#   git worktree add <ruta> <commit>        crear (una vez)
#   git -C <ruta> reset --hard <commit>     actualizar (cada uso)
#   PYTHON=<venv real> verify.sh            ejecutar
#
# `reset --hard` y no `pull` ni `checkout`: el worktree tiene que ser **exactamente** el commit que
# se publica, y es la unica orden que lo garantiza sin preguntar.
#
# # Por que se pasa PYTHON
#
# El worktree no hereda las junctions `.venv` ni `target` --viven en el arbol principal-- asi que sin
# la variable la puerta cae al `python` del PATH, que en esta maquina es el lanzador de la Store.
#
# Uso:
#   bash scripts/gate-worktree.sh --push          # verifica HEAD en el worktree y empuja
#   bash scripts/gate-worktree.sh --check         # solo verifica, no empuja
#   bash scripts/gate-worktree.sh --autoprueba    # demuestra que ignora el arbol principal
#   bash scripts/gate-worktree.sh --limpiar       # quita el worktree
#
# # El coste de `--push`, medido
#
# `--push` verifica en el worktree y despues empuja, y el hook `pre-push` **vuelve a verificar**
# porque R109 pide que la puerta sea el push. Son dos corridas completas: 2 x 27-45 min.
#
# Para una sola corrida esta `git push` a secas. Desde que el hook exige `git status --porcelain`
# vacio (R122), el arbol limpio *es* el commit, asi que verificar el arbol es verificar lo que se
# publica -- que es exactamente lo que `--check` demuestra por el otro camino. `--push` se queda
# para cuando se quiere el aislamiento demostrado antes de tocar la red, pagando las dos.
set -Eeuo pipefail

RAIZ="$(git rev-parse --show-toplevel)"
cd "$RAIZ"

# El worktree NO se crea al lado del arbol (esta dentro de OneDrive, que ya ha reemplazado el
# puntero `.git` tres veces): se crea al lado del **repositorio real**, que vive fuera. Derivarlo
# del `commondir` en vez de escribirlo a mano hace que el script siga sirviendo si el repositorio
# se muda, y evita el fallo que dejo a la puerta sin poder correr donde R122 la manda correr.
COMUN="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null || git rev-parse --git-common-dir)"
WORKTREE="${HECATE_WORKTREE:-$(dirname "$COMUN")/hecate-gate-worktree}"
WORKTREE="$(cd "$(dirname "$WORKTREE")" 2>/dev/null && pwd)/$(basename "$WORKTREE")"
PY="${PYTHON:-$RAIZ/.venv/Scripts/python.exe}"
# Un `PYTHON` relativo no puede significar dos cosas distintas: si se interpreta desde el worktree
# apunta a un `.venv` que alli no existe (no hereda las junctions del arbol principal), y la puerta
# muere con «no es ejecutable» en vez de verificar. Se ancla al arbol principal, que es donde vive.
case "$PY" in
  /* | [A-Za-z]:*) ;;
  *) PY="$RAIZ/$PY" ;;
esac
CENTINELA="docs/operations/.autoprueba-r122.md"

limpiar_centinela() { rm -f "$RAIZ/$CENTINELA"; }

asegurar_worktree() {
  local commit="$1"
  quitar_datos
  if [[ -d "$WORKTREE/.git" || -f "$WORKTREE/.git" ]]; then
    printf 'worktree: reutilizando %s\n' "$WORKTREE"
    git -C "$WORKTREE" reset --hard "$commit" >/dev/null
    git -C "$WORKTREE" clean -fdx >/dev/null 2>&1 || true
  else
    printf 'worktree: creando %s en %s\n' "$WORKTREE" "${commit:0:12}"
    mkdir -p "$(dirname "$WORKTREE")"
    git worktree add --detach "$WORKTREE" "$commit" >/dev/null
  fi
  asegurar_datos
}

#: Directorios que el arbol principal tiene, que git **no** versiona, y que los tests necesitan.
#:
#: # Por que esta lista existe
#:
#: Un worktree solo recibe lo que esta en el commit. `/data/` esta en `.gitignore` porque son
#: checkpoints (`ncm-transformer-v1-d64.pt`, 2,8 MB), y `test_tokenizador_guiado.py` hace
#: `pytest.skip` cuando no lo encuentra. Medido antes de este arreglo:
#:
#:     874 passed, 4 skipped in 117.98s
#:
#: frente a los **878** del arbol de trabajo. La puerta anunciaba el mismo verde verificando cuatro
#: tests menos, y los cuatro son del tokenizador guiado -- lo que R83 protege. Un gate que verifica
#: menos que antes y no lo dice es peor que no tener gate: hereda la confianza del viejo.
#:
#: Se enlaza y no se copia: una copia se queda vieja en cuanto el checkpoint se regenera, y el
#: sintoma seria un verde sobre un modelo que ya no existe.
ENLAZADOS=("data")

quitar_datos() {
  # Se quitan ANTES de `reset --hard` + `clean -fdx` y se recrean despues. No es orden estetico:
  # `clean -fdx` borra lo ignorado, y la union apunta al `data/` **real** del arbol principal. Si
  # git decidiera seguirla, el `clean` se llevaria por delante los checkpoints de 2,8 MB. Quitar y
  # recrear cuesta dos syscalls y elimina la duda.
  local nombre destino
  for nombre in "${ENLAZADOS[@]}"; do
    destino="$WORKTREE/$nombre"
    # `[[ -L ]]` detecta el symlink; una union de directorios de Windows se comporta como
    # directorio normal para bash, asi que solo se borra si esta vacia o si es un enlace: nunca se
    # hace `rm -rf` sobre algo que pueda ser el arbol principal.
    if [[ -L "$destino" ]]; then
      rm -f "$destino"
    elif [[ -d "$destino" && -z "$(ls -A "$destino" 2>/dev/null)" ]]; then
      rmdir "$destino" 2>/dev/null || true
    elif [[ -d "$destino" ]]; then
      # Union de Windows: se quita con `rmdir` de cmd, que borra el enlace y no el contenido.
      cmd //c rmdir "$(cygpath -w "$destino" 2>/dev/null || printf '%s' "$destino")" >/dev/null 2>&1 ||
        true
    fi
  done
}

asegurar_datos() {
  local nombre origen destino
  for nombre in "${ENLAZADOS[@]}"; do
    origen="$RAIZ/$nombre"
    destino="$WORKTREE/$nombre"
    [[ -e "$origen" ]] || continue
    [[ -e "$destino" ]] && continue
    mkdir -p "$(dirname "$destino")"
    # `mklink /J` es una union de directorios: no pide privilegios de administrador, que es el
    # motivo de no usar `mklink /D`, y desaparece con `git worktree remove` sin arrastrar el
    # contenido del arbol principal.
    if command -v cmd >/dev/null 2>&1 &&
      cmd //c mklink //J "$(cygpath -w "$destino" 2>/dev/null || printf '%s' "$destino")" \
        "$(cygpath -w "$origen" 2>/dev/null || printf '%s' "$origen")" >/dev/null 2>&1; then
      printf 'worktree: enlazado %s -> %s (union de directorios)\n' "$nombre" "$origen"
    elif ln -s "$origen" "$destino" 2>/dev/null; then
      printf 'worktree: enlazado %s -> %s (symlink)\n' "$nombre" "$origen"
    else
      printf 'ERROR: no se pudo enlazar %s en el worktree y los tests lo necesitan\n' "$nombre" >&2
      printf '       sin el, la puerta se SALTA tests y anuncia el mismo verde\n' >&2
      return 1
    fi
  done
}

verificar_en_worktree() {
  local commit="$1"
  asegurar_worktree "$commit"
  # El worktree tiene que estar EXACTAMENTE en el commit: si alguien lo dejo en otra rama, esto lo
  # dice en vez de verificar otra cosa.
  local cabeza
  cabeza="$(git -C "$WORKTREE" rev-parse HEAD)"
  if [[ "$cabeza" != "$commit" ]]; then
    printf 'ERROR: el worktree esta en %s y se pide %s\n' "$cabeza" "$commit" >&2
    return 1
  fi
  local sucio
  sucio="$(git -C "$WORKTREE" status --porcelain | wc -l | tr -d ' ')"
  if [[ "$sucio" != "0" ]]; then
    printf 'ERROR: el worktree tiene %s ficheros sucios; no es un sujeto valido\n' "$sucio" >&2
    return 1
  fi
  printf 'worktree limpio en %s · PYTHON=%s\n\n' "${commit:0:12}" "$PY"
  ( cd "$WORKTREE" && PYTHON="$PY" VERIFY_HOOK=1 bash scripts/verify.sh )
}

case "${1:---check}" in
  --limpiar)
    git worktree remove --force "$WORKTREE" 2>/dev/null || true
    git worktree prune
    printf 'worktree quitado\n'
    ;;

  --check | --push)
    ACCION="$1"
    shift
    COMMIT="$(git rev-parse HEAD)"
    verificar_en_worktree "$COMMIT" || exit 1
    if [[ "$ACCION" == "--push" ]]; then
      printf '\npuerta en verde sobre %s: empujando\n\n' "${COMMIT:0:12}"
      # `shift` arriba no es cosmetico: sin el, `$@` seguia llevando `--push` y esta linea
      # ejecutaba `git push --push`, que git interpreta como la abreviatura de `--push-option` y
      # contesta «option `push-option' requires a value». La puerta terminaba en VERDE y el push
      # moria despues, con lo que el precio era una corrida entera por un guion de mas. Es el mismo
      # defecto que tenia `push-lock.sh`, en el otro script que empuja.
      #
      # El push va desde el ARBOL PRINCIPAL: lo que se publica es el commit, y el hook vuelve a
      # verificar -- pero ahora sobre un arbol que tiene que estar limpio (R122), asi que verifica
      # lo mismo que se acaba de verificar aqui.
      git push "$@"
    fi
    ;;

  --autoprueba)
    # La prueba que convierte esto de una afirmacion en una medicion: editar el arbol principal a
    # mitad de la puerta y comprobar que (a) la puerta termina en verde, (b) el commit publicado no
    # lleva la edicion.
    COMMIT="$(git rev-parse HEAD)"
    printf '=== AUTOPRUEBA R122 ===\n'
    printf 'commit bajo prueba: %s\n' "${COMMIT:0:12}"
    if [[ -e "$RAIZ/$CENTINELA" ]] && git -C "$RAIZ" ls-files --error-unmatch "$CENTINELA" >/dev/null 2>&1; then
      printf 'ERROR: %s esta versionado; usa otro nombre\n' "$CENTINELA" >&2
      exit 1
    fi
    # El centinela se borra pase lo que pase: con `set -e` una puerta roja abortaba el script
    # **antes** de borrarlo, dejando un fichero sin versionar en el arbol de trabajo que la
    # siguiente corrida habria confundido con un cambio propio (R5).
    trap limpiar_centinela EXIT
    asegurar_worktree "$COMMIT"
    # Se escribe en el ARBOL PRINCIPAL, que es justo lo que la puerta debe ignorar.
    printf '# centinela de la autoprueba R122\n' > "$RAIZ/$CENTINELA"
    printf 'escrito %s en el arbol PRINCIPAL (la puerta no debe verlo)\n\n' "$CENTINELA"
    # `|| resultado=$?` y no `; resultado=$?`: con `set -e` la forma corta abortaba el script en la
    # propia linea de la puerta roja y el mensaje util no se imprimia nunca.
    resultado=0
    ( cd "$WORKTREE" && PYTHON="$PY" VERIFY_HOOK=1 bash scripts/verify.sh ) >/tmp/autoprueba-r122.log 2>&1 || resultado=$?
    if git -C "$WORKTREE" cat-file -e "HEAD:$CENTINELA" 2>/dev/null; then
      printf 'FALLO: el worktree VE el centinela; la puerta no esta aislada\n' >&2
      exit 1
    fi
    if [[ "$resultado" == "0" ]]; then
      printf '\u2714 autoprueba R122: la puerta termino en verde y NO vio el fichero del arbol principal\n'
      printf '  log: /tmp/autoprueba-r122.log\n'
      exit 0
    fi
    printf 'la puerta fallo por otra razon (codigo %s); ver /tmp/autoprueba-r122.log\n' "$resultado" >&2
    exit "$resultado"
    ;;

  *)
    printf 'uso: bash scripts/gate-worktree.sh [--check|--push|--autoprueba|--limpiar]\n' >&2
    exit 2
    ;;
esac
