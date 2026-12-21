"""Rellena el sha real de una fase del libro de la ronda 93 (R128, R129).

.venv/Scripts/python.exe scripts/sha-fase-v93.py 1 cf9156d
"""

from __future__ import annotations

import json
import pathlib
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
LIBRO = RAIZ / "rounds" / "v93" / "ledger.json"


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    fase_id = int(sys.argv[1])
    sha = sys.argv[2]
    datos = json.loads(LIBRO.read_text(encoding="utf-8"))
    for fase in datos["fases"]:
        if fase["id"] == fase_id:
            fase["sha"] = sha
            break
    else:
        print(f"no hay fase {fase_id}")
        return 1
    LIBRO.write_text(
        json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . fase {fase_id}: sha {sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
