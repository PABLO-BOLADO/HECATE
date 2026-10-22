#!/usr/bin/env bash
#
# HECATE · comprobación del andamiaje del repositorio.
#
# Verifica que el repositorio contiene lo que dice contener: los ficheros de política
# y de visibilidad existen, no son esqueletos vacíos, y las recetas del justfile que
# promete la documentación están realmente declaradas.
#
# No compila ni ejecuta tests: eso es `scripts/verify.sh`. Este script tarda milisegundos
# y se puede correr en cualquier momento.
#
# Uso:
#   bash scripts/check-scaffolding.sh
#
# Código de salida: 0 si todo está, 1 si falta algo.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Ficheros de política y visibilidad. Se exige un tamaño mínimo distinto por tipo: un
# marcador de posición de tres líneas no es documentación.
REQUIRED_FILES=(
  "CONTRIBUTING.md:1200"
  "CHANGELOG.md:800"
  "CITATION.cff:200"
  "llms.txt:800"
  ".well-known/ai.txt:200"
  "justfile:400"
  "docs/scm.md:1200"
  "docs/hosting.md:1200"
  "docs/performance/hot-paths.md:1200"
)

# Recetas que la documentación promete. Si alguien renombra una, la promesa deja de ser
# cierta sin que nada falle.
REQUIRED_RECIPES=(
  "check"
  "lint"
  "test"
  "audit"
  "build"
  "verify"
  "doctor"
  "versions"
  "links"
)

# Marcadores de trabajo sin terminar. Cero stubs es una restricción dura del proyecto:
# un TODO en la documentación de política es deuda disfrazada de entrega.
FORBIDDEN_MARKERS=(
  "TODO_PROMPT"
  "FIXME_PROMPT"
  "PLACEHOLDER"
  "XXX_RELLENAR"
)

missing=0

printf 'andamiaje · ficheros obligatorios\n'
for entry in "${REQUIRED_FILES[@]}"; do
  file="${entry%%:*}"
  minimum="${entry##*:}"
  if [[ ! -f "$file" ]]; then
    printf '  x falta %s\n' "$file" >&2
    missing=1
    continue
  fi
  size=$(wc -c <"$file" | tr -d '[:space:]')
  if [[ "$size" -lt "$minimum" ]]; then
    printf '  x %s tiene %s bytes (< %s): parece un esqueleto vacío\n' \
      "$file" "$size" "$minimum" >&2
    missing=1
    continue
  fi
  printf '  . %-38s %6s bytes\n' "$file" "$size"
done

printf '\nandamiaje · recetas del justfile\n'
if [[ ! -f "justfile" ]]; then
  printf '  x falta el justfile\n' >&2
  missing=1
else
  for recipe in "${REQUIRED_RECIPES[@]}"; do
    # Una receta se declara al principio de línea: "nombre:" o "nombre params:".
    if grep -qE "^${recipe}([[:space:]][^:]*)?:" justfile; then
      printf '  . receta %s\n' "$recipe"
    else
      printf '  x el justfile no declara la receta %s\n' "$recipe" >&2
      missing=1
    fi
  done
fi

printf '\nandamiaje · sin marcadores de trabajo sin terminar\n'
# Se buscan solo ficheros RASTREADOS por git: `git ls-files` ya excluye target/, .venv/ y
# todo lo que esté en .gitignore, así que el chequeo tarda milisegundos en vez de recorrer
# decenas de miles de artefactos de build. Se excluye este propio script, que contiene los
# marcadores como literales de la lista.
mapfile -t tracked_files < <(git ls-files -- '*.md' '*.txt' '*.cff' 'justfile' |
  grep -v '^scripts/check-scaffolding\.sh$' || true)

found_marker=0
for marker in "${FORBIDDEN_MARKERS[@]}"; do
  if ((${#tracked_files[@]} == 0)); then
    break
  fi
  while IFS= read -r hit; do
    [[ -z "$hit" ]] && continue
    printf '  x marcador %s en %s\n' "$marker" "$hit" >&2
    found_marker=1
  done < <(grep -l -- "$marker" "${tracked_files[@]}" 2>/dev/null || true)
done
if [[ "$found_marker" -eq 0 ]]; then
  printf '  . ninguno\n'
else
  missing=1
fi

printf '\nandamiaje · segmentación del workspace\n'
for directory in "crates/core" "crates/experimental"; do
  if [[ -d "$directory" ]]; then
    printf '  . %s\n' "$directory"
  else
    printf '  x falta %s\n' "$directory" >&2
    missing=1
  fi
done
if grep -q '^members = \[' Cargo.toml && grep -q '"crates/core/' Cargo.toml; then
  printf '  . el workspace declara los crates de crates/core\n'
else
  printf '  x el workspace no apunta a crates/core\n' >&2
  missing=1
fi

if [[ "$missing" -ne 0 ]]; then
  printf '\nandamiaje incompleto\n' >&2
  exit 1
fi
printf '\nandamiaje completo\n'
