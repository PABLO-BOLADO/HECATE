#!/usr/bin/env python3
"""Demuestra que el contador de reglas sube en uno al anadir una, y que la restauracion es exacta.

# Por que existe

El T7 del prompt 98 pide *"anadir una de prueba y comprobar que el numero sube en 1"*. Una cifra que
solo se ha visto subir no demuestra nada: hay que ver tambien que **baja** al quitarla, y que el
fichero vuelve a ser **el mismo byte a byte**. La ronda 94 pago caro lo contrario: una bandera
duplicada se guardo encima de otra, el numero de pasos subio y **el de reglas ejecutadas no**.

Este script no toca el arbol de forma permanente: escribe, mide, restaura y compara el `sha256`.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CHECK = RAIZ / "scripts" / "check-rules.py"
PY = sys.executable

#: La regla de prueba: una comprobacion **y su bandera**. Hacen falta las dos.
#:
#: # Lo que esta prueba encontro en su primera version
#:
#: La primera version anadia solo la tupla `COMPROBACIONES_PRUEBA_T7` y **el contador no se movio**:
#: `cuenta-reglas.py` cuenta **banderas despachadas**, no tuplas escritas. Es el defecto de la ronda
#: 94 en su forma espejo —alli una bandera duplicada hizo subir los pasos sin subir las reglas; aqui
#: una comprobacion sin bandera existe y no la ve nadie—. Se publica porque el censo de R145 cuenta
#: lo mismo: una regla sin bandera invocada no gobierna.
TUPLA_PRUEBA = """
# --- prueba del T7 de la ronda 98: se borra al terminar ---
COMPROBACIONES_PRUEBA_T7 = (("regla 999 · prueba del contador", lambda: True),)
"""

BANDERA_PRUEBA = (
    '        "--solo-prueba-t7": (\n'
    "            COMPROBACIONES_PRUEBA_T7,\n"
    '            "prueba del contador · T7",\n'
    "        ),\n"
)


def cuenta() -> tuple[int, int]:
    """(tuplas, banderas registradas) segun el contador del proyecto."""
    salida = subprocess.run(
        [PY, str(RAIZ / "scripts" / "cuenta-reglas.py")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(RAIZ),
        check=False,
    ).stdout
    tuplas = int(re.search(r"comprobaciones que ejecutan\s*:\s*(\d+)", salida).group(1))
    banderas = int(re.search(r"banderas --solo-\* en el registro\s*:\s*(\d+)", salida).group(1))
    return tuplas, banderas


def main() -> int:
    original = CHECK.read_bytes()
    huella = hashlib.sha256(original).hexdigest()
    print(f"sha256 original: {huella}")

    antes = cuenta()
    print(f"antes : {antes[0]} comprobaciones, {antes[1]} banderas")

    # La tupla va al final del fichero y la bandera **dentro** del diccionario `solos`, que es
    # donde `cuenta-reglas.py` la busca. Las dos cosas o el contador no se mueve.
    texto = original.decode("utf-8") + TUPLA_PRUEBA
    marca = "    solos = {\n"
    if marca not in texto:
        print("  x no se encuentra el diccionario `solos`", file=sys.stderr)
        return 1
    texto = texto.replace(marca, marca + BANDERA_PRUEBA, 1)
    CHECK.write_text(texto, encoding="utf-8", newline="\n")
    try:
        durante = cuenta()
        print(f"con la prueba anadida: {durante[0]} comprobaciones, {durante[1]} banderas")
    finally:
        CHECK.write_bytes(original)

    despues = cuenta()
    print(f"despues de restaurar : {despues[0]} comprobaciones, {despues[1]} banderas")

    restaurada = hashlib.sha256(CHECK.read_bytes()).hexdigest()
    print(f"sha256 restaurado: {restaurada}")

    problemas = []
    if durante[0] != antes[0] + 1:
        problemas.append(f"el contador de comprobaciones no subio en 1: {antes[0]} -> {durante[0]}")
    if durante[1] != antes[1] + 1:
        problemas.append(f"el contador de banderas no subio en 1: {antes[1]} -> {durante[1]}")
    if despues != antes:
        problemas.append(f"el contador no volvio al valor de partida: {antes} -> {despues}")
    if restaurada != huella:
        problemas.append("el fichero NO se restauro byte a byte")
    if problemas:
        for p in problemas:
            print(f"  x {p}", file=sys.stderr)
        return 1
    print()
    print("el contador sube en 1, baja al quitarla y el fichero queda identico")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
