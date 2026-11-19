#!/usr/bin/env python3
"""Audit the 25 items against the instrument their source names (R214, T19).

For every item the formula charges, this prints (and writes) the artifact its `fuente` comes from,
that artifact's own `juez` field, and whether that judge is in the retired list. It answers one
question with a number: **how many items are still charged with a retired instrument, and how much
weight do they carry**.

Usage:
    python scripts/auditoria-instrumentos-v103.py --tabla
    python scripts/auditoria-instrumentos-v103.py --escribe
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "auditoria-instrumentos-v103.json"

#: Los jueces que el proyecto retiro, con el ADR que lo decidio. R214: un item cuya fuente traiga
#: uno de estos en su campo `juez` no se cobra.
JUECES_RETIRADOS: dict[str, str] = {
    "sentence-transformers/all-MiniLM-L6-v2": (
        "R84/R96 · juez de una componente, ADR 0113 lo sustituye"
    ),
}


def _formula() -> dict:
    """The `--json` of `compute-capacity.py`, one source for state and source."""
    entorno = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    salida = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        env=entorno,
        cwd=RAIZ,
        check=False,
    )
    if salida.returncode != 0 or not salida.stdout.strip():
        raise SystemExit(f"compute-capacity.py no devolvio JSON: {salida.stderr[:200]!r}")
    return json.loads(salida.stdout.decode("utf-8"))


def _artefacto_de(la_fuente: str) -> str | None:
    """The `examples/...json` an item's source starts with, or None."""
    if not la_fuente.startswith("examples/"):
        return None
    return la_fuente.split(" ", maxsplit=1)[0].removeprefix("examples/")


def _juez_de(nombre: str) -> str | None:
    """The `juez` field of an artifact, or None when it has none or does not exist."""
    ruta = EJEMPLOS / nombre
    if not ruta.is_file():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    juez = datos.get("juez")
    return str(juez) if juez else None


def construir() -> dict:
    """One row per item, for the live formula and for the frozen opening snapshot."""
    ahora = _auditar(_formula())
    antes = None
    apertura = EJEMPLOS / "capacidad-v103-apertura.json"
    if apertura.is_file():
        antes = _auditar(json.loads(apertura.read_text(encoding="utf-8")))
    return {
        "_about": (
            "Auditoria de los 25 items contra el instrumento que nombra su fuente (R214). Un item "
            "cuyo artefacto declara un juez retirado no se cobra. Se publican los dos instantes: "
            "el del artefacto de apertura (`antes`) y el de la formula viva (`ahora`)."
        ),
        "_generated_by": "python scripts/auditoria-instrumentos-v103.py --escribe",
        "ronda": 103,
        "jueces_retirados": JUECES_RETIRADOS,
        "antes": antes,
        "ahora": ahora,
    }


def _auditar(formula: dict) -> dict:
    """The audit of one formula snapshot: rows plus the count and weight with a retired judge."""
    filas = []
    for item in formula["items"]:
        fuente = str(item["fuente"])
        artefacto = _artefacto_de(fuente)
        juez = _juez_de(artefacto) if artefacto else None
        filas.append(
            {
                "item": item["clave"],
                "peso": item["peso"],
                "estado": item["estado"],
                "fuente": fuente,
                "artefacto": artefacto,
                "juez": juez,
                "juez_retirado": bool(juez and juez in JUECES_RETIRADOS),
            }
        )
    con = [f for f in filas if f["juez_retirado"]]
    return {
        "items_con_juez_retirado": [f["item"] for f in con],
        "peso_con_juez_retirado": round(sum(float(f["peso"]) for f in con), 4),
        "items": filas,
    }


def main() -> int:
    """Entry point."""
    datos = construir()
    if "--escribe" in sys.argv[1:]:
        SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    if "--tabla" in sys.argv[1:] or "--escribe" in sys.argv[1:]:
        for instante in ("antes", "ahora"):
            bloque = datos[instante]
            if bloque is None:
                continue
            print(f"\n== {instante} ==")
            for fila in bloque["items"]:
                marca = "RETIRADO" if fila["juez_retirado"] else "."
                print(f"  {marca:9} {fila['item']:28} {fila['juez'] or '(sin juez)'}")
            print(
                f"  {len(bloque['items_con_juez_retirado'])} item(s) con juez retirado, "
                f"{bloque['peso_con_juez_retirado']} de peso: {bloque['items_con_juez_retirado']}"
            )
    ahora = datos["ahora"]
    print(
        f"\nahora: {len(ahora['items_con_juez_retirado'])} item(s) con juez retirado, "
        f"{ahora['peso_con_juez_retirado']} de peso"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
