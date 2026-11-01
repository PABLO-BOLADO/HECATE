"""Comprueba que la versión está declarada en un solo sitio y que nadie se ha quedado atrás.

La fuente única es `[workspace.package] version` de `Cargo.toml`. Todo lo demás se deriva
o se comprueba:

* `pyproject.toml` no escribe la versión: la lee de `Cargo.toml` con la fuente `regex` de
  hatchling. Este script verifica que esa configuración sigue ahí y apunta al fichero
  correcto, porque si alguien la borra y vuelve a poner un literal, la desincronización
  vuelve sin hacer ruido.
* `CHANGELOG.md` debe tener una sección para la versión de `Cargo.toml`.
* `CITATION.cff` debe declarar la misma versión.
* `examples/metrics.json` debe declarar la misma versión: es el eslabón que propaga la cifra
  a la documentación, así que si se queda atrás, todo lo que depende de él miente.
* `README.md` debe mostrar esa versión. Aquí sólo se comprueba que **aparece**; la forma
  exacta de cada aparición la vigila `scripts/check_metrics.py`, que comparte sus reglas con
  el sincronizador. Duplicar las reglas en dos scripts sería crear la segunda fuente de
  verdad que este proyecto evita.

Uso:
    python scripts/check_versions.py

Código de salida: 0 si todo cuadra, 1 si hay deriva.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parent.parent
CARGO = ROOT / "Cargo.toml"
PYPROJECT = ROOT / "pyproject.toml"
CHANGELOG = ROOT / "CHANGELOG.md"
CITATION = ROOT / "CITATION.cff"
METRICS = ROOT / "examples" / "metrics.json"

#: Versión del **formato** Citation File Format, que exige la especificación y valida GitHub al
#: renderizar la cita. No tiene nada que ver con la versión del proyecto, y confundirlas deja un
#: CFF inválido que el renderizador rechaza en silencio.
CFF_VERSION = "1.2.0"

#: Ficheros que muestran la versión y no tienen otro comprobador que los cubra.
#:
#: Enumerar un fichero que no existe no refuerza la puerta: la rompe en cada ejecución.
VERSION_HOLDERS = ("README.md",)


def fail(message: str) -> None:
    print(f"  x {message}", file=sys.stderr)


def ok(message: str) -> None:
    print(f"  . {message}")


def cargo_version() -> str:
    data = tomllib.loads(CARGO.read_text(encoding="utf-8"))
    version = data.get("workspace", {}).get("package", {}).get("version")
    if not isinstance(version, str):
        raise SystemExit("Cargo.toml no declara [workspace.package] version")
    return version


FORMATO_VERSION = re.compile(r"^\d+\.\d+\.\d+(-[A-Za-z0-9][A-Za-z0-9.]*)?$")
"""Formato admitido de versión: `X.Y.Z` o `X.Y.Z-algo`.

El prompt 58 lo necesitó porque un release `-rc1` era imposible de emitir. Al mirarlo de cerca,
resultó que **nadie validaba el formato**: esta comprobación solo comparaba cadenas entre ficheros,
así que una versión tan inválida como `3.10.0rc1` (sin guion) o `3.10` habría pasado todas las
puertas mientras los seis ficheros dijeran lo mismo. Seis fuentes que se copian la una a la otra no
son una verificación; eso ya se aprendió en el prompt 46 con `NEXT_VERSION`.
"""


def check_formato(version: str) -> bool:
    """Comprueba que la versión tiene una forma válida antes de compararla con nada.

    Args:
        version: Versión declarada en `Cargo.toml`.

    Returns:
        `True` si el formato es `X.Y.Z` o `X.Y.Z-algo`.
    """
    if not FORMATO_VERSION.match(version):
        fail(
            f"Cargo.toml declara {version!r}, que no es X.Y.Z ni X.Y.Z-sufijo. "
            "Comparar una versión mal formada contra los demás ficheros no detecta nada: si los "
            "seis dicen lo mismo, todos pasan"
        )
        return False
    ok(f"formato de versión válido: {version}")
    return True


def check_pyproject(expected: str) -> bool:
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    project = data.get("project", {})
    healthy = True

    if "version" in project:
        fail(
            "pyproject.toml declara [project] version; debe ser dinámica y venir de "
            "Cargo.toml (hay dos fuentes de verdad si no)"
        )
        healthy = False
    if project.get("dynamic") != ["version"]:
        fail('pyproject.toml debe declarar dynamic = ["version"] en [project]')
        healthy = False

    hatch = data.get("tool", {}).get("hatch", {}).get("version", {})
    if hatch.get("source") != "regex":
        fail('falta [tool.hatch.version] con source = "regex"')
        return False
    path = hatch.get("path")
    if path != "Cargo.toml":
        fail(f"[tool.hatch.version] path debe ser Cargo.toml, es {path!r}")
        healthy = False
    pattern = hatch.get("pattern", "")
    match = re.search(pattern, CARGO.read_text(encoding="utf-8"))
    if match is None or "version" not in match.groupdict():
        fail("[tool.hatch.version] pattern no captura el grupo 'version' en Cargo.toml")
        healthy = False
    elif match.group("version") != expected:
        fail(
            f"el patrón de hatchling lee {match.group('version')!r} pero la versión del "
            f"workspace es {expected!r}"
        )
        healthy = False

    if healthy:
        ok(f"pyproject.toml deriva la versión de Cargo.toml ({expected})")
    return healthy


def check_changelog(expected: str) -> bool:
    if not CHANGELOG.is_file():
        fail("falta CHANGELOG.md")
        return False
    text = CHANGELOG.read_text(encoding="utf-8")
    # Keep a Changelog: "## [0.6.0] - 2026-10-22" o "## [Unreleased]".
    headings = re.findall(r"^##\s+\[([^\]]+)\]", text, flags=re.MULTILINE)
    if expected not in headings:
        fail(
            f"CHANGELOG.md no tiene una sección '## [{expected}]' (encontradas: "
            f"{', '.join(headings) or 'ninguna'})"
        )
        return False
    ok(f"CHANGELOG.md documenta {expected}")
    return check_changelog_history(headings)


def check_changelog_history(headings: list[str]) -> bool:
    """Comprueba que no falte la sección de ninguna versión etiquetada.

    # Por qué existe esta comprobación

    Entre `v1.4.0` y `v1.7.0` se perdió la sección de release **tres veces seguidas**: al insertar
    la versión nueva se sustituía el encabezado de la anterior sin volver a ponerlo, y el cuerpo de
    la vieja quedaba colgando bajo la nueva. `check_changelog` no lo detectaba porque sólo miraba
    que existiera la versión actual, y el resultado fue un CHANGELOG al que le faltaban `1.4.0`,
    `1.5.0` y `1.6.0` con todas sus puertas en verde.

    Atar el CHANGELOG a los tags cierra esa grieta: si una versión se publicó, su sección tiene que
    seguir ahí. Los tags se leen con `git tag`, y si no hay repositorio (tarball) la comprobación se
    salta en lugar de fallar.
    """
    git = shutil.which("git")
    if git is None:
        ok("historial del CHANGELOG sin verificar (git no está en PATH)")
        return True
    try:
        salida = subprocess.run(
            [git, "tag", "--list", "v*"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        ok("historial del CHANGELOG sin verificar (no se pudo leer git)")
        return True
    if salida.returncode != 0:
        ok("historial del CHANGELOG sin verificar (no hay repositorio git)")
        return True

    etiquetas = [
        linea.strip().removeprefix("v") for linea in salida.stdout.splitlines() if linea.strip()
    ]
    # Sólo las etiquetas que son una versión son releases. El repositorio tiene también marcas de
    # otro tipo —`v1.9.0-final`, que no es una release— y exigirles una sección de
    # CHANGELOG sería pedirle a un hito interno que se anuncie como versión publicada. La primera
    # versión de esta comprobación las contaba todas y falló con un tag perfectamente legítimo.
    releases = [v for v in etiquetas if re.fullmatch(r"\d+\.\d+\.\d+", v)]
    faltan = [v for v in releases if v not in headings]
    if faltan:
        fail(
            "CHANGELOG.md no tiene sección para versiones etiquetadas: "
            f"{', '.join(sorted(faltan))}. Una versión publicada que desaparece del historial es "
            "pérdida de datos, no una limpieza"
        )
        return False
    otras = len(etiquetas) - len(releases)
    ok(
        f"el CHANGELOG conserva las {len(releases)} versiones publicadas"
        + (f" ({otras} etiquetas que no son versiones, ignoradas)" if otras else "")
    )
    return True


def check_citation(expected: str) -> bool:
    if not CITATION.is_file():
        fail("falta CITATION.cff")
        return False
    text = CITATION.read_text(encoding="utf-8")
    match = re.search(r"^version:\s*\"?([^\"\n]+)\"?\s*$", text, flags=re.MULTILINE)
    if match is None:
        fail("CITATION.cff no declara 'version:'")
        return False
    declared = match.group(1).strip()
    if declared != expected:
        fail(f"CITATION.cff declara versión {declared!r}, Cargo.toml dice {expected!r}")
        return False
    # `cff-version` es la versión del **formato** Citation File Format, no la del proyecto: la
    # especificación exige 1.2.0 y la valida el propio GitHub al renderizar la cita. En la 1.8.0 un
    # `str.replace("version: 1.8.0", ...)` cayó en esta línea —la primera del fichero, que contiene
    # esa subcadena— y dejó un CFF inválido sin que ninguna puerta lo mirara: esta comprobación
    # existía sólo para `version:` y `cff-version` quedó fuera.
    formato = re.search(r"^cff-version:\s*\"?([^\"\n]+)\"?\s*$", text, flags=re.MULTILINE)
    if formato is None or formato.group(1).strip() != CFF_VERSION:
        encontrado = "ninguno" if formato is None else repr(formato.group(1).strip())
        fail(
            f"CITATION.cff declara cff-version {encontrado}, que no es "
            f"{CFF_VERSION!r}: ese campo es el formato CFF, no la versión del proyecto"
        )
        return False
    ok(f"CITATION.cff declara {expected} y el formato CFF {CFF_VERSION}")
    return True


def check_metrics(expected: str) -> bool:
    """Comprueba que `examples/metrics.json` propaga la versión del workspace.

    Args:
        expected: Versión declarada en `Cargo.toml`.

    Returns:
        `True` si coincide.
    """
    if not METRICS.is_file():
        fail("falta examples/metrics.json; genéralo con: bash scripts/count-tests.sh")
        return False
    data = json.loads(METRICS.read_text(encoding="utf-8"))
    declared = data.get("version") if isinstance(data, dict) else None
    if declared != expected:
        fail(
            f"examples/metrics.json declara {declared!r}, Cargo.toml dice {expected!r}; "
            "regenera con: bash scripts/count-tests.sh"
        )
        return False
    ok(f"examples/metrics.json propaga {expected}")
    return True


def check_version_holders(expected: str) -> bool:
    """Comprueba que los ficheros que muestran la versión la muestran de verdad.

    Se busca la cifra como token completo —sin formar parte de otro número— en lugar de
    repetir aquí el patrón exacto de cada fichero: `check_metrics.py` ya lo hace, y
    duplicarlo crearía dos fuentes
    donde arreglar la misma deriva.

    Args:
        expected: Versión declarada en `Cargo.toml`.

    Returns:
        `True` si todos los ficheros la muestran.
    """
    healthy = True
    token = re.compile(rf"(?<![\d.]){re.escape(expected)}(?![\d])")
    for relative in VERSION_HOLDERS:
        path = ROOT / relative
        if not path.is_file():
            fail(f"falta {relative}")
            healthy = False
            continue
        if token.search(path.read_text(encoding="utf-8")) is None:
            fail(f"{relative} no muestra la versión {expected}")
            healthy = False
            continue
        ok(f"{relative} muestra {expected}")
    return healthy


def main() -> int:
    version = cargo_version()
    ok(f"Cargo.toml (fuente) = {version}")
    healthy = all(
        [
            check_formato(version),
            check_pyproject(version),
            check_changelog(version),
            check_citation(version),
            check_metrics(version),
            check_version_holders(version),
        ]
    )
    if not healthy:
        print("\nDeriva de versión detectada.", file=sys.stderr)
        return 1
    print(
        "\nVersión alineada en Cargo.toml, pyproject, CHANGELOG, CITATION, "
        f"metrics y README: {version}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
