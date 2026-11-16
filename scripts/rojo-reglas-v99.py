"""Demonstrate the four language rules of round 99 **in red**, one at a time (T12, T14, T25).

# Why a rule that has never failed is not a rule

The project has paid for this three times: a field that is published and never read, a tolerance
eleven times wider than the drift it was meant to catch, and an ADR condition written from what the
proposal *would* produce. All three were green. A check nobody has seen fail is indistinguishable
from a check that does nothing.

So each of R180, R181, R182 and R183 is broken here on purpose, the rule is run, and the run has to
come back **red**. Then the original state is restored and the rule has to come back **green** —
because a red that never goes green again is a broken artifact, not a demonstration.

# What it does not do

It does not leave the artifacts modified. Every file it touches is backed up in memory and written
back byte for byte, and the script fails loudly if the restore did not reproduce the original.

Usage::

    python scripts/rojo-reglas-v99.py            # all four
    python scripts/rojo-reglas-v99.py --solo R180
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / ".venv" / "Scripts" / "python.exe"
ALCANCE = ROOT / "examples" / "alcance-idioma-v99.json"
LOTES = ROOT / "examples" / "lotes-v99.json"


def _corre(bandera: str) -> tuple[int, str]:
    """Run one solo rule and return its exit code and its last meaningful line."""
    hecho = subprocess.run(
        [str(PY), "scripts/check-rules.py", f"--solo-{bandera}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    lineas = [linea for linea in (hecho.stdout + hecho.stderr).splitlines() if linea.strip()]
    return hecho.returncode, (lineas[-1].strip() if lineas else "")


def _rompe(ruta: Path, mutar: Any) -> str:
    """Apply a mutation to a JSON artifact and return the original text to restore."""
    original = ruta.read_text(encoding="utf-8")
    datos = json.loads(original)
    mutar(datos)
    ruta.write_text(json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return original


def _restaura(ruta: Path, original: str) -> None:
    """Write the original text back, and refuse to continue if it does not reproduce."""
    ruta.write_text(original, encoding="utf-8")
    if ruta.read_text(encoding="utf-8") != original:
        raise SystemExit(f"no se pudo restaurar {ruta.name}: el arbol queda sucio")


def _demuestra(nombre: str, ruta: Path, bandera: str, mutar: Any, que_se_rompe: str) -> bool:
    """Break one artifact, require the rule to go red, restore, require it to go green."""
    codigo_verde, _ = _corre(bandera)
    if codigo_verde != 0:
        print(f"  x {nombre}: la regla ya estaba en ROJO antes de romper nada")
        return False

    original = _rompe(ruta, mutar)
    try:
        codigo_rojo, linea = _corre(bandera)
    finally:
        _restaura(ruta, original)

    codigo_vuelta, _ = _corre(bandera)

    if codigo_rojo == 0:
        print(f"  x {nombre}: se rompio `{que_se_rompe}` y la regla siguio VERDE")
        return False
    if codigo_vuelta != 0:
        print(f"  x {nombre}: la regla no volvio a verde al restaurar")
        return False
    print(f"  . {nombre}: verde -> rojo al romper `{que_se_rompe}` -> verde al restaurar")
    print(f"    rojo: {linea[:110]}")
    return True


def r180() -> bool:
    """R180: a control that opens zero documents is not a control."""

    def mutar(datos: dict[str, Any]) -> None:
        datos["documentos_abiertos_por_el_check"]["R178"] = 0

    return _demuestra(
        "R180", ALCANCE, "alcance-del-idioma", mutar, "documentos_abiertos_por_el_check.R178 = 0"
    )


def r181() -> bool:
    """R181: a lot that translates more documents than it declared has grown."""

    def mutar(datos: dict[str, Any]) -> None:
        lote = datos["lotes"][0]
        lote["documentos_declarados"] = 4
        lote["documentos_traducidos"] = 9

    return _demuestra(
        "R181", LOTES, "tamano-del-lote", mutar, "documentos_traducidos 9 > declarados 4"
    )


def r182() -> bool:
    """R182: a touched check that was not shown in red is a check nobody saw fail."""

    def mutar(datos: dict[str, Any]) -> None:
        datos["lotes"][0]["checks_tocados"] = [
            {"ruta": "scripts/check_metrics.py", "bandera": "metrics", "rojo_demostrado": False}
        ]

    return _demuestra(
        "R182", LOTES, "check-en-el-mismo-commit", mutar, "check tocado sin rojo demostrado"
    )


def r183() -> bool:
    """R183: a closed lot whose numeric multiset differs is another measurement."""

    def mutar(datos: dict[str, Any]) -> None:
        lote = datos["lotes"][0]
        lote["estado"] = "cerrado"
        lote["cifras"] = {
            "original": {"numeros_distintos": 120, "apariciones": 340},
            "traducido": {"numeros_distintos": 121, "apariciones": 341},
            "multiconjunto_identico": False,
            "comando": "python scripts/cuenta-numeros-v96.py",
        }

    return _demuestra(
        "R183", LOTES, "traduccion-sin-reescritura", mutar, "multiconjunto_identico: false"
    )


DEMOSTRACIONES = {"R180": r180, "R181": r181, "R182": r182, "R183": r183}


def main(argv: list[str] | None = None) -> int:
    """Run the demonstrations and report."""
    parser = argparse.ArgumentParser(
        description="Demuestra en rojo las cuatro reglas de la ronda 99"
    )
    parser.add_argument("--solo", choices=sorted(DEMOSTRACIONES), help="una sola regla")
    args = parser.parse_args(argv)

    nombres = [args.solo] if args.solo else sorted(DEMOSTRACIONES)
    bien = 0
    for nombre in nombres:
        if DEMOSTRACIONES[nombre]():
            bien += 1
    print()
    if bien == len(nombres):
        print(f"  las {bien} reglas se han visto fallar y han vuelto a verde")
        return 0
    print(f"  x {len(nombres) - bien} de {len(nombres)} no se demostraron", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
