#!/usr/bin/env bash
#
# Auditoría de deuda residual: diez detecciones, ninguna corrección.
#
# # Qué es y qué no es
#
# Es un **inventario**, no una compuerta. Siempre sale con código 0 y no está enganchado a
# `just audit`: su función es producir la lista de lo que hay que arreglar, y un detector que
# rompe la verificación acaba desactivándose. Lo que sí hace es negarse a callar: cada
# detección imprime lo que encuentra o dice explícitamente «ninguno».
#
# # Por qué estas diez y no otras
#
# Las siete primeras son fallos que ya han ocurrido en este proyecto al menos una vez: un
# `TODO` que se quedó tres fases, un `unwrap` en el camino caliente que solo aparecía bajo
# carga, un `#[allow]` sin razón que nadie se atrevió a tocar, enlaces a Codeberg que no
# resolvían, cifras escritas a mano que derivaron, clases CSS usadas y no definidas, y
# enlaces internos rotos tras un renombrado. Las tres últimas son de coherencia del árbol.
#
# # Uso
#
#   bash scripts/audit-residual.sh
#   just audit-residual
#
# Código de salida: 0 siempre. Si quieres una compuerta, usa `just audit`.

set -uo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Exclusiones comunes. `.venv` y `target` no son código del proyecto; `vendor` no existe hoy
# pero se excluye para que el día que aparezca no llene la salida.
GREP_OPTS=(
    --exclude-dir=target
    --exclude-dir=.git
    --exclude-dir=node_modules
    --exclude-dir=vendor
    --exclude-dir=.venv
    --exclude-dir=__pycache__
    --exclude-dir=.mypy_cache
    --exclude-dir=.ruff_cache
    --exclude-dir=.pytest_cache
)

# Intérprete de Python: el del venv si está, si no el del PATH.
PY=""
for candidate in ".venv/Scripts/python.exe" ".venv/bin/python" "python3" "python"; do
    if [[ -x "$candidate" ]] || command -v "$candidate" >/dev/null 2>&1; then
        PY="$candidate"
        break
    fi
done

heading() {
    printf '\n=== %s ===\n' "$1"
}

nothing() {
    printf 'ninguno\n'
}

# ------------------------------------------------------------------ 1. marcadores de deuda
# Se buscan las formas **convencionales**, `TODO:` y compañía, y no la palabra suelta. La
# palabra suelta casa con la prosa que habla de ellos —este mismo fichero, un comentario que
# explica la política— y una detección que grita en falso se acaba ignorando.
heading "1. Marcadores de deuda en código (TODO: / FIXME: / XXX: / HACK: / WORKAROUND:)"
found=$(
    grep -rn "${GREP_OPTS[@]}" -E '\b(TODO|FIXME|XXX|HACK|WORKAROUND):' \
        --exclude='audit-residual.sh' \
        crates/ python/ tests/ scripts/ 2>/dev/null
)
if [[ -n "$found" ]]; then
    printf '%s\n' "$found"
    printf 'total: %s\n' "$(printf '%s\n' "$found" | wc -l | tr -d ' ')"
else
    nothing
fi

# ------------------------------------------------------- 2. unwrap en los caminos calientes
# `unwrap` en el bucle de red, el router o el orquestador convierte un error recuperable en
# un pánico. Se descartan los que están por debajo del primer `#[cfg(test)]` del fichero, que
# es el límite habitual entre código de producción y tests. Si el atributo va indentado —un
# módulo de test anidado— la heurística no lo verá, y por eso el mensaje dice «candidatas».
heading "2. unwrap() en los caminos calientes, por encima del primer #[cfg(test)]"
found=$(
    find crates/core/mesh-worker-net/src crates/core/mesh-router/src \
        crates/core/mesh-orchestrator/src -name '*.rs' -type f -print0 2>/dev/null |
        xargs -0 awk '
            FNR == 1 { split_at = 0 }
            /^#\[cfg\(test\)\]/ && split_at == 0 { split_at = FNR }
            /\.unwrap\(\)/ {
                if (split_at == 0 || FNR < split_at) {
                    printf "%s:%d:%s\n", FILENAME, FNR, $0
                }
            }
        '
)
if [[ -n "$found" ]]; then
    printf '%s\n' "$found"
    printf 'total: %s candidatas\n' "$(printf '%s\n' "$found" | wc -l | tr -d ' ')"
else
    nothing
fi

# --------------------------------------------------- 3. #[allow] sin justificación cercana
# La regla del proyecto es que ningún `#[allow]` va sin razón escrita. Se acepta la razón en
# la misma línea o en las tres anteriores, que es donde cabe un comentario de bloque.
#
# `FNR` y no `NR`: `NR` acumula entre ficheros y producía números de línea imposibles
# (un `assign.rs:11543` en un fichero de 600 líneas). Un informe con líneas falsas hace
# perder más tiempo del que ahorra.
heading "3. #[allow(...)] sin justificación en las tres líneas anteriores"
found=$(
    find crates -name '*.rs' -type f -print0 2>/dev/null |
        xargs -0 awk '
            {
                line[FNR % 4] = $0
                if ($0 ~ /#\[allow\(/) {
                    justified = 0
                    if ($0 ~ /\/\//) { justified = 1 }
                    for (i = 1; i <= 3; i++) {
                        previous = line[(FNR - i) % 4]
                        if (previous ~ /\/\//) { justified = 1 }
                    }
                    if (!justified) { printf "%s:%d:%s\n", FILENAME, FNR, $0 }
                }
            }
        '
)
if [[ -n "$found" ]]; then
    printf '%s\n' "$found"
    printf 'total: %s\n' "$(printf '%s\n' "$found" | wc -l | tr -d ' ')"
else
    nothing
fi

# ----------------------------------------------------------- 4. referencias a otras forjas
heading "4. Referencias a Codeberg (no debería haber ninguna URL)"
found=$(grep -rn "${GREP_OPTS[@]}" -i 'codeberg' . 2>/dev/null | grep -v 'docs/audit/' | grep -v 'docs/hosting.md')
urls=$(grep -rn "${GREP_OPTS[@]}" 'codeberg\.' . 2>/dev/null | grep -v 'docs/audit/')
if [[ -n "$urls" ]]; then
    printf 'URLs a Codeberg (esto sí es un fallo):\n%s\n' "$urls"
else
    printf 'URLs a Codeberg: ninguna\n'
fi
if [[ -n "$found" ]]; then
    printf 'menciones en prosa (aceptables si explican por qué no se usa):\n%s\n' "$found"
fi

# ---------------------------------------------------- 5. versiones antiguas en lo canónico
# Se exige la `v` delante. Sin ella, el patrón marcaba `127.0.0.1` del README y el
# `cff-version: 1.2.0` de `CITATION.cff`, que no son versiones del proyecto. Las etiquetas
# del proyecto se escriben con `v`, así que exigirla no pierde nada real.
heading "5. Etiquetas de versión que no son la actual en los ficheros canónicos"
CURRENT="$(sed -n '/^\[workspace\.package\]/,/^\[/p' Cargo.toml | grep -m1 '^version' | cut -d'"' -f2)"
printf 'versión actual: %s\n' "$CURRENT"
found=$(
    grep -rnoE '\bv[0-9]+\.[0-9]+\.[0-9]+\b' \
        README.md llms.txt .well-known/ai.txt CITATION.cff site/index.html 2>/dev/null |
        grep -v "$CURRENT" ||
        true
)
if [[ -n "$found" ]]; then
    printf '%s\n' "$found"
    printf 'total: %s (comprobar si son citas históricas o deriva)\n' \
        "$(printf '%s\n' "$found" | wc -l | tr -d ' ')"
else
    nothing
fi

# ------------------------------------------------------------ 6. coherencia de las métricas
heading "6. Cifras de la documentación frente a examples/metrics.json"
if [[ -n "$PY" && -f "scripts/check_metrics.py" ]]; then
    "$PY" scripts/check_metrics.py 2>&1 || printf 'hay discrepancias (ver arriba)\n'
else
    printf 'no se pudo ejecutar: falta el intérprete o el script\n'
fi

# ------------------------------------------------------------------- 7. clases CSS huérfanas
heading "7. Clases del HTML sin regla CSS"
if [[ -n "$PY" && -f "scripts/check-css-classes.py" ]]; then
    "$PY" scripts/check-css-classes.py 2>&1 || printf 'hay clases huérfanas (ver arriba)\n'
else
    printf 'no se pudo ejecutar: falta el intérprete o el script\n'
fi

# ---------------------------------------------------------------- 8. enlaces internos rotos
heading "8. Enlaces internos del repositorio"
if [[ -n "$PY" && -f "scripts/check_hosting_links.py" ]]; then
    "$PY" scripts/check_hosting_links.py --offline 2>&1 || printf 'hay enlaces rotos (ver arriba)\n'
else
    printf 'no se pudo ejecutar: falta el intérprete o el script\n'
fi

# --------------------------------------------------- 9. documentos no indexados en llms.txt
heading "9. Documentos de docs/ frente a los indexados en llms.txt"
DOCS_TOTAL=$(git ls-files 'docs/*.md' 'docs/**/*.md' 2>/dev/null | sort -u | grep -c . || true)
INDEXED=$(grep -oE 'docs/[A-Za-z0-9_./-]+\.md' llms.txt 2>/dev/null | sort -u | wc -l | tr -d ' ')
printf 'docs totales: %s\n' "$DOCS_TOTAL"
printf 'referenciados en llms.txt: %s\n' "$INDEXED"
printf 'sin referenciar:\n'
missing=0
while IFS= read -r doc; do
    [[ -n "$doc" ]] || continue
    if ! grep -qF "$doc" llms.txt 2>/dev/null; then
        printf '  · %s\n' "$doc"
        missing=$((missing + 1))
    fi
done < <(git ls-files 'docs/*.md' 'docs/**/*.md' 2>/dev/null | sort -u)
[[ "$missing" -gt 0 ]] || printf '  ninguno\n'

# ------------------------------------------------------------------------- 10. estado ADRs
heading "10. ADRs presentes"
adr_missing=0
for adr in \
    docs/adr/0001-acceleration-ratio.md \
    docs/adr/0002-host-guarantee.md \
    docs/adr/0003-halda-scheduling.md \
    docs/adr/0004-backend-federation.md \
    docs/adr/0005-moe-sharding.md \
    docs/adr/0006-telomerase.md \
    docs/adr/0007-growth.md \
    docs/adr/0008-transport.md
do
    if [[ -f "$adr" ]]; then
        printf '  presente  %s\n' "$adr"
    else
        printf '  FALTA     %s\n' "$adr"
        adr_missing=$((adr_missing + 1))
    fi
done
printf 'faltan %s ADR(s). Los 0001 y 0002 existen; los 0003–0008 corresponden a fases no ejecutadas.\n' "$adr_missing"

printf '\n=== fin · inventario completo, nada corregido ===\n'
printf 'la clasificación por severidad vive en docs/audit/residual-2026-10-23.md\n'
exit 0
