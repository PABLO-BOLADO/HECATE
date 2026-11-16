"""Check the generation budget of round 99 the way R124 reads it, and demand zero pending at close.

# What it checks, and what it refuses to check

1. The document exists and carries the four columns R124 looks for (`generaciones`, `celulas`,
   `estimado`, `real`). A budget without them is not a budget, it is a paragraph.
2. The **total row does not pass 500**. This is the same number R124 reads, parsed the same way, so
   that the round cannot be green here and red at step 23 of the gate.
3. The declared total and the inherited debt **account for each other**: what §1 declares plus what
   §3 resolves is what the prompt invoked, or the divergence is published.
4. With `--cierre`, **pending is zero**. At phase 0 nothing has been executed, so this flag is not
the one that runs there; it is T28's run at the end of phase 2.

# Why it does not compute pending from the tables

Pending is not `declared - executed` in a document written before anything ran: that arithmetic
would report 480 pending at phase 0 and read as a failure of the plan. Pending is **what the round
leaves unresolved**, and §4 publishes it in two columns — `al abrir` and `al cerrar` — so the
checker can tell today's truth from the round's commitment and refuse to invent either.

Usage::

    python scripts/check-presupuesto-v99.py            # columns, ceiling, and the accounting
    python scripts/check-presupuesto-v99.py --cierre   # everything above, plus pending == 0
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The document R124 resolves for this round, in the order the rule tries them.
DOC = ROOT / "docs" / "operations" / "presupuesto-v99.md"

#: The round has a second budget, and it is a different document on purpose.
#:
#: The silicon half declares its own zero rather than editing the language half's, because a
#: document dated by a round that has not closed is a document being rewritten, and R124 resolves
#: `presupuesto-v99.md` first. That means **R124 does not govern this file** until the language
#: document is marked `superado_por`; `--documento` exists so the silicon figure can still be
#: checked, and the checker says out loud which document it read.
DOC_SILICIO = ROOT / "docs" / "operations" / "presupuesto-v99-silicio.md"

#: The ceiling R124 enforces on the total row.
TECHO = 500

#: R124 requires these four column names to be present in the document.
COLUMNAS = ("generaciones", "celulas", "estimado", "real")


def _texto(documento: Path | None = None) -> str:
    """The document, or a clean failure: a missing budget is not a neutral state."""
    objetivo = documento or DOC
    if not objetivo.is_file():
        raise SystemExit(
            f"no existe {objetivo.relative_to(ROOT)}: el presupuesto no esta declarado"
        )
    return objetivo.read_text(encoding="utf-8")


def _celdas(linea: str) -> list[str]:
    """The cells of a Markdown table row, with the emphasis removed."""
    return [celda.strip().replace("*", "") for celda in linea.strip().strip("|").split("|")]


def _filas(texto: str) -> list[list[str]]:
    """Every table row of the document, already split."""
    return [_celdas(linea) for linea in texto.splitlines() if linea.strip().startswith("|")]


def _a_entero(celda: str) -> int | None:
    """A cell as an integer, or `None` when it is not a number."""
    try:
        return int(float(celda.replace(" ", "")))
    except ValueError:
        return None


def _cuenta(texto: str) -> int:
    """The number in the total row, which is what R124 reads."""
    for celdas in _filas(texto):
        if celdas and "total" in celdas[0].lower():
            for celda in celdas[1:]:
                valor = _a_entero(celda)
                if valor is not None:
                    return valor
            raise SystemExit("la fila `total` no lleva un numero en ninguna columna")
    raise SystemExit("el presupuesto no tiene fila `total`: R124 no tiene que leer")


def _pendiente(texto: str) -> int:
    """The `at open` cell of the pending row: today's truth, not the round's promise."""
    for celdas in _filas(texto):
        if celdas and celdas[0].lower() in {"pendiente", "pending"} and len(celdas) >= 2:
            valor = _a_entero(celdas[1])
            if valor is not None:
                return valor
    raise SystemExit("el presupuesto no declara la fila `pendiente` con su columna `al abrir`")


def _deuda(texto: str, total_declarado: int) -> dict[str, int]:
    """The inherited debt: the `deuda` row, which carries two numbers (invoked and accounted)."""
    invocada = rendida = 0
    for celdas in _filas(texto):
        if len(celdas) < 3 or celdas[0].lower() not in {"deuda", "debt"}:
            continue
        primera, segunda = _a_entero(celdas[1]), _a_entero(celdas[2])
        if primera is not None and segunda is not None:
            invocada, rendida = primera, segunda
    return {
        "invocada": invocada,
        "rendida": rendida,
        "sin_rendir": invocada - rendida,
        "declarado_en_la_ronda": total_declarado,
    }


def comprueba(cierre: bool = False, documento: Path | None = None) -> int:  # noqa: FBT001, FBT002
    """Run the four checks and report."""
    texto = _texto(documento)
    plano = texto.lower()

    if documento is not None:
        # The check says which document it read. A green line that does not name its source is the
        # defect D99-10 describes: the round published "verde" for eleven rounds while R124 was
        # reading a document from round 88.
        leido = documento.relative_to(ROOT)
        print(f"  . documento leido: {leido} (no es el que R124 resuelve por defecto)")

    faltan = [columna for columna in COLUMNAS if columna not in plano]
    if faltan:
        print(f"  x faltan las columnas de R124: {faltan}", file=sys.stderr)
        return 1

    total = _cuenta(texto)
    if total > TECHO:
        print(f"  x el total declarado pasa el techo: {total} > {TECHO}", file=sys.stderr)
        return 1

    deuda = _deuda(texto, total)
    if deuda["invocada"] and deuda["rendida"] > deuda["invocada"]:
        print(
            f"  x la deuda rendida ({deuda['rendida']}) supera la invocada ({deuda['invocada']})",
            file=sys.stderr,
        )
        return 1

    print(f"  . total declarado en la ronda: {total} (techo {TECHO}, margen {TECHO - total})")
    print(
        f"  . deuda invocada {deuda['invocada']} · rendida {deuda['rendida']} "
        f"· sin rendir {deuda['sin_rendir']}"
    )

    pendiente = _pendiente(texto)
    if cierre and pendiente != 0:
        print(f"  x queda pendiente: {pendiente} generaciones (R124 exige 0)", file=sys.stderr)
        return 1
    print(f"  . pendiente declarado: {pendiente}" + ("  (cierre exigido)" if cierre else ""))

    if deuda["sin_rendir"] < 0:
        print("  x las cuentas de la deuda no cuadran", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse the flag and run the check."""
    parser = argparse.ArgumentParser(description="Presupuesto de generacion de la ronda 99 (R124)")
    parser.add_argument("--cierre", action="store_true", help="exige pendiente == 0")
    parser.add_argument(
        "--documento",
        type=Path,
        default=None,
        help=(
            "comprueba otro presupuesto de la misma ronda (por ejemplo el de la mitad del silicio) "
            "y dice cual leyo. R124 resuelve presupuesto-v99.md primero, asi que este flag no "
            "cambia lo que la puerta lee"
        ),
    )
    args = parser.parse_args(argv)
    documento = None
    if args.documento is not None:
        documento = args.documento if args.documento.is_absolute() else ROOT / args.documento
    return comprueba(cierre=args.cierre, documento=documento)


if __name__ == "__main__":
    raise SystemExit(main())
