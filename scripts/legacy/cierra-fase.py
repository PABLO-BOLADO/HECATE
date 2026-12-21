"""Cierra una fase en el libro de obra: marca sus tickets y la fase, y guarda el sha y las horas.

# Por que existe

`scripts/estado-ronda.py` es de **solo lectura** (su `main()` solo mira `--ronda` y `--json`) y el
prompt manda `--hecho T17` y `--iniciar 94 ...`, que no existen. En la ronda 94 el cierre se hizo
con un `cierra-fase-v94.py` de usar y tirar; en la 95 se deja **generico y en el arbol**, porque es
la segunda ronda con el mismo hueco (R21, R145).

# Lo que NO hace

No comprueba artefactos: eso es `check-fase.py`, que lee el acta de la fase y sale en rojo si un
ticket cerrado no tiene su ruta. Este script solo escribe el libro. **Se ejecuta despues de que
`check-fase.py` este en verde**, no antes.

# Uso

    .venv/Scripts/python.exe scripts/cierra-fase.py 95 0 c937557 0.6
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def main() -> int:
    if len(sys.argv) < 5:
        print(
            "uso: cierra-fase.py <ronda> <fase> <sha> <horas_reales> [nota]",
            file=sys.stderr,
        )
        return 2
    ronda = int(sys.argv[1])
    fase = int(sys.argv[2])
    sha = sys.argv[3].strip()
    horas = float(sys.argv[4])
    nota = sys.argv[5].strip() if len(sys.argv) > 5 else ""

    ruta = RAIZ / "rounds" / f"v{ronda}" / "ledger.json"
    libro = json.loads(ruta.read_text(encoding="utf-8"))

    la_fase = next((f for f in libro["fases"] if f["id"] == fase), None)
    if la_fase is None:
        print(f"la fase {fase} no existe en el libro de la ronda {ronda}", file=sys.stderr)
        return 1

    ids = set(la_fase.get("tickets") or [])
    cerrados = 0
    for ticket in libro["tickets"]:
        if ticket["id"] in ids:
            ticket["estado"] = "cerrado"
            cerrados += 1

    la_fase["estado"] = "cerrado"
    la_fase["sha"] = sha
    la_fase["real_h"] = horas
    if nota:
        la_fase["nota"] = nota

    abiertas = [f["id"] for f in libro["fases"] if f.get("estado") != "cerrado"]
    libro["siguiente_fase"] = abiertas[0] if abiertas else None
    libro["cerrada"] = not abiertas

    ruta.write_text(json.dumps(libro, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    hechos = sum(1 for t in libro["tickets"] if t.get("estado") == "cerrado")
    print(f"fase {fase} cerrada · {cerrados} tickets · progreso {hechos}/{len(libro['tickets'])}")
    print(f"sha {sha} · {horas} h reales (estimadas {la_fase.get('est_h')})")
    print(f"siguiente fase: {libro['siguiente_fase']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
