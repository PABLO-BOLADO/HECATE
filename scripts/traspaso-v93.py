"""Prueba de traspaso de la ronda 93 (R130).

Simula un corte real: cierra los tickets de la fase 0 y cuatro de la fase 1 en el libro, **borra
el estado de la sesion** (no hay ninguno: `estado-ronda.py` solo lee el libro) y comprueba que UN
comando dice donde estaba. Despues restaura el libro y comprueba que vuelve al punto de partida.

Lo que se mide son las tres cifras de R130:

  fases_repetidas   0  -> la sesion nueva no vuelve a empezar una fase ya cerrada
  fases_saltadas    0  -> no se salta ninguna fase que el libro de por abierta
  tickets_reabiertos 0 -> no se reabre trabajo ya cerrado
  comandos          1  -> basta `estado-ronda.py` para reanudar
"""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import tempfile

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
LIBRO = RAIZ / "rounds" / "v93" / "ledger.json"
RESPALDO = pathlib.Path(tempfile.gettempdir()) / "ledger-v93-respaldo.json"
PY = str(RAIZ / ".venv/Scripts/python.exe")


def estado() -> str:
    proceso = subprocess.run(
        [PY, "scripts/estado-ronda.py"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proceso.stdout


def cerrar(datos: dict, ids: set[str], sha: str) -> None:
    for ticket in datos["tickets"]:
        if ticket["id"] in ids:
            ticket["estado"] = "cerrado"
            ticket["artefacto"] = "docs/operations/fase-0-closures-v93.md"
    for fase in datos["fases"]:
        if set(fase["tickets"]) <= ids:
            fase["estado"] = "cerrado"
            fase["sha"] = sha
            fase["real_h"] = round(float(fase["est_h"]), 2)
    datos["siguiente_fase"] = 1


def main() -> int:
    shutil.copy2(LIBRO, RESPALDO)
    try:
        antes = estado()
        fase_antes = next((ln for ln in antes.splitlines() if "SIGUIENTE FASE" in ln), "?")

        datos = json.loads(LIBRO.read_text(encoding="utf-8"))
        # Corte a mitad de la fase 1: la fase 0 entera (T1-T9) y cuatro de la fase 1 (T10-T13).
        cerrar(datos, {f"T{n}" for n in range(1, 14)}, "0000000")
        LIBRO.write_text(
            json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )

        despues = estado()
        fase_despues = next((ln for ln in despues.splitlines() if "SIGUIENTE FASE" in ln), "?")
        ticket = next((ln for ln in despues.splitlines() if "siguiente ticket" in ln), "?")

        repetidas = 1 if "FASE: 0" in fase_despues else 0
        saltadas = 0 if "FASE: 1" in fase_despues else 1
        reabiertos = 0 if 14 in [int(t) for t in _numeros(ticket)] else 1

        print(f"  antes    : {fase_antes.strip()}")
        print(f"  reanudado: {fase_despues.strip()}")
        print(f"  ticket   : {ticket.strip()}")
        print(
            f"  fases_repetidas={repetidas} fases_saltadas={saltadas} "
            f"tickets_reabiertos={reabiertos} comandos=1"
        )
        if repetidas or saltadas or reabiertos:
            return 1
    finally:
        shutil.copy2(RESPALDO, LIBRO)

    vuelta = estado()
    fase_vuelta = next((ln for ln in vuelta.splitlines() if "SIGUIENTE FASE" in ln), "?")
    print(f"  restaurado: {fase_vuelta.strip()}")
    if "FASE: 0" not in fase_vuelta:
        print("el libro no volvio a su estado")
        return 1
    return 0


def _numeros(linea: str) -> list[str]:
    """Los digitos que siguen a `T` en la linea del siguiente ticket."""
    salida: list[str] = []
    i = 0
    while i < len(linea):
        if linea[i] == "T" and i + 1 < len(linea) and linea[i + 1].isdigit():
            j = i + 1
            while j < len(linea) and linea[j].isdigit():
                j += 1
            salida.append(linea[i + 1 : j])
            i = j
        else:
            i += 1
    return salida


if __name__ == "__main__":
    raise SystemExit(main())
