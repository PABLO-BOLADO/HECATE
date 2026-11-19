#!/usr/bin/env bash
#
# HECATE · instalación del hook local `pre-push`.
#
# El hook hace dos cosas antes de cada `git push`:
#   · rechaza publicar una etiqueta de release `vX.Y.Z` que no apunte al commit
#     publicado (`origin/main`, o el `main` que va en ese mismo push);
#   · ejecuta scripts/verify.sh y aborta el envío si la verificación falla.
# Así la calidad se garantiza en la máquina del autor, sin depender de GitHub
# Actions ni de ningún servicio de CI en la nube.
#
# Uso:
#   ./scripts/install-hooks.sh            # instala (o reinstala) el hook
#   ./scripts/install-hooks.sh --force    # sobrescribe un pre-push ajeno (con copia)
#   ./scripts/install-hooks.sh --remove   # desinstala el hook
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  printf '✘ %s no es un repositorio git: ejecuta `git init` primero\n' "$ROOT_DIR" >&2
  exit 1
fi

# core.hooksPath tiene prioridad sobre .git/hooks; si está definido lo respetamos.
HOOKS_DIR="${HECATE_HOOKS_DIR:-$(git config --get core.hooksPath || true)}"
if [[ -z "$HOOKS_DIR" ]]; then
  HOOKS_DIR="$(git rev-parse --git-path hooks)"
fi
case "$HOOKS_DIR" in
  /* | [A-Za-z]:[\\/]*) : ;;
  *) HOOKS_DIR="$ROOT_DIR/$HOOKS_DIR" ;;
esac
HOOK_PATH="$HOOKS_DIR/pre-push"
FORCE=0
REMOVE=0

for argument in "$@"; do
  case "$argument" in
    --force | -f) FORCE=1 ;;
    --remove | -r) REMOVE=1 ;;
    --help | -h)
      sed -n '2,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      printf '✘ opción desconocida: %s (usa --help)\n' "$argument" >&2
      exit 1
      ;;
  esac
done

mkdir -p "$HOOKS_DIR"

if [[ "$REMOVE" -eq 1 ]]; then
  if [[ -f "$HOOK_PATH" ]] && grep -q "HECATE pre-push" "$HOOK_PATH"; then
    rm -f "$HOOK_PATH"
    printf '✔ hook pre-push de HECATE eliminado (%s)\n' "$HOOK_PATH"
  else
    printf '· no hay hook de HECATE que eliminar en %s\n' "$HOOK_PATH"
  fi
  exit 0
fi

if [[ -f "$HOOK_PATH" ]] && ! grep -q "HECATE pre-push" "$HOOK_PATH"; then
  if [[ "$FORCE" -ne 1 ]]; then
    printf '✘ ya existe un hook pre-push ajeno en %s\n' "$HOOK_PATH" >&2
    printf '  vuelve a ejecutar con --force para guardarlo como pre-push.bak\n' >&2
    exit 1
  fi
  cp "$HOOK_PATH" "$HOOK_PATH.bak"
  printf '· hook anterior guardado en %s.bak\n' "$HOOK_PATH"
fi

cat >"$HOOK_PATH" <<'HOOK'
#!/usr/bin/env bash
# HECATE pre-push · verificación local obligatoria antes de publicar.
# Generado por scripts/install-hooks.sh — no editar a mano.
#
# Hace dos cosas, en este orden:
#   1. Rechaza publicar una etiqueta de release (vX.Y.Z) que no apunte al commit
#      publicado. Es el fallo de la v2.0.0: la etiqueta se puso sobre `HEAD` cuando
#      `HEAD` llevaba tres commits ajenos por delante de `origin/main`. En aquel
#      momento el único guardián era `scripts/tag-release.sh`, que hay que recordar
#      ejecutar; el hook no se puede olvidar.
#   2. Ejecuta `scripts/verify.sh` y aborta si algo falla.
set -Eeuo pipefail

ROOT_DIR="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT_DIR"

# stdin se lee UNA sola vez y se guarda: lo necesitan el guardián de etiquetas y el cálculo
# de qué planos ha tocado el push, y un flujo no se puede leer dos veces. Olvidar esto deja
# al segundo consumidor con una entrada vacía que parece "no hay nada que verificar".
ENTRADA="$(mktemp)"
trap 'rm -f "$ENTRADA"' EXIT
cat >"$ENTRADA"

# --- 1. la etiqueta de release tiene que ser el commit publicado -------------------
# La lógica vive en scripts/tag-guard.sh, que se puede probar por separado: recibe por
# stdin las mismas líneas que git pasa a este hook.
if [[ ! -x "$ROOT_DIR/scripts/tag-guard.sh" ]]; then
  printf '✘ falta scripts/tag-guard.sh ejecutable en %s\n' "$ROOT_DIR" >&2
  printf '  ejecuta: chmod +x scripts/tag-guard.sh\n' >&2
  exit 1
fi
"$ROOT_DIR/scripts/tag-guard.sh" <"$ENTRADA" || exit 1

if [[ ! -x "$ROOT_DIR/scripts/verify.sh" ]]; then
  printf '✘ no se encuentra scripts/verify.sh ejecutable en %s\n' "$ROOT_DIR" >&2
  printf '  ejecuta: chmod +x scripts/verify.sh scripts/install-hooks.sh\n' >&2
  exit 1
fi

# --- 1b. lo que se verifica tiene que ser lo que se publica (R122) --------------------
# `verify.sh` corre sobre `$ROOT_DIR`, que es el **árbol de trabajo**. Mientras ese árbol
# tenga cambios sin commitear, la puerta verifica contenido que no viaja en el push, y el
# verde certifica otra cosa. `scripts/gate-worktree.sh` ya demuestra el aislamiento por
# arriba, pero un push lanzado a mano --sin pasar por el worktree-- llegaba hasta aquí.
#
# Se cierra con la comprobación más barata que lo hace imposible: si el árbol no está
# limpio, el árbol **no es** el commit y el hook se niega. No se arregla moviendo la
# verificación a un worktree desde el hook porque `gate-worktree.sh --push` empuja desde
# aquí y el hook volvería a crearlo: sería recursivo. Y no se debilita nada: R5 ya exige
# el árbol limpio antes de codificar; esto lo convierte en condición de publicación.
if [[ -n "$(git status --porcelain 2>/dev/null)" ]]; then
  printf '\n✘ el árbol de trabajo tiene cambios sin commitear (R122)\n' >&2
  printf '  la puerta verificaría el árbol, no el commit que se publica.\n' >&2
  printf '  cambios:\n' >&2
  git status --porcelain >&2
  printf '  commitea o descarta antes de publicar:\n' >&2
  printf '    bash scripts/preflight.sh && git commit -F "$(mktemp)" -- <rutas>\n' >&2
  exit 1
fi
printf 'árbol limpio en %s: la puerta verifica el commit que se publica\n' \
  "$(git rev-parse --short HEAD 2>/dev/null || printf 'sin-git')"

# --- 2. qué planos ha tocado este push ------------------------------------------------
# Verificar los dos planos en cada push significa recompilar Rust para publicar un cambio
# de una coma en un `.md`. Eso es pagar por una garantía que ya se pagó: si el push no
# toca `crates/`, el árbol de Rust es el mismo que ya pasó estas puertas.
#
# El cálculo es deliberadamente **conservador**: ante la duda se verifica. Un fichero que
# no case con ningún patrón —o un `git diff` que falle— deja los dos planos encendidos.
SKIP_RUST=0
SKIP_PYTHON=0
planos=""
while read -r _local_ref local_sha _remote_ref remote_sha; do
  [[ -n "${local_sha:-}" ]] || continue
  # Un borrado (sha local a ceros) no tiene árbol que verificar.
  [[ "$local_sha" =~ ^0+$ ]] && continue
  if [[ -z "${remote_sha:-}" || "$remote_sha" =~ ^0+$ ]]; then
    # Referencia nueva: sin base con la que comparar se verifica todo.
    planos="?"
    break
  fi
  cambios="$(git diff --name-only "$remote_sha" "$local_sha" 2>/dev/null)" ||
    cambios="?"
  planos="$planos $cambios"
done <"$ENTRADA"

if [[ "$planos" != *"?"* && -n "${planos// /}" ]]; then
  SKIP_RUST=1
  SKIP_PYTHON=1
  for ruta in $planos; do
    case "$ruta" in
      crates/* | Cargo.toml | Cargo.lock | rust-toolchain* | .cargo/* | proto/*)
        SKIP_RUST=0
        ;;
    esac
    case "$ruta" in
      python/* | tests/python/* | pyproject.toml | proto/* | requirements*.txt | scripts/*.py)
        SKIP_PYTHON=0
        ;;
    esac
  done
  # El instrumento que mide no se valida a sí mismo: si cambia un guarda o el propio
  # `verify.sh`, se vuelve a medir todo.
  for ruta in $planos; do
    case "$ruta" in
      scripts/* | .github/* | justfile)
        SKIP_RUST=0
        SKIP_PYTHON=0
        ;;
    esac
  done
fi

if [[ "$SKIP_PYTHON" == "1" ]]; then
  printf '▶ el push no toca el plano de datos: se omite (python/, tests/python/, scripts/*.py)\n'
fi
if [[ "$SKIP_RUST" == "1" ]]; then
  printf '▶ el push no toca el plano de control: se omite (crates/, Cargo.*)\n'
fi

# --- 3. which gate ------------------------------------------------------------------------
# Two questions, two gates (see scripts/gate.sh):
#
#   scripts/gate.sh     does the product work?            every push
#   scripts/verify.sh   do the documents tell the truth?   a release tag, or HECATE_GATE=full
#
# Until now every push ran `verify.sh`: 197 steps, about a dozen of them about the product,
# some 65 minutes. A push of product code waited on tables and counts, and work drifted to
# whatever kept the tables green. A release still answers for its documents: pushing a tag
# `vX.Y.Z` runs the full gate, and so does any push made with HECATE_GATE=full.
GATE="product"
if [[ "${HECATE_GATE:-}" == "full" ]] || grep -qE 'refs/tags/v[0-9]' "$ENTRADA"; then
  GATE="full"
fi

if [[ "$GATE" == "full" ]]; then
  printf '▶ HECATE pre-push: full gate (scripts/verify.sh)...\n'
  if ! SKIP_PYTHON="$SKIP_PYTHON" SKIP_RUST="$SKIP_RUST" VERIFY_HOOK=1 \
    "$ROOT_DIR/scripts/verify.sh"; then
    printf '\n✘ verificación local fallida: push abortado.\n' >&2
    printf '  corrige los errores o usa `git push --no-verify` (no recomendado).\n' >&2
    exit 1
  fi
else
  printf '▶ HECATE pre-push: product gate (scripts/gate.sh)...\n'
  if ! SKIP_PYTHON="$SKIP_PYTHON" SKIP_RUST="$SKIP_RUST" bash "$ROOT_DIR/scripts/gate.sh"; then
    printf '\n✘ the product gate failed: push aborted.\n' >&2
    exit 1
  fi
fi
printf '✔ verificación local superada: push autorizado.\n'
HOOK

chmod +x "$HOOK_PATH"
chmod +x "$ROOT_DIR/scripts/verify.sh" "$ROOT_DIR/scripts/gate.sh" 2>/dev/null || true

printf '✔ hook pre-push instalado en %s\n' "$HOOK_PATH"
printf '  cada `git push` ejecutará scripts/gate.sh; una etiqueta vX.Y.Z, scripts/verify.sh\n'
