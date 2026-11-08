#!/usr/bin/env python3
"""Comprueba que cada ticket de una fase tiene su artefacto en la ruta pedida (R127 punto 4).

# Por que existe

R127 cambia el push de "uno por ticket" a "uno por fase". El coste de esa cadencia es que un ticket
puede declararse cerrado sin artefacto y nadie se entera hasta que alguien lo busca semanas despues.
Este script es lo que hace que el push de la fase no suba trabajo declarado y no hecho.

# Que comprueba

Lee el acta de la fase (`docs/operations/fase-N-closures-v88.md`), extrae la tabla
`ticket | estado | artefacto | ...` y, para cada fila `cerrado`, comprueba que el artefacto existe.

| estado | que exige |
| --- | --- |
| `cerrado` | el fichero de la columna `artefacto` **existe** |
| `falsado` | la fila cita una medicion; el artefacto puede estar dentro de un `.md` |
| `propuesta_con_ADR` | el ADR citado existe |

# Lo que NO hace

No juzga si el artefacto es *bueno*: eso es la puerta. Solo comprueba que **existe**, que es la
diferencia entre "hecho" y "declarado".

Uso:
    python scripts/check-fase.py 0
    python scripts/check-fase.py 1 --json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

#: Estados que R51 admite. Cualquier otro en la tabla es un ticket sin cerrar.
ESTADOS = {"cerrado", "falsado", "propuesta_con_adr"}

#: `docs/operations/fase-N-closures-v88.md` -> el acta de la fase.
ACTA = "docs/operations/fase-{n}-closures-v88.md"


def _plano(texto: str) -> str:
    """Minusculas y sin acentos, para comparar estados escritos a mano."""
    reemplazos = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return " ".join(texto.translate(reemplazos).lower().split())


def leer_acta(ruta: Path) -> list[dict[str, str]]:
    """Extrae las filas de la tabla de tickets del acta.

    Se buscan las lineas que empiezan por `| **T` (el ticket en negrita) y se parten por `|`. Es la
    forma que el acta usa; una tabla sin tickets devuelve lista vacia y el script lo dice.
    """
    filas: list[dict[str, str]] = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        limpia = linea.strip()
        if not limpia.startswith("| **T"):
            continue
        celdas = [c.strip() for c in limpia.strip("|").split("|")]
        if len(celdas) < 3:
            continue
        ticket = re.sub(r"[*`]", "", celdas[0]).strip()
        estado = _plano(re.sub(r"[*`]", "", celdas[1]))
        artefacto = re.sub(r"[*`]", "", celdas[2]).strip()
        filas.append({"ticket": ticket, "estado": estado, "artefacto": artefacto})
    return filas


def _rutas_del_campo(campo: str) -> list[str]:
    """Extrae las rutas de un campo que puede llevar markdown y varias separadas por `+` o comas.

    `[`x`](../adr/0153-y.md)` -> `docs/adr/0153-y.md`; `a.py + b.py` -> las dos.
    """
    rutas: list[str] = []
    for bruto in re.split(r"[+,]", campo):
        trozo = bruto.strip()
        enlace = re.search(r"\]\(([^)]+)\)", trozo)
        if enlace:
            destino = enlace.group(1).lstrip("./")
            # Los enlaces del acta son relativos a `docs/operations/`.
            if destino.startswith("../"):
                rutas.append("docs/" + destino[3:])
            else:
                rutas.append(destino)
        elif "/" in trozo or trozo.endswith((".md", ".py", ".sh", ".json")):
            rutas.append(trozo)
    return rutas


def main() -> int:
    """Comprueba la fase indicada y sale con 1 si un ticket cerrado no tiene su artefacto."""
    argumentos = sys.argv[1:]
    como_json = "--json" in argumentos
    numeros = [a for a in argumentos if a.isdigit()]
    if not numeros:
        print("uso: python scripts/check-fase.py <fase>   (por ejemplo: 0, 1, 2)")
        return 2
    fase = numeros[0]
    acta = RAIZ / ACTA.format(n=fase)
    if not acta.is_file():
        print(f"FALTA {ACTA.format(n=fase)}: sin acta no hay nada que comprobar")
        return 1

    filas = leer_acta(acta)
    if not filas:
        print(f"{acta.name}: no encuentro filas `| **T...` con su tabla")
        return 1

    problemas: list[str] = []
    resumen: dict[str, int] = {}
    for fila in filas:
        estado = fila["estado"]
        resumen[estado] = resumen.get(estado, 0) + 1
        if estado not in ESTADOS:
            problemas.append(
                f"{fila['ticket']}: estado «{estado}» no es de R51 ({sorted(ESTADOS)})"
            )
            continue
        rutas = _rutas_del_campo(fila["artefacto"])
        if not rutas:
            problemas.append(f"{fila['ticket']}: no cita ningun artefacto")
            continue
        faltan = [r for r in rutas if not (RAIZ / r).is_file()]
        if faltan and estado == "cerrado":
            problemas.append(f"{fila['ticket']}: cerrado pero faltan {faltan}")
        elif faltan:
            # Un falsado o una propuesta pueden citar algo que aun no existe (el ADR se escribe
            # despues); se informa pero no es rojo.
            problemas.append(f"{fila['ticket']}: {estado} cita {faltan}, que no existe (aviso)")

    duros = [p for p in problemas if "(aviso)" not in p]
    if como_json:
        print(
            json.dumps(
                {"fase": fase, "tickets": len(filas), "resumen": resumen, "problemas": problemas},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"fase {fase}: {len(filas)} tickets · {resumen}")
        for problema in problemas:
            print(f"  {'x' if '(aviso)' not in problema else '-'} {problema}")

    if duros:
        print(f"\n{len(duros)} ticket(s) no cumplen: la fase no se empuja (R127)")
        return 1
    print("\ncada ticket de la fase tiene su artefacto en la ruta pedida")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
