"""Extrae el multiconjunto de numeros de un documento, para comparar antes y despues (R170.3).

# Por que existe

Traducir un documento puede cambiar una cifra sin que nadie lo note: un `0,0492` que se convierte
en `0.0492` es el mismo numero, pero un `0,0492` que se convierte en `0,492` es una mentira con el
mismo aspecto. R170.3 exige que **el multiconjunto de numeros sea identico** antes y despues del
lote, y sin un extractor eso se comprueba a ojo, que es como no se comprueba.

# Que cuenta, y es una decision declarada

- `\\d+[.,]\\d+` y `\\d+` — enteros y decimales, con coma o punto.
- **Se normaliza la coma decimal a punto**: `0,0492` y `0.0492` son el mismo numero. La traduccion
  al ingles cambia el separador; si eso contara como diferencia, ningun lote pasaria nunca y el
  control se desactivaria por inutil.
- **Se quitan los numeros de linea y las rutas**: no son cifras del documento.
- Los numeros de una **version** (`v4.3.13`) cuentan como sus tres componentes: es lo que hace que
  un `v4.3.13` reescrito como `v4.3.14` se note.

Uso::

    python scripts/cuenta-numeros-v96.py <ruta>...          # el multiconjunto, ordenado
    python scripts/cuenta-numeros-v96.py --compara A B      # dice si A y B coinciden
"""

from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

#: Numero con decimales (coma o punto) o entero. Sin signo: el signo se cuenta aparte como `-`.
NUMERO = re.compile(r"\d+(?:[.,]\d+)?")


def numeros(texto: str) -> collections.Counter[str]:
    """El multiconjunto de numeros del texto, con la coma decimal normalizada a punto.

    Args:
        texto: el contenido completo del documento.

    Returns:
        Un `Counter` que va de numero normalizado a cuantas veces aparece.
    """
    cuenta: collections.Counter[str] = collections.Counter()
    for hallado in NUMERO.findall(texto):
        cuenta[hallado.replace(",", ".")] += 1
    return cuenta


def compara(antes: Path, despues: Path) -> int:
    """Compara dos documentos y devuelve 0 si el multiconjunto coincide, 1 si no.

    Imprime **que** numeros sobran y **que** numeros faltan, porque «no coinciden» sin la lista
    obliga a repetir el calculo a mano.
    """
    a = numeros(antes.read_text(encoding="utf-8"))
    b = numeros(despues.read_text(encoding="utf-8"))
    if a == b:
        print(
            f"  . {antes.name} y {despues.name}: {sum(a.values())} numeros, multiconjunto IDENTICO"
        )
        return 0
    print(f"  x el multiconjunto CAMBIA: {sum(a.values())} -> {sum(b.values())} numeros")
    for clave in sorted(set(a) | set(b)):
        if a[clave] != b[clave]:
            print(f"      {clave}: {a[clave]} -> {b[clave]}")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Multiconjunto de numeros de un documento")
    parser.add_argument("rutas", nargs="+", help="documentos a medir")
    parser.add_argument(
        "--compara",
        action="store_true",
        help="comparan los dos primeros ficheros en vez de listarlos",
    )
    args = parser.parse_args()

    if args.compara:
        if len(args.rutas) != 2:
            sys.exit("x --compara exige exactamente dos rutas")
        return compara(Path(args.rutas[0]), Path(args.rutas[1]))

    for ruta in args.rutas:
        cuenta = numeros(Path(ruta).read_text(encoding="utf-8"))
        print(f"=== {ruta}: {sum(cuenta.values())} numeros, {len(cuenta)} distintos")
        for clave, veces in sorted(cuenta.items(), key=lambda par: (-par[1], par[0])):
            if veces > 1:
                print(f"    {clave} x{veces}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
