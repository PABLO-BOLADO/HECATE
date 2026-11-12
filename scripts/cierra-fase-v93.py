"""Cierra los tickets de una fase en el libro de obra, con su sha y sus horas reales.

    .venv/Scripts/python.exe scripts/cierra-fase-v93.py 0 <sha> <horas_reales>

Marca los tickets de la fase como `cerrado`, apunta el sha de la fase y su tiempo real, y adelanta
`siguiente_fase`. Aborta si la fase anterior no esta cerrada (R131: ninguna fase se abre con un
ticket abierto, ni se cierra con trabajo abierto).
"""

from __future__ import annotations

import json
import pathlib
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
LIBRO = RAIZ / "rounds" / "v93" / "ledger.json"


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    fase_id = int(sys.argv[1])
    sha = sys.argv[2]
    horas = float(sys.argv[3])

    datos = json.loads(LIBRO.read_text(encoding="utf-8"))
    fases = datos["fases"]
    esta = next((f for f in fases if f["id"] == fase_id), None)
    if esta is None:
        print(f"no hay fase {fase_id} en el libro")
        return 1

    # R131: ninguna fase se abre con un ticket abierto.
    for previa in fases:
        if previa["id"] < fase_id and previa["estado"] != "cerrado":
            print(f"la fase {previa['id']} sigue abierta: no se puede cerrar la {fase_id} (R131)")
            return 1

    ids = set(esta["tickets"])
    for ticket in datos["tickets"]:
        if ticket["id"] in ids:
            ticket["estado"] = "cerrado"
            ticket["artefacto"] = esta["artefacto"]
            ticket["comando"] = f"python scripts/check-fase.py {fase_id}"

    esta["estado"] = "cerrado"
    esta["sha"] = sha
    esta["real_h"] = round(horas, 2)
    siguiente = fase_id + 1
    datos["siguiente_fase"] = siguiente if siguiente < len(fases) else None
    datos["cerrada"] = datos["siguiente_fase"] is None

    LIBRO.write_text(
        json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . fase {fase_id} cerrada: {len(ids)} tickets, sha {sha}, {horas} h reales")
    print(f"  . siguiente fase: {datos['siguiente_fase']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
