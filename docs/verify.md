# Verificación local

HECATE **no usa CI en la nube**. No hay `.github/workflows/`, ni CircleCI, ni GitLab CI.
La calidad se garantiza en la máquina de quien escribe el código, con dos scripts del
repositorio.

## 1. Por qué

| Motivo | Detalle |
|---|---|
| **Soberanía** | El criterio de calidad es un fichero del repositorio, auditable y versionado. |
| **Coste cero** | Sin minutos de CI, sin cuotas, sin runners que cambian de versión sin avisar. |
| **Independencia** | Migrar el proyecto a otro *forge* no obliga a reescribir la verificación. |
| **Reproducibilidad** | `pyproject.toml` fija la configuración de ruff, mypy y pytest para todos. |
| **Rapidez** | El hook `pre-push` tarda segundos y da el mismo veredicto que daría un runner. |

La contrapartida aceptada: no hay una "insignia verde" pública generada por un servicio
externo. La insignia del README es un SVG local (`docs/badges/local-verify.svg`) que
documenta el modelo elegido, no un semáforo remoto.

## 2. Requisitos

- Python 3.10 o superior.
- Las dependencias de desarrollo:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

`[dev]` instala `ruff`, `mypy`, `pytest` y `pytest-cov`. `zeroconf` es opcional
(`pip install -e ".[discovery]"`) y no es necesario para verificar.

## 3. `scripts/verify.sh`

```bash
./scripts/verify.sh
```

Pasos, en orden y con aborto al primer fallo:

| # | Comando real | Qué se comprueba | Cómo se arregla |
|---|---|---|---|
| 1 | `python -m ruff check --no-fix .` | Lint: imports muertos, comparaciones sospechosas, complejidad. | `python -m ruff check --fix .` |
| 2 | `python -m ruff format --check .` | Formato estable. | `python -m ruff format .` |
| 3 | `python -m mypy` | Tipado estricto de `src/hecate`. | Corregir anotaciones; no añadir `# type: ignore` sin motivo. |
| 4 | `python -m pytest --cov=hecate --cov-fail-under=70` | Comportamiento + cobertura mínima. | Añadir tests; nunca bajar el umbral sin justificarlo. |
| 5 | comprobación de docs | `README.md`, `docs/*.md` y `docs/benchmarks/` existen y superan `MIN_DOC_BYTES`. | Escribir documentación real, no esqueletos. |

Salida esperada:

```text
HECATE · verificación local
  raíz:   /ruta/a/HECATE
  rama:   main
  commit: 1a2b3c4
  python: .venv/bin/python (Python 3.14.6)

[1/5] ruff check · lint
  ✔ sin avisos de lint
...
TODO EN VERDE — la rama puede publicarse (hook pre-push satisfecho)
```

### Variables de entorno

| Variable | Por defecto | Uso |
|---|---|---|
| `PYTHON` | autodetección (`.venv`, `python3`, `python`) | Forzar un intérprete concreto. |
| `COVERAGE_MIN` | `70` | Umbral de cobertura exigido por pytest. |
| `MIN_DOC_BYTES` | `200` | Tamaño mínimo aceptado por documento. |

Ejemplos:

```bash
COVERAGE_MIN=85 ./scripts/verify.sh
PYTHON=/usr/bin/python3.12 ./scripts/verify.sh
```

### Códigos de salida

- `0`: todo en verde.
- `1`: algún paso ha fallado (el mensaje indica cuál: `VERIFICACIÓN FALLIDA (código 1,
  paso 3/5)`).
- `127`/mensaje de intérprete: no se encontró Python; exporta `PYTHON=...`.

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
python -m ruff format .          # formatea
./scripts/verify.sh              # verifica todo
git add -A
git commit -m "feat: ..."
git push                         # el hook vuelve a verificar (red de seguridad)
```

## 7. Resolución de problemas

| Síntoma | Causa habitual | Solución |
|---|---|---|
| `no se encontró un intérprete de Python` | No hay `.venv` y `python3` no está en PATH. | Crear el venv o exportar `PYTHON`. |
| `ModuleNotFoundError: ruff` | Dependencias de desarrollo no instaladas. | `pip install -e ".[dev]"`. |
| `mypy: error: Library stubs not installed for "zeroconf"` | `zeroconf` instalado sin tipos. | Ya está cubierto por `ignore_missing_imports`; actualizar `zeroconf` si persiste. |
| Tests de red fallan con `OSError: address already in use` | Puerto ocupado por otra ejecución. | Los tests usan puertos efímeros; cerrar procesos colgados (`pkill -f hecate`). |
| `VERIFICACIÓN FALLIDA` en el paso 5 | Documentación vacía o renombrada. | Completar el documento; `REQUIRED_DOCS` está en `scripts/verify.sh`. |
| El hook no se ejecuta | `core.hooksPath` apunta a otro sitio. | `git config --get core.hooksPath`; reinstalar con `HECATE_HOOKS_DIR=...`. |
| El hook falla pero `verify.sh` pasa a mano | El hook usa otro Python. | Exportar `PYTHON` o ejecutar desde el mismo entorno. |

## 8. Qué NO se verifica aquí

- **Rendimiento**: la latencia real depende del hardware; se mide con
  `docs/benchmarks/methodology.md`, no en `verify.sh`.
- **Seguridad de dependencias**: el núcleo no tiene dependencias; si añades alguna,
  ejecuta `pip-audit` aparte.
- **Interoperabilidad entre máquinas**: los tests cubren el protocolo en loopback; una
  prueba entre dos equipos es manual (y recomendable antes de una release).
