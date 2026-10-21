# Verificación local

HECATE **no usa CI en la nube**. No hay `.github/workflows/`, ni CircleCI, ni GitLab CI.
La calidad se garantiza en la máquina de quien escribe el código, con dos scripts del
repositorio.

## 1. Por qué

| Motivo | Detalle |
| --- | --- |
| **Soberanía** | El criterio de calidad es un fichero del repositorio, auditable y versionado. |
| **Coste cero** | Sin minutos de CI, sin cuotas, sin runners que cambian de versión sin avisar. |
| **Independencia** | Migrar el proyecto a otro *forge* no obliga a reescribir la verificación. |
| **Reproducibilidad** | `pyproject.toml` fija ruff/mypy/pytest y `Cargo.toml` fija los lints de Rust. |
| **Cobertura de la arquitectura real** | Al ser un sistema híbrido, la verificación cubre **los dos planos**: si solo se verificara Python, el código más crítico (el bucle de red en Rust) quedaría sin red. |

La contrapartida aceptada: no hay una "insignia verde" pública generada por un servicio
externo. La insignia del README es un SVG local (`docs/badges/local-verify.svg`) que
documenta el modelo elegido, no un semáforo remoto.

## 2. Requisitos

### Plano de datos (Python)

- Python 3.10 o superior.
- Dependencias de desarrollo:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

`[dev]` instala `ruff`, `mypy`, `pytest`, `pytest-cov` y `grpcio-tools`.

### Plano de control (Rust)

- Rust **1.88** o superior (edición 2024; lo exige `tonic-prost` 0.14).

```bash
# Windows: target GNU + linker de MinGW, sin Visual Studio
winget install Rustlang.Rustup
rustup default stable-x86_64-pc-windows-gnu
winget install BrechtSanders.WinLibs.POSIX.MSVCRT

# Linux / macOS
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
```

Si no tienes toolchain Rust, `SKIP_RUST=1 ./scripts/verify.sh` ejecuta solo el plano de
datos (útil para editar documentación o el modelo). El hook `pre-push` **no** lo salta.

## 3. `scripts/verify.sh`

```bash
./scripts/verify.sh
```

Diez pasos, en orden y con aborto al primer fallo:

| # | Comando real | Qué se comprueba | Cómo se arregla |
| --- | --- | --- | --- |
| 1 | `python -m ruff check --no-fix .` | Lint de Python: imports muertos, comparaciones sospechosas, complejidad. | `python -m ruff check --fix .` |
| 2 | `python -m ruff format --check .` | Formato de Python estable. | `python -m ruff format .` |
| 3 | `python -m mypy` | Tipado estricto de `src/hecate`. | Corregir anotaciones; no añadir `# type: ignore` sin motivo. |
| 4 | `python -m pytest --cov=hecate --cov-fail-under=70` | Comportamiento + cobertura mínima del plano de datos. | Añadir tests; nunca bajar el umbral sin justificarlo. |
| 5 | `bash scripts/gen-proto.sh --check` | Los stubs de Python coinciden con el `.proto`. | `bash scripts/gen-proto.sh` |
| 6 | `cargo fmt --all -- --check` | Formato de Rust. | `cargo fmt --all` |
| 7 | `cargo clippy --workspace --all-targets --locked -- -D warnings` | Lints del workspace con warnings como error. | Corregir el aviso; no silenciarlo sin justificar el `#[allow]`. |
| 8 | `cargo test --workspace --locked` | Tests de unidad, integración y *doctests*. | Corregir el test o el código, nunca ambos a la vez. |
| 9 | `cargo build --release -p hecate_node` | El binario compila y enlaza con el linker de GNU. | Revisar el toolchain (ver §2). |
| 10 | comprobación de docs | `README.md`, `docs/*.md` y `docs/benchmarks/` existen y superan `MIN_DOC_BYTES`. | Escribir documentación real, no esqueletos. |

Los lints de Rust no son opcionales: el workspace declara
`[workspace.lints.rust] unsafe_code = "forbid", missing_docs = "deny"` y
`[workspace.lints.clippy] all = "deny"`. Un `#[allow]` sin justificación se detecta en
revisión.

Salida esperada:

```text
HECATE · verificación local
  raíz:   /ruta/a/HECATE
  rama:   main
  commit: 1a2b3c4
  python: .venv/bin/python (Python 3.14.6)
  cargo:  cargo (cargo 1.99.1 (5f94df478 2026-08-27))

[1/10] ruff check · lint del plano de datos
  ✔ sin avisos de lint
...
[5/10] contrato Protobuf · stubs de Python alineados con proto/
  ✔ los stubs generados coinciden con proto/hecate/mesh/v1/dataplane.proto
[6/10] cargo fmt --check · formato de Rust
  ✔ formato consistente
[7/10] cargo clippy · lints del workspace (warnings = error)
  ✔ clippy limpio
[8/10] cargo test · suite del plano de control (Rust + Tokio)
  ✔ tests de Rust en verde
[9/10] cargo build --release · binario hecate-node
  ✔ binario de release compilado y enlazado
[10/10] documentación · README y docs

TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados
la rama puede publicarse (hook pre-push satisfecho)
```

### Variables de entorno

| Variable | Por defecto | Uso |
| --- | --- | --- |
| `PYTHON` | autodetección (`.venv`, `python3`, `python`) | Forzar un intérprete concreto. |
| `CARGO` | `cargo` (con `~/.cargo/bin` añadido al `PATH`) | Forzar un `cargo` concreto. |
| `COVERAGE_MIN` | `70` | Umbral de cobertura exigido por pytest. |
| `MIN_DOC_BYTES` | `200` | Tamaño mínimo aceptado por documento. |
| `SKIP_RUST` | `0` | `1` omite los pasos 6–9 y el chequeo de toolchain. |

Ejemplos:

```bash
COVERAGE_MIN=85 ./scripts/verify.sh
PYTHON=/usr/bin/python3.12 ./scripts/verify.sh
SKIP_RUST=1 ./scripts/verify.sh          # solo plano de datos
```

### Códigos de salida

- `0`: todo en verde.
- `1`: algún paso ha fallado (el mensaje indica cuál: `VERIFICACIÓN FALLIDA (código 1,
  paso 3/10)`).
- `101`: fallo de `cargo` (compilación, clippy o test). El paso indica cuál.
- `127`/mensaje de intérprete: no se encontró Python o `cargo`; exporta `PYTHON=...` /
  `CARGO=...`.

## 4. `scripts/install-hooks.sh`

```bash
./scripts/install-hooks.sh            # instala o reinstala el hook
./scripts/install-hooks.sh --force    # sobrescribe un pre-push ajeno (guarda .bak)
./scripts/install-hooks.sh --remove   # desinstala el hook
```

Escribe `.git/hooks/pre-push` (o `core.hooksPath` si está configurado) con este
comportamiento:

1. Localiza la raíz del repositorio.
2. Verifica que `scripts/verify.sh` es ejecutable.
3. Lo ejecuta; si falla, **aborta el push** con código distinto de cero.

Si algún día hace falta publicar sin verificar (caso de fuerza mayor), existe
`git push --no-verify`; el `README` y este documento recomiendan no usarlo.

### Windows

Los hooks de git se ejecutan con el intérprete de shell disponible. En Windows funciona
con **Git Bash** (incluido con Git for Windows):

```powershell
& "C:\Program Files\Git\bin\bash.exe" .\scripts\install-hooks.sh
& "C:\Program Files\Git\bin\bash.exe" .\scripts\verify.sh
```

`verify.sh` añade al `PATH` tanto `~/.cargo/bin` como el `mingw64/bin` de WinLibs si los
encuentra, así que funciona lanzado desde un shell no interactivo (que es como git ejecuta
los hooks).

Si tu consola no tiene `bash`, ejecuta los mismos comandos de la tabla del apartado 3 a
mano: son exactamente los que llama `verify.sh`.

## 5. Refuerzo opcional con pre-commit

`.pre-commit-config.yaml` declara un único hook `local` que invoca `scripts/verify.sh` en
la fase `pre-push`. No descarga nada de la red ni depende de servicios externos.

```bash
pip install pre-commit
pre-commit install --hook-type pre-push
```

Es una alternativa, no un sustituto: si no tienes `pre-commit`, el hook de
`install-hooks.sh` hace lo mismo con cero dependencias.

## 6. Flujo recomendado antes de publicar

```bash
python -m ruff check --fix .     # arregla lo automático
python -m ruff format .          # formatea Python
cargo fmt --all                  # formatea Rust
./scripts/verify.sh              # verifica los dos planos
git add -A
git commit -m "feat: ..."
git push                         # el hook vuelve a verificar (red de seguridad)
```

## 7. Resolución de problemas

| Síntoma | Causa habitual | Solución |
| --- | --- | --- |
| `no se encontró un intérprete de Python` | No hay `.venv` y `python3` no está en PATH. | Crear el venv o exportar `PYTHON`. |
| `ModuleNotFoundError: ruff` | Dependencias de desarrollo no instaladas. | `pip install -e ".[dev]"`. |
| `no se encontró cargo` | Toolchain Rust ausente o fuera del `PATH`. | `winget install Rustlang.Rustup`; o `SKIP_RUST=1`. |
| `error: linker 'x86_64-w64-mingw32-gcc' not found` | Falta el linker de GNU en Windows. | `winget install BrechtSanders.WinLibs.POSIX.MSVCRT` y reiniciar el shell. |
| `error: package ID specification 'hecate-node' did not match` | El nombre del paquete usa guion bajo. | Usar `-p hecate_node` (lo hace `verify.sh`). |
| `clippy: error: unknown lint` tras actualizar Rust | Un lint nuevo se activó con `-D warnings`. | Corregir el aviso; el código generado por `tonic` ya está aislado en `mesh_proto::v1`. |
| `los stubs generados no coinciden` (paso 5) | Se editó el `.proto` sin regenerar. | `bash scripts/gen-proto.sh` y commit de los `*_pb2*.py`. |
| Tests de red fallan con `OSError: address already in use` | Puerto ocupado por otra ejecución. | Los tests usan puertos efímeros (`DEFAULT_BASE_PORT = 0`); cerrar procesos colgados. |
| `mypy: error: Library stubs not installed` | Dependencia sin tipos. | Cubierto por `ignore_missing_imports`; actualizar el paquete si persiste. |
| `VERIFICACIÓN FALLIDA` en el paso 10 | Documentación vacía o renombrada. | Completar el documento; `REQUIRED_DOCS` está en `scripts/verify.sh`. |
| El hook no se ejecuta | `core.hooksPath` apunta a otro sitio. | `git config --get core.hooksPath`; reinstalar con `HECATE_HOOKS_DIR=...`. |

## 8. Qué NO se verifica aquí

- **Rendimiento**: la latencia real depende del hardware; se mide con
  `docs/benchmarks/methodology.md`, no en `verify.sh`.
- **Seguridad de dependencias**: ejecuta `cargo audit` / `pip-audit` aparte.
- **Interoperabilidad entre máquinas**: los tests cubren el protocolo en loopback; una
  prueba entre dos equipos es manual (y recomendable antes de una release).
- **Calidad del modelo**: los fragmentos se inicializan con una semilla. La verificación
  comprueba que las matemáticas y el contrato son correctos, no que el modelo sea bueno.
