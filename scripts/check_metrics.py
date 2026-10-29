"""Verifica que los números de la documentación coinciden con `examples/metrics.json`.

# El problema que resuelve, y cómo volvió

Los números del proyecto aparecen en varios ficheros, y escribirlos a mano en cada uno garantiza
que deriven. Este script existió desde la `0.7.0`, se fue con la web en el split de la `v3.2.0` y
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

Se comprueban los ficheros **versionados**. Los que el split dejó en disco sin rastro en git
—`llms.txt`, `.well-known/ai.txt`, `site/index.html`— se saltan y se dice por qué:
`.well-known/ai.txt` declaraba `657 rust, 232 python` y no está en el índice, así que exigirle las
cifras de hoy haría fallar la puerta para siempre por un fantasma que OneDrive resucita cada tanto.
Si alguno vuelve a estar versionado, entra solo.

Uso:
    python scripts/check_metrics.py

Código de salida: 0 si todo cuadra, 1 si hay deriva.
"""

from __future__ import annotations

import json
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
    "control_plane_crates",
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
    "control_plane_crates",
)

#: Ficheros que el split dejó en disco y que sólo se comprueban si vuelven a estar versionados.
#:
#: `site/index.html` **no** está en la lista aunque también sea un fantasma: sus cifras las vigila
#: `scripts/check_metrics.py` de PABLO-BOLADO/HECATE_FORGE_WEB contra este mismo `metrics.json`, que es
#: lo que declara la cabecera `_about` del fichero. Una regla para un documento que ya no vive aquí
#: sería una regla que nadie ejecuta y que, si alguien la ejecutara, corregiría el fichero
#: equivocado.
OPTIONAL_FILES: Final[frozenset[str]] = frozenset({"llms.txt", ".well-known/ai.txt"})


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


def rules_for(metrics: dict[str, object]) -> dict[str, list[Rule]]:
    """Tabla de reglas por fichero, ya formateada con las cifras actuales.

    Args:
        metrics: Cifras del proyecto.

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
    version = metrics["version"]
    next_version = metrics["next_version"]

    return {
        "STATUS.md": [
            Rule(
                "versión publicada",
                r"^\| Published version \| \*\*\d+\.\d+\.\d+\*\*",
                f"| Published version | **{version}**",
                re.MULTILINE,
            ),
            Rule(
                "siguiente versión planificada",
                r"^\| Next planned version \| \*\*\d+\.\d+\.\d+\*\*",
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
                r"Version \*\*\d+\.\d+\.\d+\*\*, MIT license",
                f"Version **{version}**, MIT license",
            ),
            Rule(
                "tests en la cabecera",
                r"\*\*\d+ Rust tests and \d+ Python tests green\*\*",
                f"**{rust} Rust tests and {python} Python tests green**",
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
                r"The current version is \*\*\d+\.\d+\.\d+\*\* and the next\s+"
                r"is \*\*\d+\.\d+\.\d+\*\*",
                f"The current version is **{version}** and the next\nis **{next_version}**",
            ),
        ],
        "CITATION.cff": [
            Rule(
                "versión",
                r"^version: \d+\.\d+\.\d+$",
                f"version: {version}",
                re.MULTILINE,
            ),
        ],
        "llms.txt": [
            Rule(
                "versión en el resumen",
                r"Versión \d+\.\d+\.\d+\.",
                f"Versión {version}.",
            ),
            Rule(
                "tests en cifras citables",
                r"\*\*\d+ tests de Rust\*\* \(`cargo test --workspace`\) "
                r"y \*\*\d+ de Python\*\* \(`pytest`\)",
                f"**{rust} tests de Rust** (`cargo test --workspace`) y "
                f"**{python} de Python** (`pytest`)",
            ),
            Rule(
                "pasos de verify.sh",
                r"`scripts/verify\.sh` \(\d+ pasos\)",
                f"`scripts/verify.sh` ({steps} pasos)",
            ),
        ],
        ".well-known/ai.txt": [
            Rule(
                "versión",
                r"^version: \d+\.\d+\.\d+$",
                f"version: {version}",
                re.MULTILINE,
            ),
            Rule(
                "tests medidos",
                r"^measured_tests: .*$",
                f"measured_tests: {rust} rust, {python} python",
                re.MULTILINE,
            ),
        ],
    }


def tracked_files() -> set[str] | None:
    """Rutas versionadas del repositorio, o ``None`` si git no está disponible.

    Se pregunta a git en vez de a `Path.exists()` porque un fichero en disco y un fichero en el
    repositorio no son lo mismo: OneDrive resucita directorios borrados y el split dejó fantasmas.
    """
    git = shutil.which("git")
    if git is None:
        return None
    result = subprocess.run(
        [git, "ls-files"],
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode != 0:
        return None
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def derive(metrics: dict[str, object]) -> dict[str, object]:
    """Re-deriva del árbol las cifras que no exigen ejecutar la suite.

    Args:
        metrics: Cifras declaradas, de las que se conservan las que no se derivan.

    Returns:
        Diccionario con las cifras derivadas.
    """
    derived: dict[str, object] = dict(metrics)

    verify = (ROOT / "scripts" / "verify.sh").read_text(encoding="utf-8")
    derived["verify_steps"] = len(re.findall(r'^\s*section "', verify, flags=re.MULTILINE))
    without_rust = re.search(r'SKIP_RUST" == "1" \]\] && STEP_TOTAL=(\d+)', verify)
    derived["verify_steps_without_rust"] = int(without_rust.group(1)) if without_rust else None

    files = tracked_files()
    if files is None:
        derived["docs_count"] = None
    else:
        derived["docs_count"] = sum(
            1 for name in files if name.startswith("docs/") and name.endswith(".md")
        )

    derived["control_plane_crates"] = sum(
        1 for path in (ROOT / "crates" / "core").glob("*/Cargo.toml") if path.is_file()
    )

    manifest = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    block = manifest.split("[workspace.package]", 1)
    if len(block) == 2:
        match = re.search(r'^version\s*=\s*"([^"]+)"', block[1], flags=re.MULTILINE)
        if match is not None:
            derived["version"] = match.group(1)

    return derived


def check_json(declared: dict[str, object]) -> bool:
    """Comprueba que `metrics.json` describe el repositorio actual.

    Args:
        declared: Contenido del JSON.

    Returns:
        `True` si no hay deriva.
    """
    healthy = True
    for key in DECLARED_KEYS:
        if key not in declared:
            print(f"  x examples/metrics.json no declara {key!r}", file=sys.stderr)
            healthy = False

    fresh = derive(declared)
    for key in REDERIVABLE_KEYS:
        if key not in declared:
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


def check_files(metrics: dict[str, object]) -> bool:
    """Comprueba que los ficheros canónicos llevan las cifras del JSON.

    Args:
        metrics: Cifras del proyecto.

    Returns:
        `True` si todos los ficheros están al día.
    """
    healthy = True
    files = tracked_files()
    for relative, rules in rules_for(metrics).items():
        path = ROOT / relative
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
                text = updated
        if stale:
            print(
                f"  x {relative}: cifras desactualizadas en " + ", ".join(stale),
                file=sys.stderr,
            )
            healthy = False
        else:
            print(f"  . {relative}")
    return healthy


def check_changelog(declared: dict[str, object]) -> bool:
    """La sección más reciente del CHANGELOG tiene que ser la versión declarada.

    Es una comprobación **de orden**, no de existencia: `scripts/check_versions.py` ya mira que la
    sección de la versión actual exista, y no mira lo contrario. Una sección de una versión que
    nunca se publicó pasaba desapercibida para siempre; es el agujero que describe la fila 27 de
    `docs/audit/divergences.md`, y se cierra aquí porque aquí es barato.

    Args:
        declared: Contenido del JSON de métricas.

    Returns:
        `True` si la primera sección es la versión publicada.
    """
    path = ROOT / "CHANGELOG.md"
    if not path.is_file():
        print("  x falta CHANGELOG.md", file=sys.stderr)
        return False

    headings = re.findall(
        r"^##\s+\[(\d+\.\d+\.\d+)\]",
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


def check_roadmap(declared: dict[str, object]) -> bool:
    """Comprueba que `next_version` coincide con la que declara `docs/roadmap.md`.

    El roadmap es la fuente de verdad de la numeración y `examples/metrics.json` la de las cifras.
    Si las dos dicen cosas distintas sobre cuál es la siguiente versión, una de las dos miente.

    Args:
        declared: Contenido del JSON de métricas.

    Returns:
        `True` si coinciden.
    """
    roadmap = ROOT / "docs" / "roadmap.md"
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

    print(f"  . docs/roadmap.md y metrics.json coinciden: siguiente versión {expected}")
    return True


def main() -> int:
    """Punto de entrada.

    Returns:
        Código de salida del proceso.
    """
    if not METRICS.is_file():
        print(
            "  x falta examples/metrics.json; genéralo con: bash scripts/count-tests.sh",
            file=sys.stderr,
        )
        return 1

    declared = json.loads(METRICS.read_text(encoding="utf-8"))
    if not isinstance(declared, dict):
        print("  x examples/metrics.json no es un objeto", file=sys.stderr)
        return 1

    print("métricas · la documentación coincide con el recuento")
    healthy = check_json(declared)
    healthy = check_files(declared) and healthy
    healthy = check_changelog(declared) and healthy
    healthy = check_roadmap(declared) and healthy

    if not healthy:
        print(
            "\nDeriva de cifras detectada. Corrígela con: bash scripts/count-tests.sh && "
            "python scripts/sync_metrics.py",
            file=sys.stderr,
        )
        return 1
    print("\nCifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
