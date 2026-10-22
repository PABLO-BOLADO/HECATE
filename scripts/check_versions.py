"""Comprueba que la versión está declarada en un solo sitio y que nadie se ha quedado atrás.

La fuente única es `[workspace.package] version` de `Cargo.toml`. Todo lo demás se deriva
o se comprueba:

* `pyproject.toml` no escribe la versión: la lee de `Cargo.toml` con la fuente `regex` de
  hatchling. Este script verifica que esa configuración sigue ahí y apunta al fichero
  correcto, porque si alguien la borra y vuelve a poner un literal, la desincronización
  vuelve sin hacer ruido.
* `CHANGELOG.md` debe tener una sección para la versión de `Cargo.toml`.
* `CITATION.cff` debe declarar la misma versión.

Uso:
    python scripts/check_versions.py

Código de salida: 0 si todo cuadra, 1 si hay deriva.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parent.parent
CARGO = ROOT / "Cargo.toml"
PYPROJECT = ROOT / "pyproject.toml"
CHANGELOG = ROOT / "CHANGELOG.md"
CITATION = ROOT / "CITATION.cff"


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
    ok(f"CITATION.cff declara {expected}")
    return True


def main() -> int:
    version = cargo_version()
    ok(f"Cargo.toml (fuente) = {version}")
    healthy = all(
        [
            check_pyproject(version),
            check_changelog(version),
            check_citation(version),
        ]
    )
    if not healthy:
        print("\nDeriva de versión detectada.", file=sys.stderr)
        return 1
    print(f"\nVersión alineada en los cuatro sitios: {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
