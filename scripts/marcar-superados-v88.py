#!/usr/bin/env python3
"""Marca el artefacto de eje que una regla anterior dejo superado (R123, ADR 0154).

# Que hace, y que NO hace

Escribe `superado_por: "<fichero>"` en el artefacto que **no** manda, y nada mas. **No borra** el
artefacto --es la fuente de una cifra publicada y un artefacto fechado es la prueba de lo que se
midio ese dia-- y **no recablea** la formula: `ARTEFACTOS_DE_EJE` ya apunta al bueno y cambiarlo
aqui desharia R113 en silencio.

# Por que un script y no una edicion a mano

`eje-cobertura-coste-v87.json` lo regenera `build-ejes-v82.py --salida=v87`. Una edicion a mano
desaparece la proxima vez que alguien regenere, y el defecto vuelve sin que nadie lo note. Un script
idempotente se puede volver a correr tras cada regeneracion y deja el arbol igual.

Uso:
    python scripts/marcar-superados-v88.py            # aplica
    python scripts/marcar-superados-v88.py --check     # solo informa, sale 1 si hay algo sin marcar
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"

#: Artefacto superado -> artefacto vigente. La direccion la fija la regla que recableo el numerador:
#: R113 (ADR 0140) decidio que el numerador bueno es `sintesis_por_tipo`, asi que el artefacto que
#: mide con `seleccion` es el superado. **No se elige por el resultado**: recablear al reves bajaria
#: la capacidad 0,12 puntos y no es lo que el eje mide.
SUPERADOS: dict[str, str] = {
    "eje-cobertura-coste-v87.json": "eje-cobertura-v86.json",
}


def main() -> int:
    """Aplica o comprueba la marca `superado_por` en los artefactos declarados."""
    solo_comprobar = "--check" in sys.argv[1:]
    cambios = 0
    for superado, vigente in SUPERADOS.items():
        ruta_superado = EJEMPLOS / superado
        ruta_vigente = EJEMPLOS / vigente
        if not ruta_superado.is_file() or not ruta_vigente.is_file():
            print(f"FALTA {superado} o {vigente}: no se marca nada")
            return 1
        datos = json.loads(ruta_superado.read_text(encoding="utf-8"))
        if datos.get("superado_por") == vigente:
            print(f"  . {superado} ya declara superado_por={vigente}")
            continue
        if solo_comprobar:
            print(f"  x {superado} NO declara superado_por={vigente}")
            cambios += 1
            continue
        datos["superado_por"] = vigente
        datos["superado_motivo"] = (
            f"R113 (ADR 0140) recableo el numerador de este eje a `sintesis_por_tipo`; "
            f"el artefacto "
            f"que mide con `seleccion` queda superado por {vigente} y no lo lee la formula (R123)"
        )
        ruta_superado.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"  * {superado} -> superado_por={vigente}")
        cambios += 1
    if solo_comprobar and cambios:
        return 1
    print(f"{cambios} artefacto(s) actualizado(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
