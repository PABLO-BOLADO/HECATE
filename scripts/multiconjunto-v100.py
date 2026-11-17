"""The multiset of numbers, original against translated, for one batch (R183).

# The defect it closes

The diff of a translation is enormous, and it hides changes of figures: a `git diff -w` over a
translated document is useless. R183 asks a closed batch to publish `numeros_distintos` and
`apariciones` **for the original and for the translation**, with the command that produced them, so
that "the translation did not touch a number" is a figure somebody can recompute.

# What it counts, and what it does not

Every run of digits in the raw text, including those inside `code` and inside link targets. That is
deliberate: a number that moves inside a code span is a figure that moves, and stripping code before
counting would be the instrument deciding which figures matter.

It does **not** compare the prose. Two documents can hold the same numbers and say the opposite,
which is why R183 is a floor and not a proof.

Usage:
    python scripts/multiconjunto-v100.py --lote lote1 [--ref HEAD] [--escribe]
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
LOTES: Final[Path] = RAIZ / "examples" / "lotes-v100.json"

NUMERO: Final[re.Pattern[str]] = re.compile(r"\d+")

#: The literal command this script runs, published in the artefact so nobody has to guess it.
COMANDO: Final[str] = "python scripts/multiconjunto-v100.py --lote <lote> --ref HEAD"


def _git(ruta: str, referencia: str) -> str:
    """The document as it was at `referencia`, read through git and not through a copy."""
    # A bare `git` is flagged by S607 for a reason: on the PATH it may be a shim, or something else.
    ejecutable = shutil.which("git")
    if not ejecutable:
        raise SystemExit("no hay git en el PATH: sin el no hay original contra el que comparar")
    hecho = subprocess.run(
        [ejecutable, "show", f"{referencia}:{ruta}"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if hecho.returncode != 0:
        raise SystemExit(f"no se pudo leer {ruta} en {referencia}: {hecho.stderr.strip()}")
    return hecho.stdout


def _lado(texto: str) -> dict[str, int]:
    """The two published figures of one side: distinct numbers, and how many times they appear."""
    numeros = NUMERO.findall(texto)
    return {"numeros_distintos": len(set(numeros)), "apariciones": len(numeros)}


def _multiconjunto(texto: str) -> collections.Counter[str]:
    """The multiset itself: what has to be identical, not just its two summary figures."""
    return collections.Counter(NUMERO.findall(texto))


def mide(lote: str, referencia: str) -> dict[str, object]:
    """Compare every document of one batch against its version at `referencia`."""
    if not LOTES.is_file():
        raise SystemExit(
            f"falta {LOTES.relative_to(RAIZ)}: python scripts/lote-v100.py --declara todos"
        )
    datos = json.loads(LOTES.read_text(encoding="utf-8"))
    fila = next((f for f in datos["lotes"] if f["id"] == lote), None)
    if fila is None:
        raise SystemExit(f"no hay ningun lote llamado `{lote}`")

    original: collections.Counter[str] = collections.Counter()
    traducido: collections.Counter[str] = collections.Counter()
    documentos = []
    for ruta in fila["documentos"]:
        antes = _git(ruta, referencia)
        ahora = (RAIZ / ruta).read_text(encoding="utf-8")
        original += _multiconjunto(antes)
        traducido += _multiconjunto(ahora)
        documentos.append(
            {
                "ruta": ruta,
                "original": _lado(antes),
                "traducido": _lado(ahora),
                "identico": _multiconjunto(antes) == _multiconjunto(ahora),
            }
        )

    return {
        "referencia": referencia,
        "original": {
            "numeros_distintos": len(original),
            "apariciones": sum(original.values()),
        },
        "traducido": {
            "numeros_distintos": len(traducido),
            "apariciones": sum(traducido.values()),
        },
        "multiconjunto_identico": original == traducido,
        "solo_en_el_original": dict(original - traducido),
        "solo_en_el_traducido": dict(traducido - original),
        "comando": COMANDO,
        "documentos": documentos,
    }


def main(argv: list[str] | None = None) -> int:
    """Measure one batch, and write the figures into the batch artefact when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lote", required=True)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--escribe", action="store_true")
    args = parser.parse_args(argv)

    cifras = mide(args.lote, args.ref)
    print(
        f"  original   {cifras['original']['numeros_distintos']} distintos, "
        f"{cifras['original']['apariciones']} apariciones"
    )
    print(
        f"  traducido  {cifras['traducido']['numeros_distintos']} distintos, "
        f"{cifras['traducido']['apariciones']} apariciones"
    )
    print(f"  multiconjunto identico: {cifras['multiconjunto_identico']}")
    if not cifras["multiconjunto_identico"]:
        print(f"    solo en el original:   {cifras['solo_en_el_original']}")
        print(f"    solo en el traducido:  {cifras['solo_en_el_traducido']}")
        return 1

    if args.escribe:
        datos = json.loads(LOTES.read_text(encoding="utf-8"))
        for fila in datos["lotes"]:
            if fila["id"] == args.lote:
                fila["cifras"] = cifras
        LOTES.write_text(
            json.dumps(datos, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  escrito {LOTES.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
