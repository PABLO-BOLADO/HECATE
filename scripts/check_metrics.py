"""Verifica que los números de la documentación coinciden con `examples/metrics.json`.

# El problema que resuelve, y cómo volvió

Los números del proyecto aparecen en varios ficheros, y escribirlos a mano en cada uno garantiza
que deriven. Este script existió desde la `0.7.0`, se retiró en la `v3.2.0` y
en menos de una versión volvió la deriva: `STATUS.md` publicaba la versión `3.1.0` con la `3.2.0`
etiquetada, `README.md` decía `326` tests de Python cuando había `317`, y su nota de versionado
afirmaba que la versión era la `3.0.0` y la siguiente la `2.4.0` — una «siguiente» anterior a la
actual. Nada de eso rompe un test. Es una afirmación falsa que se lee como un dato.

# Cómo funciona

Hay **una** tabla de reglas, `rules_for()`, que dice qué patrón de cada fichero codifica qué
cifra. `scripts/sync_metrics.py` la aplica para corregir los ficheros y este script la aplica para
comprobarlos: si tras aplicar las reglas el fichero cambiaría, está desactualizado. Al compartir la
tabla, los dos scripts no pueden discrepar —que es el fallo clásico de tener un sincronizador y un
verificador escritos por separado.

Además re-deriva por su cuenta lo que se puede leer del árbol —los pasos de `verify.sh`, los
documentos, los crates, la versión— para detectar el otro fallo: un `metrics.json` escrito a mano
que describe un repositorio que ya no existe. Lo que exige compilar (`rust_tests`) o recolectar
(`python_tests`) **no** se re-deriva aquí: se dice que se salta, en vez de compararlo consigo mismo
y fingir que se ha comprobado.

# Qué se comprueba y qué no

Se comprueban los ficheros **versionados**. Una regla sobre un fichero que no se versiona no
puede satisfacerse con ningún commit: si se le exige la cifra, la puerta falla siempre y sin
arreglo posible. Los que no están en el índice se saltan y se dice por qué; si vuelven a
versionarse, entran solos.

Uso:
    python scripts/check_metrics.py

Código de salida: 0 si todo cuadra, 1 si hay deriva.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

ROOT: Final[Path] = Path(__file__).resolve().parent.parent
METRICS: Final[Path] = ROOT / "examples" / "metrics.json"

#: Cifras que se pueden volver a derivar leyendo el árbol.
#:
#: `rust_tests` y `python_tests` **no** están: derivarlas exige `cargo test --list` y
#: `pytest --collect-only`, y esa es la razón de que exista `scripts/count-tests.sh`. Compararlas
#: con ellas mismas sería un teatro que este proyecto no se permite.
REDERIVABLE_KEYS: Final[tuple[str, ...]] = (
    "version",
    "verify_steps",
    "verify_steps_without_rust",
    "docs_count",
    "adr_count",
    "control_plane_crates",
    "quality_bench_tasks",
)

#: Cifras que `metrics.json` tiene que declarar aunque no se puedan re-derivar.
DECLARED_KEYS: Final[tuple[str, ...]] = (
    "version",
    "next_version",
    "rust_tests",
    "rust_tests_run_default",
    "rust_tests_ignored",
    "python_tests",
    "verify_steps",
    "docs_count",
    "adr_count",
    "control_plane_crates",
    "quality_bench_tasks",
)

#: Variables de entorno que redirigen git a otro repositorio.
#:
#: En este proyecto se usan a diario —el árbol vive en OneDrive y el `.git` de verdad está fuera,
#: así que `GIT_DIR` y `GIT_WORK_TREE` van exportadas en la sesión—, y por eso `tracked_files`
#: **tiene** que limpiarlas: si las hereda, `git ls-files` devuelve el índice del repositorio real
#: aunque se le pase la raíz de un árbol de prueba, y el script acaba verificando un proyecto
#: distinto del que le pidieron sin decirlo. Se descubrió porque los tests de la puerta pasaban en
#: limpio y fallaban en la sesión con `GIT_DIR` puesta.
GIT_ENV_LEAKS: Final[frozenset[str]] = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR"}
)


def _pasos_por_plano(root: Path) -> tuple[int, int]:
    """Los pasos que aporta cada plano, leidos de `scripts/verify.sh` **de la raiz dada**.

    `metrics.json` declara `verify_steps` y `verify_steps_without_rust`; los otros dos numeros de
    la puerta (sin Python y sin ninguno) son **derivados**, y hasta la ronda 97 nadie los escribia
    desde una sola fuente: `docs/verify.md` y `.github/copilot-instructions.md` se quedaron en
    `151 / 146 / 144 / 139` mientras el arbol ya estaba en `152 / 147 / 145 / 140`.

    La raiz entra por parametro y **no** se usa la del modulo: leer siempre el `verify.sh` del
    repositorio real mientras se comprueba otro arbol es el defecto que R160 describe — una
    funcion de conversion que no depende de sus argumentos devuelve lo mismo para dos entradas
    distintas, y el arbol de prueba de `tests/python/test_metrics_gate.py` es justo la segunda
    entrada.

    Args:
        root: Raiz del arbol que se esta comprobando.

    Returns:
        `(STEPS_DE_RUST, STEPS_DE_PYTHON)`. Si `verify.sh` no los declara, `(5, 7)`, que es el
        valor con el que la puerta se construyo; la comprobacion de `count-tests.sh` es la que
        impide que se queden atras.
    """
    ruta = root / "scripts" / "verify.sh"
    if not ruta.is_file():
        return 5, 7
    texto = ruta.read_text(encoding="utf-8")
    valores: list[int] = []
    for nombre in ("STEPS_DE_RUST", "STEPS_DE_PYTHON"):
        casado = re.search(rf"^{nombre}=(\d+)$", texto, re.MULTILINE)
        valores.append(int(casado.group(1)) if casado else 0)
    if valores[0] == 0 or valores[1] == 0:
        return 5, 7
    return valores[0], valores[1]


#: Ficheros con reglas cuya presencia en el índice es opcional.
#:
#: Existe para que una regla pueda apuntar a un fichero que no siempre se versiona sin
#: convertir la puerta en un fallo eterno. Hoy está vacío: todas las reglas apuntan a
#: ficheros versionados.
OPTIONAL_FILES: Final[frozenset[str]] = frozenset()

#: El signo menos tipográfico que los documentos usan en la resta derivada
#: (`152 − 5 − 7 = 140`). Va como escape porque `ruff` (RUF001) lo considera un carácter ambiguo
#: dentro de un literal, y escribirlo crudo obliga a un `noqa` en cuatro sitios para decir lo mismo.
MENOS: Final[str] = "\u2212"


@dataclass(frozen=True, slots=True)
class Rule:
    """Una cifra escrita en un fichero, con el patrón que la identifica.

    Attributes:
        name: Identificador legible, para el mensaje de error.
        pattern: Expresión regular que **solo** puede casar con la cifra en cuestión.
        template: Texto de reemplazo; ya viene formateado con las métricas.
        flags: Banderas de `re` (por ejemplo `re.MULTILINE` para líneas de tabla).
    """

    name: str
    pattern: str
    template: str
    flags: int = 0


def rules_for(metrics: dict[str, object], root: Path) -> dict[str, list[Rule]]:
    """Tabla de reglas por fichero, ya formateada con las cifras actuales.

    Args:
        metrics: Cifras del proyecto.
        root: Raiz del arbol que se comprueba; se usa para leer las constantes de la puerta.

    Returns:
        Mapa de ruta relativa a lista de reglas. Los ficheros opcionales sólo aparecen si están
        versionados, así que quien recorra el mapa no necesita saber cuáles son fantasmas.
    """
    rust = metrics["rust_tests"]
    rust_run = metrics["rust_tests_run_default"]
    rust_ignored = metrics["rust_tests_ignored"]
    python = metrics["python_tests"]
    steps = metrics["verify_steps"]
    docs = metrics["docs_count"]
    crates = metrics["control_plane_crates"]
    adrs = metrics["adr_count"]
    version = metrics["version"]
    next_version = metrics["next_version"]
    banco = metrics.get("quality_bench_tasks")
    # Los cuatro numeros de la puerta. Los dos primeros vienen de `metrics.json`; los otros dos se
    # derivan con las constantes que `verify.sh` declara, para que no haya una cuarta copia.
    de_rust, de_python = _pasos_por_plano(root)
    step_count = int(steps)
    no_rust = step_count - de_rust
    no_python = step_count - de_python
    sin_ninguno = step_count - de_rust - de_python

    return {
        "STATUS.md": [
            Rule(
                "versión publicada",
                r"^\| Published version \| \*\*\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?\*\*",
                f"| Published version | **{version}**",
                re.MULTILINE,
            ),
            Rule(
                "siguiente versión planificada",
                r"^\| Next planned version \| \*\*\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?\*\*",
                f"| Next planned version | **{next_version}**",
                re.MULTILINE,
            ),
            Rule(
                "tests de Rust definidos",
                r"^\| Rust tests \*\*defined\*\* \| \*\*\d+\*\*",
                f"| Rust tests **defined** | **{rust}**",
                re.MULTILINE,
            ),
            Rule(
                "tests de Rust ejecutados por omisión",
                r"^\| Rust tests \*\*run by default\*\* \| \*\*\d+\*\*",
                f"| Rust tests **run by default** | **{rust_run}**",
                re.MULTILINE,
            ),
            Rule(
                "tests de Rust ignorados",
                r"^\| Ignored Rust tests \| \*\*\d+\*\*",
                f"| Ignored Rust tests | **{rust_ignored}**",
                re.MULTILINE,
            ),
            Rule(
                "tests de Python",
                r"^\| Python tests \| \*\*\d+\*\*",
                f"| Python tests | **{python}**",
                re.MULTILINE,
            ),
            Rule(
                "pasos de verificación",
                r"^\| Verification steps \| \*\*\d+\*\*",
                f"| Verification steps | **{steps}**",
                re.MULTILINE,
            ),
            Rule(
                "documentos",
                r"^\| Documents \| \*\*\d+\*\*",
                f"| Documents | **{docs}**",
                re.MULTILINE,
            ),
            Rule(
                "crates del plano de control",
                r"^\| Control-plane crates \| \*\*\d+\*\*",
                f"| Control-plane crates | **{crates}**",
                re.MULTILINE,
            ),
        ],
        "README.md": [
            Rule(
                "versión en la cabecera",
                r"Version \*\*\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?\*\*, MIT license",
                f"Version **{version}**, MIT license",
            ),
            Rule(
                "tests en la cabecera",
                r"\*\*\d+ Rust tests defined \(\d+ run by default, \d+ `#\[ignore\]`\) "
                r"and \d+ Python tests\*\*",
                f"**{rust} Rust tests defined ({rust_run} run by default, {rust_ignored} "
                f"`#[ignore]`) and {python} Python tests**",
            ),
            Rule(
                "pasos de verify.sh en el árbol",
                r"# \d+ steps: Rust \+ Python \+ SCM \+ docs \+ lab",
                f"# {steps} steps: Rust + Python + SCM + docs + lab",
            ),
            Rule(
                "pasos de verify.sh en el ejemplo de uso",
                r"# \d+ steps, Rust \+ Python \+ docs",
                f"# {steps} steps, Rust + Python + docs",
            ),
            Rule(
                "tests de Rust en la tabla de verificación",
                r"\| \d+ \| `cargo test --workspace` \| \*\*\d+ tests\*\*",
                f"| 11 | `cargo test --workspace` | **{rust} tests**",
            ),
            Rule(
                "versión actual y siguiente en la nota de versionado",
                # El original cruzaba el salto de línea entre «next» y «is»; se admite cualquier
                # espacio para que reflowar el párrafo no convierta la regla en un fallo eterno.
                r"The current version is \*\*\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?\*\* and the next\s+"
                r"is \*\*\d+\.\d+\.\d+\*\*",
                f"The current version is **{version}** and the next\nis **{next_version}**",
            ),
        ],
        "CITATION.cff": [
            Rule(
                "versión",
                r"^version: \d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?$",
                f"version: {version}",
                re.MULTILINE,
            ),
        ],
        "docs/roadmap.md": [
            Rule(
                "siguiente versión de la tabla de estado",
                # Sólo se sustituye la cifra: el paréntesis que la sigue es prosa y decirle a un
                # script que la reescriba sería pedirle que invente. Si el texto deja de tener
                # sentido, la revisión del roadmap lo corrige a mano.
                r"^\|\s*Siguiente versión\s*\|\s*\*\*`\d+\.\d+\.\d+`\*\*",
                f"| Siguiente versión | **`{next_version}`**",
                re.MULTILINE,
            ),
            Rule(
                "versión actual de la tabla de estado",
                # Este documento dice de sí mismo que **manda sobre la numeración** («si un
                # enunciado, un prompt o un comentario dice otra cosa, la versión correcta es la de
                # esta tabla»), y hasta el release `v4.0.4` su fila de versión actual decía `3.0.0`:
                # cinco minors de desfase que ninguna puerta miraba, porque sólo se vigilaba la fila
                # de «Siguiente versión». Un documento que manda y no se comprueba manda mal.
                #
                # Se sustituye la fila entera, cifra **y** etiqueta, porque las dos llevan la misma
                # versión y arreglar una sola deja la contradicción dentro de la misma línea.
                r"^\|\s*Versión actual\s*\|\s*\*\*`\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?`\*\*"
                r"(?:\s*\(tag `v\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?`\))?",
                f"| Versión actual | **`{version}`** (tag `v{version}`)",
                re.MULTILINE,
            ),
        ],
        "docs/benchmarks/quality.md": [
            Rule(
                "tareas del banco de calidad",
                r"\*\*\d+ tareas\*\*",
                f"**{banco} tareas**",
            ),
        ],
        "docs/targets.md": [
            # §1 declara las cifras del proyecto y su encabezado dice «se revisa en cada
            # release». Hasta la v3.4.0 no lo vigilaba nadie: el documento iba 24 tests de
            # Rust por detrás del recuento y ninguna puerta lo veía. Las tres reglas cubren
            # las filas de la tabla §1 que son una cifra derivable; el resto de la tabla
            # (plano de datos, release) se comprueba abajo con su propia regla.
            Rule(
                "tests de Rust definidos, ejecutados e ignorados",
                r"^\| Rust tests \| \*\*\d+\*\* defined, \*\*\d+\*\* run by default, "
                r"\d+ `#\[ignore\]`",
                f"| Rust tests | **{rust}** defined, **{rust_run}** run by default, "
                f"{rust_ignored} `#[ignore]`",
                re.MULTILINE,
            ),
            Rule(
                "tests de Python",
                r"^\| Python tests \| \*\*\d+\*\*",
                f"| Python tests | **{python}**",
                re.MULTILINE,
            ),
            Rule(
                "puertas de verificación",
                r"^\| Verification gates \| \*\*\d+\*\*",
                f"| Verification gates | **{steps}**",
                re.MULTILINE,
            ),
            Rule(
                "crates del plano de control",
                r"^\| Control plane \| \*\*\d+\*\* crates",
                f"| Control plane | **{crates}** crates",
                re.MULTILINE,
            ),
            Rule(
                "ADR numerados",
                r"^\| Architecture decisions \| \*\*\d+\*\* ADRs",
                f"| Architecture decisions | **{adrs}** ADRs",
                re.MULTILINE,
            ),
        ],
        # Los cuatro números de la puerta, en los dos documentos que los publican. El cuarto es
        # derivado: `verify_steps - STEPS_DE_RUST - STEPS_DE_PYTHON`. Estaban en ocho sitios y
        # ninguno gobernado, así que se quedaron tres rondas atrás mientras la puerta crecía.
        "docs/verify.md": [
            Rule(
                "los cuatro números juntos",
                r"\*\*\d+ / \d+ / \d+ / \d+\*\*\.",
                f"**{steps} / {no_rust} / {no_python} / {sin_ninguno}**.",
            ),
            Rule(
                "la resta del cuarto, escrita",
                "`\\d+ " + MENOS + f" {de_rust} " + MENOS + f" {de_python}`",
                f"`{steps} {MENOS} {de_rust} {MENOS} {de_python}`",
            ),
            Rule(
                "SKIP_RUST deja",
                r"omite los pasos del plano de control y el chequeo de toolchain: quedan "
                r"\*\*\d+\*\*",
                "omite los pasos del plano de control y el chequeo de toolchain: quedan "
                f"**{no_rust}**",
            ),
            Rule(
                "SKIP_PYTHON deja",
                r"omite los pasos del plano de datos: quedan \*\*\d+\*\*",
                f"omite los pasos del plano de datos: quedan **{no_python}**",
            ),
            Rule(
                "los dos SKIP dejan",
                "Con los dos a `1`, quedan \\*\\*\\d+\\*\\* [(]\\d+ "
                + MENOS
                + f" {de_rust} "
                + MENOS
                + f" {de_python}",
                f"Con los dos a `1`, quedan **{sin_ninguno}** "
                f"({steps} {MENOS} {de_rust} {MENOS} {de_python}",
            ),
        ],
        ".github/copilot-instructions.md": [
            # Ronda 103 / R170, R182, R216: el documento se reescribio en ingles porque es lo unico
            # que se le inyecta a un agente nuevo, y estas cuatro reglas fijaban su forma en
            # espanol. El check se toca en el mismo commit que el documento (R182); lo que comprueba
            # no cambia: que los cuatro numeros de la puerta esten escritos y que el cuarto sea la
            # resta de los otros tres.
            Rule(
                "los pasos de la puerta",
                r"\*\*\d+ steps\*\*, local: \*\*\d+ / \d+ / \d+ / \d+\*\*",
                f"**{steps} steps**, local: **{steps} / {no_rust} / {no_python} / {sin_ninguno}**",
            ),
            Rule(
                "sin ninguno de los dos",
                "and " + MENOS + "\\d+" + MENOS + "\\d+",
                f"and {MENOS}{de_rust}{MENOS}{de_python}",
            ),
            Rule(
                "la resta del cuarto, en las instrucciones",
                "`\\d+ " + MENOS + f" {de_rust} " + MENOS + f" {de_python} = \\d+`",
                f"`{steps} {MENOS} {de_rust} {MENOS} {de_python} = {sin_ninguno}`",
            ),
            Rule(
                "el recuento del documento de la puerta",
                r"the \d+ steps and what each one checks",
                f"the {steps} steps and what each one checks",
            ),
        ],
    }


def tracked_files(root: Path) -> set[str] | None:
    """Rutas versionadas del repositorio, o ``None`` si git no está disponible.

    Se pregunta a git en vez de a `Path.exists()` porque un fichero en disco y un fichero en el
    repositorio no son lo mismo: un directorio sincronizado puede tener ficheros que ningún
    commit contiene.

    Args:
        root: Raíz del repositorio.

    Returns:
        Conjunto de rutas relativas versionadas, o ``None`` si no se pudo preguntar.
    """
    git = shutil.which("git")
    if git is None:
        return None
    entorno = {clave: valor for clave, valor in os.environ.items() if clave not in GIT_ENV_LEAKS}
    result = subprocess.run(
        [git, "ls-files"],
        cwd=root,
        capture_output=True,
        check=False,
        env=entorno,
        text=True,
    )
    if result.returncode != 0:
        return None
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def derive(root: Path, metrics: dict[str, object]) -> dict[str, object]:
    """Re-deriva del árbol las cifras que no exigen ejecutar la suite.

    Args:
        root: Raíz del repositorio.
        metrics: Cifras declaradas, de las que se conservan las que no se derivan.

    Returns:
        Diccionario con las cifras derivadas.
    """
    derived: dict[str, object] = dict(metrics)

    verify = (root / "scripts" / "verify.sh").read_text(encoding="utf-8")
    derived["verify_steps"] = len(re.findall(r'^\s*section "', verify, flags=re.MULTILINE))
    without_rust = re.search(r'SKIP_RUST" == "1" \]\] && STEP_TOTAL=(\d+)', verify)
    derived["verify_steps_without_rust"] = int(without_rust.group(1)) if without_rust else None

    files = tracked_files(root)
    if files is None:
        derived["docs_count"] = None
        derived["adr_count"] = None
    else:
        derived["docs_count"] = sum(
            1 for name in files if name.startswith("docs/") and name.endswith(".md")
        )
        # `docs/adr/README.md` es el índice, no una decisión: el patrón exige los cuatro
        # dígitos del número para que un fichero suelto no entre como ADR.
        derived["adr_count"] = sum(
            1 for name in files if re.fullmatch(r"docs/adr/\d{4}-.+\.md", name)
        )

    derived["control_plane_crates"] = sum(
        1 for path in (root / "crates" / "core").glob("*/Cargo.toml") if path.is_file()
    )

    # # El banco de calidad, que creció de 100 a 140 tareas sin que ninguna puerta lo viera
    #
    # El prompt 48 añadió cuarenta tareas a `benchmark_quality.rs` y el recuento vivía sólo en la
    # prosa de `quality.md`. Un documento que dice 140 mientras el código tiene 130 no es una
    # errata: es una medicion publicada sobre un banco que ya no existe. Se deriva contando
    # las macros del fichero, que es la fuente, y se compara con lo que declara el documento.
    # fichero, que es la fuente, y se compara con la cifra que declara el documento.
    banco = root / "crates" / "core" / "mesh-quality" / "src" / "benchmark_quality.rs"
    if banco.is_file():
        texto = banco.read_text(encoding="utf-8")
        cuerpo = texto.split("pub const TAREAS", 1)[-1]
        # `tarea!(...)` y `tarea_con_herramienta!(...)` cuentan igual: las dos declaran una tarea.
        # Anclado al principio de linea y sin `//` delante: una tarea comentada no existe. La
        # primera version contaba tambien las comentadas y por eso el gate no detectaba que el
        # banco encogiera: se comprobo rompiendolo a proposito y viendo que no fallaba.
        derived["quality_bench_tasks"] = len(
            re.findall(r"^\s*tarea(?:_con_herramienta)?!\(", cuerpo, flags=re.MULTILINE)
        )
    else:
        derived["quality_bench_tasks"] = None

    manifest = (root / "Cargo.toml").read_text(encoding="utf-8")
    block = manifest.split("[workspace.package]", 1)
    if len(block) == 2:
        match = re.search(r'^version\s*=\s*"([^"]+)"', block[1], flags=re.MULTILINE)
        if match is not None:
            derived["version"] = match.group(1)

    return derived


def check_json(root: Path, declared: dict[str, object]) -> bool:
    """Comprueba que `metrics.json` describe el repositorio actual.

    Args:
        root: Raíz del repositorio.
        declared: Contenido del JSON.

    Returns:
        `True` si no hay deriva.
    """
    healthy = True
    for key in DECLARED_KEYS:
        if key not in declared:
            print(f"  x examples/metrics.json no declara {key!r}", file=sys.stderr)
            healthy = False

    fresh = derive(root, declared)
    for key in REDERIVABLE_KEYS:
        if key not in declared:
            continue
        if fresh[key] is None:
            # No se pudo derivar: ni se da por bueno ni se inventa un cero. Un cero haría fallar
            # la puerta por una carencia del entorno, que es el ruido que enseña a desactivarla.
            print(f"  - {key}: no comprobable en este entorno (falta git)")
            continue
        if declared[key] != fresh[key]:
            print(
                f"  x {key}: metrics.json dice {declared[key]!r} y el árbol da {fresh[key]!r}\n"
                "    vuelve a ejecutar: bash scripts/count-tests.sh",
                file=sys.stderr,
            )
            healthy = False

    skipped = [key for key in ("rust_tests", "python_tests") if key in declared]
    if healthy:
        print(f"  . examples/metrics.json al día ({declared['version']})")
        print(f"  - no re-derivadas (necesitan compilar o recolectar): {', '.join(skipped)}")
    return healthy


def check_files(root: Path, metrics: dict[str, object]) -> bool:
    """Comprueba que los ficheros canónicos llevan las cifras del JSON.

    Args:
        root: Raíz del repositorio.
        metrics: Cifras del proyecto.

    Returns:
        `True` si todos los ficheros están al día.
    """
    healthy = True
    files = tracked_files(root)
    for relative, rules in rules_for(metrics, root).items():
        path = root / relative
        # Los ficheros opcionales se miran **antes** de exigir existencia: si el fantasma no está
        # —ni en disco ni en el índice— no hay nada que comprobar y no es un fallo. Exigirle
        # existencia a un fichero que el split se llevó convertiría la puerta en un rojo perpetuo.
        if relative in OPTIONAL_FILES and (files is None or relative not in files):
            print(f"  - {relative}: fuera del índice de git, no se comprueba")
            continue
        if not path.is_file():
            print(f"  x falta {relative}", file=sys.stderr)
            healthy = False
            continue

        text = path.read_text(encoding="utf-8")
        stale: list[str] = []
        detalles: list[str] = []
        for rule in rules:
            updated, count = re.subn(
                rule.pattern,
                rule.template.replace("\\", r"\\"),
                text,
                flags=rule.flags,
            )
            if count == 0:
                # Cero coincidencias no es «todo bien»: es que la afirmación ya no está donde se
                # busca. Si se reescribió el párrafo, la cifra ha quedado sin vigilancia.
                print(
                    f"  x {relative}: no se encontró el patrón de «{rule.name}»\n"
                    f"    patrón: {rule.pattern}",
                    file=sys.stderr,
                )
                healthy = False
                continue
            if updated != text:
                stale.append(rule.name)
                # Se dice qué pone y qué debería poner. Un mensaje que sólo nombra la regla
                # obliga a abrir el fichero para averiguar el número, que es exactamente el
                # trabajo manual que esta puerta existe para ahorrar.
                encontrado = re.search(rule.pattern, text, flags=rule.flags)
                actual = encontrado.group(0) if encontrado is not None else "?"
                detalles.append(
                    f"      «{rule.name}»: dice {actual!r}, debería decir {rule.template!r}"
                )
                text = updated
        if stale:
            print(
                f"  x {relative}: cifras desactualizadas en " + ", ".join(stale),
                file=sys.stderr,
            )
            for detalle in detalles:
                print(detalle, file=sys.stderr)
            healthy = False
        else:
            print(f"  . {relative}")
    return healthy


def check_changelog(root: Path, declared: dict[str, object]) -> bool:
    """La sección más reciente del CHANGELOG tiene que ser la versión declarada.

    Es una comprobación **de orden**, no de existencia: `scripts/check_versions.py` ya mira que la
    sección de la versión actual exista, y no mira lo contrario. Una sección de una versión que
    nunca se publicó pasaba desapercibida para siempre; es el agujero que describe la fila 27 de
    `docs/audit/divergences.md`, y se cierra aquí porque aquí es barato.

    Args:
        root: Raíz del repositorio.
        declared: Contenido del JSON de métricas.

    Returns:
        `True` si la primera sección es la versión publicada.
    """
    path = root / "CHANGELOG.md"
    if not path.is_file():
        print("  x falta CHANGELOG.md", file=sys.stderr)
        return False

    headings = re.findall(
        r"^##\s+\[(\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?)\]",
        path.read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    if not headings:
        print("  x CHANGELOG.md no tiene ninguna sección de versión", file=sys.stderr)
        return False

    expected = declared.get("version")
    if headings[0] != expected:
        print(
            f"  x CHANGELOG.md: la sección más reciente es [{headings[0]}] y metrics.json dice "
            f"{expected!r}. Un CHANGELOG adelantado anuncia una versión que nadie ha publicado",
            file=sys.stderr,
        )
        return False

    print(f"  . CHANGELOG.md: la sección más reciente es [{headings[0]}]")
    return True


def check_roadmap(root: Path, declared: dict[str, object]) -> bool:
    """Comprueba que `next_version` coincide con la que declara `docs/roadmap.md`.

    El roadmap es la fuente de verdad de la numeración y `examples/metrics.json` la de las cifras.
    Si las dos dicen cosas distintas sobre cuál es la siguiente versión, una de las dos miente.

    Args:
        root: Raíz del repositorio.
        declared: Contenido del JSON de métricas.

    Returns:
        `True` si coinciden.
    """
    roadmap = root / "docs" / "roadmap.md"
    if not roadmap.is_file():
        print("  x falta docs/roadmap.md", file=sys.stderr)
        return False

    expected = declared.get("next_version")
    if not isinstance(expected, str):
        print("  x examples/metrics.json no declara next_version", file=sys.stderr)
        return False

    match = re.search(
        r"^\|\s*Siguiente versión\s*\|(.+)$",
        roadmap.read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    if match is None:
        print(
            "  x docs/roadmap.md no tiene una fila «Siguiente versión»; sin ella no hay "
            "contra qué verificar next_version",
            file=sys.stderr,
        )
        return False
    if expected not in match.group(1):
        print(
            f"  x next_version es {expected!r} y el roadmap declara {match.group(1).strip()!r}",
            file=sys.stderr,
        )
        return False

    # Re-derivacion independiente: comparar los dos ficheros entre si NO es una verificacion,
    # porque `sync_metrics.py` copia el valor derivado a los dos. Dos fuentes de acuerdo en un error
    # siguen siendo un error.
    #
    # Paso de verdad al emitir el `v3.9.0-rc1`: `count-tests.sh` derivaba la siguiente version
    # subiendo el componente menor sin mirar el sufijo, asi que declaraba `3.10.0` cuando el release
    # siguiente era `3.9.0`. `sync_metrics.py` copio `3.10.0` al roadmap, y esta funcion --que solo
    # los comparaba-- dio verde. El fallo se vio porque el numero no cuadraba con el plan, no porque
    # ninguna puerta lo mirase.
    actual = declared.get("version")
    if isinstance(actual, str):
        base, _, sufijo = actual.partition("-")
        # Tras `X.Y.Z-algo` viene `X.Y.Z`: un release candidate no adelanta el numero.
        esperado = base if sufijo else siguiente_version(base)
        if esperado and expected != esperado:
            print(
                f"  x next_version es {expected!r} pero con la version {actual!r} la siguiente "
                f"tiene que ser {esperado!r}. Dos ficheros que se copian el uno al otro no se "
                "verifican: esto se re-deriva de Cargo.toml.",
                file=sys.stderr,
            )
            return False

    print(f"  . docs/roadmap.md y metrics.json coinciden: siguiente versión {expected}")
    return True


def siguiente_version(base: str) -> str:
    """Deriva la versión siguiente saltando los huecos declarados (ADR 0069).

    Sube el componente menor, que es la única política deducible sin juicio humano, y **salta las
    versiones que un ADR declara inexistentes**. Sin el salto, tras la `4.0.4` saldría `4.1.0`, que
    es justo el número que el ADR 0069 declara hueco: se decidió en el ADR 0065, nunca se ejecutó,
    y resucitarla hoy afirmaría que aquel commit pasó una puerta de 36 pasos cuando tenía 30.

    Los huecos se leen de `scripts/version-holes.txt`, que es el **único** sitio donde viven, y lo
    lee también `count-tests.sh`. Si la lista estuviera en los dos ficheros tendríamos otra vez dos
    fuentes copiándose, que es la clase de defecto que esta comprobación existe para impedir.

    Devuelve `""` si la versión de entrada no tiene la forma esperada, para que quien llama decida
    no comprobar nada en vez de inventar una expectativa.
    """
    partes = base.split(".")
    try:
        mayor, menor = partes[0], int(partes[1])
    except (IndexError, ValueError):
        return ""
    huecos = versiones_inexistentes()
    while f"{mayor}.{menor + 1}.0" in huecos:
        menor += 1
    return f"{mayor}.{menor + 1}.0"


def versiones_inexistentes() -> frozenset[str]:
    """Las versiones que un ADR declara inexistentes, un único sitio para los dos derivadores."""
    ruta = ROOT / "scripts" / "version-holes.txt"
    if not ruta.is_file():
        return frozenset()
    return frozenset(
        linea.strip()
        for linea in ruta.read_text(encoding="utf-8").splitlines()
        if linea.strip() and not linea.lstrip().startswith("#")
    )


def _pista_de_interprete() -> str:
    """Devuelve la pista sobre el intérprete cuando las cifras han derivado.

    # Por que esta funcion existe

    Porque el sintoma de este fallo y su causa viven en sitios distintos. Se ve «las cifras
    no cuadran»; lo que pasa casi siempre en este equipo es que `count-tests.sh` **no llego a
    ejecutarse**: `bash` desde PowerShell resuelve al stub de WSL
    (`%LOCALAPPDATA%\\Microsoft\\WindowsApps\\bash.exe`), que imprime su propio mensaje, **sale con
    codigo 1 y no abre el script**.

    Un mensaje que solo dice «vuelve a ejecutar el script» invita a ejecutarlo igual, chocar con el
    mismo stub y volver a empezar. Nombrando la causa se acorta a cero.

    La deteccion es del lado de Python a proposito: este codigo **si se ejecuta** en el caso que
    describe. Una comprobacion dentro de `count-tests.sh` no puede ayudar ahi, porque el stub nunca
    lee ese fichero.

    Returns:
        Un parrafo listo para imprimir en `stderr`.
    """
    return (
        "\n  Pista: si acabas de ejecutarlo y la deriva sigue, no llego a correr.\n"
        "  En Windows, `bash` desde PowerShell resuelve al stub de WSL\n"
        "  (%LOCALAPPDATA%\\Microsoft\\WindowsApps\\bash.exe), que sale con codigo 1 y NO\n"
        "  abre el script. Usa el bash de Git o el envoltorio:\n"
        "\n"
        "      & 'C:/Program Files/Git/bin/bash.exe' scripts/count-tests.sh\n"
        "      pwsh -File scripts/count-tests.ps1\n"
    )


def main(root: Path | None = None) -> int:
    """Punto de entrada.

    Args:
        root: Raíz a comprobar. Por omisión, la del repositorio de este script. Se puede apuntar a
            otra para las pruebas, que es la razón de que exista el parámetro.

    Returns:
        Código de salida del proceso.
    """
    root = root or ROOT
    metrics_path = root / "examples" / "metrics.json"
    if not metrics_path.is_file():
        print(
            "  x falta examples/metrics.json; genéralo con: bash scripts/count-tests.sh",
            file=sys.stderr,
        )
        return 1

    declared = json.loads(metrics_path.read_text(encoding="utf-8"))
    if not isinstance(declared, dict):
        print("  x examples/metrics.json no es un objeto", file=sys.stderr)
        return 1

    print("métricas · la documentación coincide con el recuento")
    healthy = check_json(root, declared)
    healthy = check_files(root, declared) and healthy
    healthy = check_changelog(root, declared) and healthy
    healthy = check_roadmap(root, declared) and healthy

    if not healthy:
        print(
            "\nDeriva de cifras detectada. Corrígela con: bash scripts/count-tests.sh && "
            "python scripts/sync_metrics.py",
            file=sys.stderr,
        )
        print(
            _pista_de_interprete(),
            file=sys.stderr,
        )
        return 1
    print("\nCifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
