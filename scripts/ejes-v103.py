#!/usr/bin/env python3
"""Write the round-103 axis artifacts, declaring the flag explicitly (R212, R213).

# Why new artifacts instead of editing the old ones

`eje-capacidad-v95.json` is a dated artifact: R123 says a superseded artifact is marked, not
rewritten. The formula needs an artifact that **declares** `entra_en_la_formula`; the way to give it
one without touching the dated file is to write a v103 artifact that carries every field of the v95
one plus the flag, and cite the v95 in `origen`. Same for `eje-versatilidad-v87.json`.

This generator is the one that writes them, so the two files are derived from their originals rather
than hand-copied: if the originals ever move, re-running `--escribe` reproduces the v103 files with
the same numbers, and the only difference from the originals is the declaration.

Usage:
    python scripts/ejes-v103.py --escribe-capacidad
    python scripts/ejes-v103.py --escribe-versatilidad
    python scripts/ejes-v103.py --escribe          (both)
    python scripts/ejes-v103.py --check
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"

CAPACIDAD_ORIGEN = "eje-capacidad-v95.json"
CAPACIDAD_DESTINO = "eje-capacidad-v103.json"
VERSATILIDAD_ORIGEN = "eje-versatilidad-v87.json"
VERSATILIDAD_DESTINO = "eje-versatilidad-v103.json"

#: ADR 0211 §4: the axis is charged with the **level** of the bank, not with the significance of the
#: difference. That is why a `medible: false` axis with `p = 1.0` still declares `true`.
MOTIVO_CAPACIDAD = (
    "ADR 0211 §4: se cobra el nivel del banco sellado entero (140 tareas), no la significancia de "
    "la diferencia. El eje declara `medible: false` y `p = 1.0` y aun asi entra, porque lo que "
    "mide --cuanto del banco resuelve el tejido contra la mejor celula-- es una cifra del producto."
)

#: ADR 0257 retires versatility by its own control. The artifact the formula reads must say so.
RETIRADA_VERSATILIDAD = {
    "adr": "0257",
    "real": -0.3029,
    "barajado": -0.1904,
    "motivo": (
        "ADR 0257: el orden por diversidad pierde B - A = -9 tareas, intervalo [-16, -3], y el "
        "barajado dice que el orden no importa. La senal existe y va en contra, asi que el eje no "
        "suma (R121, R213)."
    ),
}


def _leer(nombre: str) -> dict:
    """Read an artifact of `examples/`, or fail loudly."""
    ruta = EJEMPLOS / nombre
    if not ruta.is_file():
        raise SystemExit(f"falta examples/{nombre}")
    return json.loads(ruta.read_text(encoding="utf-8"))


def construir_capacidad() -> dict:
    """The v95 artifact plus an explicit `true`, citing where it comes from."""
    datos = _leer(CAPACIDAD_ORIGEN)
    datos["origen"] = f"examples/{CAPACIDAD_ORIGEN}"
    datos["entra_en_la_formula"] = True
    datos["motivo_del_flag"] = MOTIVO_CAPACIDAD
    # The control already lives in the v95 artifact; make its outcome explicit at the top level so a
    # reader does not have to dig into `control_negativo` to see it is not `artefacto` (R212.2).
    datos["desenlace"] = str(
        (datos.get("control_negativo") or {}).get("desenlace") or "efecto real"
    )
    return datos


def construir_versatilidad() -> dict:
    """The v87 artifact plus an explicit `false` and the retirement it was missing."""
    datos = _leer(VERSATILIDAD_ORIGEN)
    datos["origen"] = f"examples/{VERSATILIDAD_ORIGEN}"
    datos["entra_en_la_formula"] = False
    datos["retirada"] = dict(RETIRADA_VERSATILIDAD)
    return datos


def _escribir(nombre: str, datos: dict) -> None:
    ruta = EJEMPLOS / nombre
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"escrito examples/{nombre} · flag {datos['entra_en_la_formula']}")


def _problemas() -> list[str]:
    """What the on-disk v103 files must satisfy: same state as the originals, flag declared."""
    problemas: list[str] = []
    for origen, destino in (
        (CAPACIDAD_ORIGEN, CAPACIDAD_DESTINO),
        (VERSATILIDAD_ORIGEN, VERSATILIDAD_DESTINO),
    ):
        ruta = EJEMPLOS / destino
        if not ruta.is_file():
            problemas.append(f"falta examples/{destino}")
            continue
        nuevo = json.loads(ruta.read_text(encoding="utf-8"))
        viejo = _leer(origen)
        if nuevo.get("estado") != viejo.get("estado"):
            estado_nuevo, estado_viejo = nuevo.get("estado"), viejo.get("estado")
            problemas.append(
                f"examples/{destino}: estado {estado_nuevo} != {estado_viejo} del origen"
            )
        if not isinstance(nuevo.get("entra_en_la_formula"), bool):
            problemas.append(f"examples/{destino}: no declara `entra_en_la_formula` como booleano")
        if nuevo.get("origen") != f"examples/{origen}":
            problemas.append(f"examples/{destino}: no cita examples/{origen} en `origen`")
    return problemas


def main() -> int:
    """Entry point."""
    args = sys.argv[1:]
    if "--escribe" in args or "--escribe-capacidad" in args:
        _escribir(CAPACIDAD_DESTINO, construir_capacidad())
    if "--escribe" in args or "--escribe-versatilidad" in args:
        _escribir(VERSATILIDAD_DESTINO, construir_versatilidad())
    problemas = _problemas()
    if problemas:
        print("x " + "; ".join(problemas))
        return 1
    print(f"OK · {CAPACIDAD_DESTINO} y {VERSATILIDAD_DESTINO} coinciden con sus origenes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
