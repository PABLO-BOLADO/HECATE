#!/usr/bin/env python
"""Tabula un log de `verify.sh` en una tabla markdown.

# Por qué existe

`docs/operations/gate-timing-v88.md` publica **cuánto cuesta cada uno de los 105 pasos**. Esa tabla
no se escribe a mano: se genera desde el log de una corrida real con este script. Un número que no
se puede recalcular desde el artefacto que lo produjo es un número que alguien pudo escribir de
memoria, y en esta ronda ya han aparecido tres así.

Los tiempos sólo se emiten cuando la puerta corre con `VERIFY_HOOK=1` (es lo que enciende el
cronómetro de `transcurrido` en `scripts/verify.sh`), así que la tabla se genera siempre desde una
corrida de ese tipo.

Uso:
    bash scripts/verify.sh > /tmp/gate.log 2>&1        # con VERIFY_HOOK=1
    python scripts/tabulate-gate.py /tmp/gate.log      # tabla markdown
    python scripts/tabulate-gate.py /tmp/gate.log --json
    python scripts/tabulate-gate.py /tmp/gate.log --out docs/operations/gate-timing-v88.md

`--out` escribe **el fichero desde Python**, en UTF-8, y no por redireccion de la shell: la consola
de Windows usa su pagina de codigos y el `>` de bash escribe en ella, asi que un `>` producia un
fichero con `0xb7` donde iba `·` y el JSON no se podia releer. Un artefacto que no se puede releer
no se puede recalcular, y entonces la cifra la pudo escribir cualquiera.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# El log lleva colores ANSI; sin quitarlos, el título de cada paso acaba con `\x1b[0m` pegado.
ANSI = re.compile(r"\x1b\[[0-9;]*m")
PASO = re.compile(r"^\[(\d+)/(\d+)\]\s+(.*)$")
MILIS = re.compile(r"^\s+\((\d+) ms\)\s*$")
VEREDICTO = re.compile(r"^\s+([✔✘!])\s+(.*)$")


def parsear(texto: str) -> list[dict[str, object]]:
    """Devuelve un registro por paso: número, título, milisegundos y veredicto."""
    pasos: list[dict[str, object]] = []
    total = 0
    for linea in ANSI.sub("", texto).splitlines():
        paso = PASO.match(linea)
        if paso:
            total = int(paso.group(2))
            pasos.append(
                {
                    "paso": int(paso.group(1)),
                    "total": total,
                    "titulo": paso.group(3).strip(),
                    "ms": None,
                    "veredicto": "",
                }
            )
            continue
        if not pasos:
            continue
        milis = MILIS.match(linea)
        if milis:
            pasos[-1]["ms"] = int(milis.group(1))
            continue
        veredicto = VEREDICTO.match(linea)
        if veredicto and not pasos[-1]["veredicto"]:
            pasos[-1]["veredicto"] = veredicto.group(2).strip()
    return pasos


def tabla(pasos: list[dict[str, object]]) -> str:
    """Tabla markdown con el coste de cada paso, ordenada por número de paso."""
    lineas = [
        "| paso | qué comprueba | ms | veredicto |",
        "| ---: | --- | ---: | --- |",
    ]
    for paso in pasos:
        ms = paso["ms"]
        celda = "—" if ms is None else f"{ms:,}".replace(",", ".")
        veredicto = paso["veredicto"] or "—"
        lineas.append(f"| {paso['paso']} | {paso['titulo']} | {celda} | {veredicto} |")
    return "\n".join(lineas)


def main(argv: list[str]) -> int:
    """Punto de entrada: lee el log y escribe la tabla o el JSON."""
    if len(argv) < 2:
        print(__doc__)
        return 2
    ruta = Path(argv[1])
    if not ruta.is_file():
        print(f"no existe el log: {ruta}", file=sys.stderr)
        return 1
    pasos = parsear(ruta.read_text(encoding="utf-8", errors="replace"))
    medidos = [p["ms"] for p in pasos if isinstance(p["ms"], int)]
    resumen = {
        "pasos": len(pasos),
        "total_declarado": pasos[0]["total"] if pasos else 0,
        "medidos": len(medidos),
        "suma_ms": sum(cast_int(medidos)),
        "max_ms": max(cast_int(medidos)) if medidos else 0,
    }
    if "--json" in argv[2:]:
        texto = json.dumps({"resumen": resumen, "pasos": pasos}, ensure_ascii=False, indent=2)
    else:
        texto = tabla(pasos)
        texto += (
            f"\n\n{resumen['medidos']} de {resumen['pasos']} pasos medidos · "
            f"suma {resumen['suma_ms'] / 1000:.1f} s · "
            f"el más caro {resumen['max_ms'] / 1000:.1f} s · "
            f"total declarado {resumen['total_declarado']}\n"
        )
    destino = None
    if "--out" in argv[2:]:
        indice = argv.index("--out", 2)
        if indice + 1 >= len(argv):
            print("--out necesita una ruta", file=sys.stderr)
            return 2
        destino = Path(argv[indice + 1])
    if destino is not None:
        destino.write_text(texto, encoding="utf-8", newline="\n")
        print(f"escrito {destino} ({len(texto)} B)")
    else:
        sys.stdout.write(texto)
    return 0


def cast_int(valores: list[object]) -> list[int]:
    """Estrecha a `int` para que el resumen sume números y no objetos."""
    return [v for v in valores if isinstance(v, int)]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
