# justfile — superficie de tareas de HECATE
#
# Un solo punto de entrada para todo lo que se hace a mano en este repositorio:
# verificar, medir, empaquetar. `just check` es el equivalente de la verificación que
# exige el hook `pre-push`, ejecutable en cualquier máquina sin CI en la nube.
#
# Por qué just y no Make: las recetas de Make exigen tabuladores, la expansión de
# variables es textual (una errata se convierte en otra orden distinta) y en Windows
# obliga a tener `make`. just valida la sintaxis al arrancar, lista las recetas con su
# descripción y funciona igual en PowerShell y en sh.
#
# Uso:
#   just                # = just check
#   just --list         # recetas disponibles
#   just doctor         # qué herramientas hay en esta máquina

set shell := ["sh", "-uc"]
set windows-shell := ["powershell.exe", "-NoProfile", "-Command"]

# Intérprete de Python del entorno virtual del repositorio.
py := if os() == "windows" { ".venv\\Scripts\\python.exe" } else { ".venv/bin/python" }

# bash para los scripts .sh. En unix está en el PATH. En Windows lo instala Git for
# Windows en su propio árbol y NO lo expone, así que se usa su ruta canónica. No se
# resuelve buscando `bash` en el PATH a propósito: con WSL instalado, `bash` apunta a
# un intérprete Linux que no puede ejecutar rutas de Windows y el fallo sería
# desconcertante. Si Git está en otra ruta, `just doctor` lo dice.
bash_bin := if os() == "windows" { "C:\\Program Files\\Git\\bin\\bash.exe" } else { "bash" }

# Atajo de `just check`: lo que se ejecuta antes de cada commit.
default: check

# --- verificación -----------------------------------------------------------

# Verificación completa de código: lint + test.
check: lint test

# Lint de los dos planos. Falla ante cualquier aviso.
lint:
    cargo fmt --all -- --check
    cargo clippy --workspace --all-targets -- -D warnings
    {{py}} -m ruff check --no-fix .
    {{py}} -m ruff format --check .
    {{py}} -m mypy
    @echo "OK: lint"

# Tests de los dos planos.
test:
    cargo test --workspace
    {{py}} -m pytest -q
    @echo "OK: test"

# Auditoría completa del repositorio: versión, andamiaje, llms.txt y verify.sh.
audit:
    {{py}} scripts/check_versions.py
    & "{{bash_bin}}" scripts/check_scaffolding.sh
    & "{{bash_bin}}" scripts/check_llms_txt.sh
    & "{{bash_bin}}" scripts/verify.sh

# Verificación íntegra con scripts/verify.sh (el mismo que el hook pre-push).
verify:
    & "{{bash_bin}}" scripts/verify.sh

# Comprueba que Cargo.toml, CHANGELOG.md y CITATION.cff declaran la misma versión.
versions:
    {{py}} scripts/check_versions.py

# Auditoría de enlaces públicos desde una sesión NO autenticada (requiere red).
links:
    {{py}} scripts/check_hosting_links.py

# --- construcción y empaquetado ---------------------------------------------

# Build de release del plano de control.
build:
    cargo build --release --workspace
    @echo "OK: target/release/hecate-node"

# Rueda del plano de datos. El paquete es Python puro (hatchling, sin PyO3), así que
# no se usa maturin: `maturin build` solo aplica a extensiones de Rust expuestas a
# Python, y aquí no hay ninguna. La versión se lee de Cargo.toml.
wheel:
    {{py}} -m pip wheel . --no-deps --wheel-dir dist
    @echo "OK: dist/"

# --- medición ---------------------------------------------------------------

# El binario de release es obligatorio: en debug el benchmark de cómputo da ~70x
# menos GFLOPS y el tier del nodo sale mal clasificado. `bench` y `profile` se niegan
# a ejecutarse en debug salvo que se pase --allow-debug.

# Perfila esta máquina y guarda el perfil con procedencia por campo.
profile:
    cargo build --release -p hecate_node
    cargo run --release -p hecate_node -- profile --out docs/benchmarks/hardware-local.json

# Mide la garantía de convivencia con el host (CPU/RAM y latencia bajo carga).
guarantee seconds="25":
    cargo build --release -p hecate_node
    pwsh -NoProfile -File scripts/measure-host-guarantee.ps1 -Seconds {{seconds}} -Out docs/benchmarks/host-guarantee.json

# Benchmark del pipeline contra el plano de datos simulado.
bench requests="400":
    cargo build --release -p hecate_node
    cargo run --release -p hecate_node -- bench --mock --nodes 3 --requests {{requests}} --concurrency 1,8,32

# --- mantenimiento ----------------------------------------------------------

# Regenera el fixture de paridad de cuantización y comprueba que quedó al día.
fixture:
    {{py}} scripts/emit_quant_fixture.py
    {{py}} scripts/emit_quant_fixture.py --check

# Regenera los stubs de gRPC de Python a partir del .proto.
proto:
    & "{{bash_bin}}" scripts/gen-proto.sh

# Instala los hooks de git (pre-push → scripts/verify.sh).
hooks:
    & "{{bash_bin}}" scripts/install-hooks.sh

# Limpia artefactos de build. No toca código ni documentos.
clean:
    cargo clean
    @echo "OK: target/ limpio"

# Qué hay instalado en esta máquina y qué falta.
doctor:
    @echo "--- herramientas"
    cargo --version
    rustc --version
    just --version
    {{py}} --version
    git --version
    @echo "--- bash para los scripts .sh"
    & "{{bash_bin}}" --version
