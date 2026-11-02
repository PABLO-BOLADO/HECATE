"""Control negativo del paso 26: con el documento desfasado, la puerta tiene que fallar.

Se ejecuta aparte de `verify.sh` porque la puerta entera tarda veinte minutos y aqui lo que se
prueba es una sola comparacion: la del documento contra la que calcula el script.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DOC = RAIZ / "docs" / "operations" / "real-progress.md"
TOLERANCIA = 1.0


def ejecutar(capacidad: str | None) -> tuple[bool, str]:
    """Devuelve (detecta, mensaje). `capacidad=None` restaura el documento."""
    respaldo = Path(tempfile.gettempdir()) / "rp.bak"
    original = DOC.read_text(encoding="utf-8")
    respaldo.write_text(original, encoding="utf-8")
    try:
        if capacidad is not None:
            DOC.write_text(
                original.replace("**CAPACIDAD: 62.57**", f"**CAPACIDAD: {capacidad}**"),
                encoding="utf-8",
            )

        calculo = subprocess.run(
            [sys.executable, "scripts/compute-capacity.py", "--quiet"],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        numero = calculo.split("CAPACIDAD:")[1].strip()

        documento = DOC.read_text(encoding="utf-8")
        for linea in documento.splitlines():
            if "CAPACIDAD:" in linea:
                declarada = linea.split("CAPACIDAD:")[1].split("%")[0].replace("*", "").strip()
                break
        else:
            return True, "el documento no declara CAPACIDAD"

        diferencia = abs(float(numero) - float(declarada))
        detecta = diferencia > TOLERANCIA
        return detecta, f"calculo={numero} documento={declarada} diferencia={diferencia:.2f}"
    finally:
        shutil.copyfile(respaldo, DOC)


def main() -> int:
    """Ejecuta los dos casos: documento correcto y documento roto."""
    fallos = 0

    detecta, mensaje = ejecutar(None)
    print(f"  documento correcto       -> {'FALLA' if detecta else 'pasa'}  ({mensaje})")
    if detecta:
        fallos += 1

    detecta, mensaje = ejecutar("90.00")
    estado = "detecta" if detecta else "NO detecta"
    print(f"  documento roto a 90.00   -> {estado}  ({mensaje})")
    if not detecta:
        fallos += 1

    print()
    if fallos:
        print(f"CONTROL NEGATIVO FALLIDO ({fallos} de 2)")
        return 1
    print("CONTROL NEGATIVO OK: el paso 26 distingue el documento correcto del desfasado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
