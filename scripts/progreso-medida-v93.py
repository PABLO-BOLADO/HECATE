"""Muestra el progreso de la medición de la fase 3, sin heredocs ni tuberías."""

from __future__ import annotations

import json
import pathlib
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
RUTA = RAIZ / "examples" / "calidad-banco-v93.json"


def main() -> int:
    if not RUTA.is_file():
        print("todavia no hay volcado")
        return 1
    datos = json.loads(RUTA.read_text(encoding="utf-8", errors="replace"))
    print(f"tope {datos['contrato']['max_tokens']} · {datos['generaciones_medidas']} generaciones")
    for brazo, cuenta in (datos.get("brazos") or {}).items():
        print(
            f"  {brazo:18s} n={cuenta['n']:3d} truncadas={cuenta['truncadas']:3d} "
            f"({cuenta['porcentaje']:5.2f} %) media={cuenta['tokens_media']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
