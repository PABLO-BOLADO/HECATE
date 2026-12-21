"""Demuestra que `preflight.sh` sabe fallar (R1: un check que no se ha visto fallar no es un check).

Rompe a proposito una regla de estilo en un fichero versionado, pasa el preflight, comprueba que
sale en rojo y **restaura el fichero byte a byte**. Si el preflight sale en verde con el arbol
roto, el preflight no mira lo que dice mirar.

# El defecto que esta version corrige

La primera version devolvia `1` dentro del `finally` de la restauracion. Un `return` en un `finally`
**silencia la excepcion** que se estaba propagando (B012): si el script moria a mitad, la excepcion
desaparecia y el codigo de salida era el del `return`. Se restaura en el `finally` sin devolver
nada, y las comprobaciones van **despues**, no dentro.

Uso::

    .venv/Scripts/python.exe scripts/preflight-sabe-fallar.py
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
OBJETIVO = RAIZ / "scripts" / "cuenta-reglas.py"

#: Una linea que `ruff` rechaza por longitud. Se anade al final de un fichero versionado.
BASURA = "# " + "x" * 140 + "\n"


def _bash() -> str:
    """Un `bash` que ejecute de verdad, no el stub de WSL que resuelve `bash` en este equipo."""
    return shutil.which("bash") or "bash"


def corre_preflight() -> tuple[int, str]:
    """Ejecuta el preflight y devuelve `(codigo, salida)`."""
    proceso = subprocess.run(
        [_bash(), "scripts/preflight.sh"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proceso.returncode, proceso.stdout + proceso.stderr


def _sale_en_verde(salida: str) -> bool:
    """`True` si el preflight se declaro en verde de verdad, no solo si devolvio cero."""
    return re.search(r"preflight en verde", salida, re.IGNORECASE) is not None


def main() -> int:
    """Rompe, comprueba el rojo, restaura y comprueba el verde."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    original = OBJETIVO.read_bytes()
    huella = hashlib.sha256(original).hexdigest()
    print(f"sha256 original de {OBJETIVO.name}: {huella}")

    rojo = False
    salida = ""
    try:
        OBJETIVO.write_bytes(original + BASURA.encode("utf-8"))
        codigo, salida = corre_preflight()
        rojo = codigo != 0 or "PREFLIGHT EN ROJO" in salida
        print(f"con la linea de 147 caracteres: rc={codigo} rojo={rojo}")
    finally:
        # Restaurar **siempre**, y sin devolver nada desde aqui: un `return` en un `finally`
        # silencia la excepcion que se estaba propagando.
        OBJETIVO.write_bytes(original)

    restaurado = hashlib.sha256(OBJETIVO.read_bytes()).hexdigest() == huella
    print(f"restaurado byte a byte: {restaurado}")
    if not restaurado:
        print("  x el fichero NO se restauro: el arbol queda roto", file=sys.stderr)
        return 1
    if not rojo:
        print("  x el preflight NO sabe fallar: comprueba lo que dice comprobar", file=sys.stderr)
        print(salida[-1500:], file=sys.stderr)
        return 1

    codigo, salida = corre_preflight()
    verde = _sale_en_verde(salida)
    print(f"tras restaurar: rc={codigo} verde={verde}")
    return 0 if codigo == 0 and verde else 1


if __name__ == "__main__":
    raise SystemExit(main())
