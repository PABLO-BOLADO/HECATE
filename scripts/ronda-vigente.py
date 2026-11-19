#!/usr/bin/env python3
"""Derive the round the tree is in, and write `examples/ronda-vigente.json` (R211).

# Why this exists

`scripts/compute-capacity.py` carried `RONDA_ACTUAL = 94` written by hand while the tree was at
`v4.3.20`, round 103. That constant decided the **age** of the 25 items, so every item measured in
round 94 published `antiguedad: 0` — nine rounds short — and anything measured in round 104 would
have been invisible to the formula until a person edited the constant. A figure that a human keeps
in sync with the tree is a figure that stops tracking the tree the moment nobody looks.

This generator reads the version from `Cargo.toml`, finds the **release-decision ADR** that names
that exact version, and takes the round from its front-matter. The result is written to
`examples/ronda-vigente.json`, which is the only source the formula and `check-fase.py` read.

# What it refuses to do

If the version and the ADR disagree, or no ADR names the version, it writes **nothing** and exits
non-zero. A derived round that silently falls back to a stale number is the defect this file exists
to remove, so it fails loudly instead.

Usage:
    python scripts/ronda-vigente.py --escribe
    python scripts/ronda-vigente.py --check
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
ADR = RAIZ / "docs" / "adr"
SALIDA = EJEMPLOS / "ronda-vigente.json"

_RE_VERSION = re.compile(r'^version\s*=\s*"([^"]+)"', re.MULTILINE)
_RE_ROUND = re.compile(r"^round:\s*(\d+)\s*$", re.MULTILINE)
_RE_ID = re.compile(r"^id:\s*\"?(\d+)\"?\s*$", re.MULTILINE)


def version_del_arbol() -> str:
    """The workspace version, read from `Cargo.toml`."""
    texto = (RAIZ / "Cargo.toml").read_text(encoding="utf-8")
    hallado = _RE_VERSION.search(texto)
    if hallado is None:
        raise SystemExit('Cargo.toml has no `version = "..."` line')
    return hallado.group(1)


def adr_del_release(version: str) -> tuple[Path, int]:
    """The release-decision ADR that names `version`, and the round in its front-matter.

    Ties are broken by the highest ADR id, so a re-issued decision supersedes the earlier one
    without deleting it (R123).
    """
    candidatos: list[tuple[int, Path, int]] = []
    for ruta in sorted(ADR.glob("*release-decision*.md")):
        texto = ruta.read_text(encoding="utf-8")
        if version not in texto:
            continue
        ronda = _RE_ROUND.search(texto)
        ident = _RE_ID.search(texto)
        if ronda is None or ident is None:
            continue
        candidatos.append((int(ident.group(1)), ruta, int(ronda.group(1))))
    if not candidatos:
        raise SystemExit(
            f"no release-decision ADR names version {version}: the round cannot be derived (R211)"
        )
    _ident, ruta, ronda = max(candidatos)
    return ruta, ronda


def construir() -> dict:
    """Build the derived-round document, checking it against `examples/metrics.json`."""
    version = version_del_arbol()
    ruta, ronda = adr_del_release(version)
    metrics = json.loads((EJEMPLOS / "metrics.json").read_text(encoding="utf-8"))
    if str(metrics.get("version")) != version:
        raise SystemExit(
            f"Cargo.toml says {version} and examples/metrics.json says {metrics.get('version')}: "
            "the tree disagrees with itself, so the round is not derived (R211)"
        )
    return {
        "_about": (
            "The round the tree is in, derived from Cargo.toml and the release-decision ADR that "
            "names that version (R211). Written by scripts/ronda-vigente.py; never edited by hand."
        ),
        "ronda": ronda,
        "version": version,
        "fuente": ruta.relative_to(RAIZ).as_posix(),
        "generado_por": "scripts/ronda-vigente.py --escribe",
    }


def leer() -> dict | None:
    """The current `ronda-vigente.json`, or None. Used by the formula and by the checks."""
    if not SALIDA.is_file():
        return None
    try:
        return json.loads(SALIDA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def main() -> int:
    """Entry point: `--escribe` writes the file, `--check` validates it against the tree."""
    datos = construir()
    if "--escribe" in sys.argv[1:]:
        SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"escrito {SALIDA.relative_to(RAIZ).as_posix()} · ronda {datos['ronda']}")
        return 0
    previo = leer()
    if previo is None:
        print("x examples/ronda-vigente.json does not exist: run --escribe")
        return 1
    for campo in ("ronda", "version"):
        if previo.get(campo) != datos.get(campo):
            tenia, tiene = previo.get(campo), datos.get(campo)
            print(f"x ronda-vigente.json {campo}={tenia!r} but the tree says {tiene!r}")
            return 1
    print(f"OK · ronda {datos['ronda']} · version {datos['version']} · {datos['fuente']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
