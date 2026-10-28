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
#      `HEAD` llevaba tres commits del sitio por delante de `origin/main`. En aquel
#      momento el único guardián era `scripts/tag-release.sh`, que hay que recordar
#      ejecutar; el hook no se puede olvidar.
#   2. Ejecuta `scripts/verify.sh` y aborta si algo falla.
set -Eeuo pipefail

ROOT_DIR="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT_DIR"

# --- 1. la etiqueta de release tiene que ser el commit publicado -------------------
# La lógica vive en scripts/tag-guard.sh, que se puede probar por separado: recibe por
# stdin las mismas líneas que git pasa a este hook.
if [[ ! -x "$ROOT_DIR/scripts/tag-guard.sh" ]]; then
  printf '✘ falta scripts/tag-guard.sh ejecutable en %s\n' "$ROOT_DIR" >&2
  printf '  ejecuta: chmod +x scripts/tag-guard.sh\n' >&2
  exit 1
fi
"$ROOT_DIR/scripts/tag-guard.sh" || exit 1

if [[ ! -x "$ROOT_DIR/scripts/verify.sh" ]]; then
  printf '✘ no se encuentra scripts/verify.sh ejecutable en %s\n' "$ROOT_DIR" >&2
  printf '  ejecuta: chmod +x scripts/verify.sh scripts/install-hooks.sh\n' >&2
  exit 1
fi

printf '▶ HECATE pre-push: ejecutando verificación local...\n'
if ! "$ROOT_DIR/scripts/verify.sh"; then
  printf '\n✘ verificación local fallida: push abortado.\n' >&2
  printf '  corrige los errores o usa `git push --no-verify` (no recomendado).\n' >&2
  exit 1
fi
printf '✔ verificación local superada: push autorizado.\n'
HOOK

chmod +x "$HOOK_PATH"
chmod +x "$ROOT_DIR/scripts/verify.sh" 2>/dev/null || true

printf '✔ hook pre-push instalado en %s\n' "$HOOK_PATH"
printf '  cada `git push` ejecutará scripts/verify.sh\n'
