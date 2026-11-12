"""Ejecuta TODAS las reglas que la puerta invoca, para cazar huecos antes de un push de 30 min.

Lee los `--solo-<flag>` de `scripts/verify.sh`, ejecuta cada uno y publica los que se ponen en rojo.
Es la misma comprobacion que hace la puerta en sus pasos 24-137, pero sin los tests de Rust ni de
Python: lo que caza aqui es documentacion y coherencia, que es donde han muerto los dos pushes de
esta ronda.
"""

from __future__ import annotations

import pathlib
import re
import subprocess

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
PY = str(RAIZ / ".venv/Scripts/python.exe")
VERIFY = RAIZ / "scripts" / "verify.sh"


def main() -> int:
    texto = VERIFY.read_text(encoding="utf-8")
    banderas = sorted(set(re.findall(r"--solo-([a-z0-9-]+)", texto)))
    print(f"reglas invocadas por la puerta: {len(banderas)}")

    rojas: list[tuple[str, str]] = []
    for bandera in banderas:
        proceso = subprocess.run(
            [PY, "scripts/check-rules.py", f"--solo-{bandera}"],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proceso.returncode != 0:
            cola = [ln for ln in (proceso.stdout or proceso.stderr).splitlines() if ln.strip()]
            rojas.append((bandera, " | ".join(cola[-3:])))

    print()
    if rojas:
        print(f"EN ROJO: {len(rojas)} de {len(banderas)}")
        for bandera, detalle in rojas:
            print(f"  x {bandera}: {detalle}")
        return 1
    print(f"las {len(banderas)} reglas en verde")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
