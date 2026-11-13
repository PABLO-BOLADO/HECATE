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
    # Las banderas se invocan de **dos** formas en `verify.sh`, y la primera version de este
    # script solo veia una: las literales `--solo-<flag>` y las que pasan por
    # `regla_con_hueco <flag>`, que construye `--solo-$flag` **en tiempo de ejecucion** y por
    # tanto no deja rastro literal en el fichero. El recuento decia «70 reglas invocadas por la
    # puerta» y en realidad la puerta invoca **109**: las 39 que van por `regla_con_hueco`
    # —entre ellas R149 a R158, que son las de la propia ronda 93— **no se ejecutaban aqui**.
    # Es el mismo defecto que la ronda 94 persigue en la formula: un comprobador que se
    # declara completo y cubre el 64 %.
    literales = set(re.findall(r"--solo-([a-z0-9-]+)", texto))
    por_funcion = set(re.findall(r"regla_con_hueco\s+([a-z0-9-]+)", texto))
    banderas = sorted(literales | por_funcion)
    print(
        f"reglas invocadas por la puerta: {len(banderas)}"
        f"  ({len(literales)} literales + {len(por_funcion)} por regla_con_hueco)"
    )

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
