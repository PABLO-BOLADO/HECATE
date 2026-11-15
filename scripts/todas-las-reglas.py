"""Ejecuta TODAS las banderas de regla que la puerta usa, y dice cuales estan en rojo.

`check-rules.py` sin argumentos corre las 12 basicas; el resto del censo se ejecuta desde
`verify.sh` con `regla_con_hueco <bandera>`. Una corrida de la puerta cuesta ~25-45 min y esta lista
cuesta ~11 s, asi que se comprueba aqui antes de pagar la puerta.

Uso::

    .venv/Scripts/python.exe scripts/todas-las-reglas.py
"""

from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
PY: Final[str] = sys.executable


def main() -> int:
    """Ejecuta cada bandera de la puerta y devuelve 1 si alguna esta en rojo."""
    # La salida de `check-rules.py` trae acentos y el terminal de Windows usa cp1252.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    texto = (RAIZ / "scripts" / "verify.sh").read_text(encoding="utf-8")
    banderas = sorted(set(re.findall(r"regla_con_hueco\s+([a-z0-9-]+)", texto)))
    print(f"{len(banderas)} banderas en la puerta")

    rojas: list[tuple[str, str]] = []
    inicio = time.time()
    for i, bandera in enumerate(banderas, start=1):
        resultado = subprocess.run(
            [PY, str(RAIZ / "scripts" / "check-rules.py"), f"--solo-{bandera}"],
            capture_output=True,
            text=True,
            cwd=str(RAIZ),
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if resultado.returncode != 0:
            salida = [ln for ln in (resultado.stdout + resultado.stderr).splitlines() if ln.strip()]
            rojas.append((bandera, " | ".join(salida[-3:])[:300]))
        print(f"\r  {i}/{len(banderas)}", end="", flush=True)

    print()
    print(f"tiempo: {time.time() - inicio:.0f} s")
    if not rojas:
        print(f"\nlas {len(banderas)} banderas en VERDE")
        return 0
    print(f"\n{len(rojas)} banderas en ROJO:")
    for bandera, detalle in rojas:
        print(f"  x --solo-{bandera}")
        print(f"      {detalle}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
