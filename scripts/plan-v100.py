"""Round 100 · the plan: twelve debts with their five fields, ordered by margin per hour.

(R174, R176)

# What this adds to `deuda-v100.py`

`deuda-v100.py` prices the debts that belong to the capacity formula. This script is the **plan**:
it takes those rows, adds the four debts that do not score but block the round (the language, the
gate, the two dark silicon classes and the Jetson), and writes the single table an operator can act
on. Twelve rows, each with `criterio`, `fecha`, `que_pasa_si_falla`, `coste` and an owner (R174,
R26). A row missing one of the five is not written.

# The order, fixed before the rows exist

    margin in points / cost in hours

Debts that score nothing are ordered by what they cost, because a plan that puts a zero-margin item
first has to justify it. The Jetson is the exception and it is declared: it is the largest margin
that costs no tokens, and it is blocked on hardware, not on hours.

Usage:
    python scripts/plan-v100.py --escribe
    python scripts/plan-v100.py --jetson
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "plan-v100.json"
DOC: Final[Path] = RAIZ / "docs" / "operations" / "plan-v100.md"

CRITERIO: Final[str] = (
    "margin in points / cost in hours. Fixed on 2026-11-17, before the table was built"
)

#: The four debts that score nothing and block the round anyway. Their margins are zero by
#: construction and that is published, not hidden (R11).
SIN_PUNTOS: Final[tuple[dict[str, Any], ...]] = (
    {
        "deuda": "the language debt",
        "item": None,
        "margen_puntos": 0.0,
        "coste_h": 374.0,
        "riesgo": "alto",
        "criterio": ("the census of documents above the threshold falls and no new lot enters"),
        "fecha": "lots 2 to 7, rounds 100 to 104",
        "que_pasa_si_falla": (
            "the census is published without falling and the lot is reverted (R189)"
        ),
        "dueno": "T30 · scripts/idioma-v100.py --censo",
        "pide": "software",
        "commando": "python scripts/idioma-v100.py --censo",
    },
    {
        "deuda": "the gate, two runs per push",
        "item": None,
        "margen_puntos": 0.0,
        "coste_h": 1.1,
        "riesgo": "medio",
        "criterio": ("one run per push with a plain `git push` and a clean tree (R186)"),
        "fecha": "round 100, phase 3",
        "que_pasa_si_falla": "65 minutes keep being spent that nobody reads",
        "dueno": "T77 · scripts/corridas-puerta-v100.py",
        "pide": "software",
        "commando": "python scripts/corridas-puerta-v100.py",
    },
    {
        "deuda": "the iGPU and the NPU, with no backend",
        "item": None,
        "margen_puntos": 0.0,
        "coste_h": 6.0,
        "riesgo": "medio",
        "criterio": ("a device answers, or `not measured` with its command and its literal error"),
        "fecha": "round 100, phase 3",
        "que_pasa_si_falla": ("`not measured` is published with the command that tried it (R10)"),
        "dueno": "T67 and T68 · scripts/laboratorio-v100.py",
        "pide": "software",
        "commando": "python scripts/laboratorio-v100.py --inventario",
    },
    {
        # The twelfth row, and the reason the list has twelve and not eleven: R172 measures it and
        # the bottleneck table of the audit already names it. `corroborada` destroys 7 of the 11
        # hits its own cells get, which is a product defect that no capacity item charges for —
        # so it enters with `margen_puntos: 0,0` and says so.
        "deuda": "the composition destroys 7 of 11 hits",
        "item": None,
        "margen_puntos": 0.0,
        "coste_h": 24.0,
        "riesgo": "alto",
        "criterio": (
            "a composition publishes `preserva_los_aciertos` and destroys none of the hits "
            "its own cells already get (R172)"
        ),
        "fecha": "round 101, with the confidence contract",
        "que_pasa_si_falla": (
            "the regressive strategy is not wired even if it wins in one category (R172.3)"
        ),
        "dueno": "T43 · the generation contract, and `docs/benchmarks/composicion-v99.md`",
        "pide": "software",
        "commando": "python scripts/auditoria-v100.py --publica",
    },
)


def _deudas_de_la_formula() -> list[dict[str, Any]]:
    """The rows that `deuda-v100.py` priced from the live formula."""
    ruta = EJ / "deuda-v100.json"
    if not ruta.is_file():
        raise SystemExit(
            "falta examples/deuda-v100.json: python scripts/deuda-v100.py --tabla "
            "(el plan no inventa margenes, los lee de la formula viva)"
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return [
        {
            "deuda": fila["deuda"],
            "item": fila.get("item"),
            "margen_puntos": float(fila["margen_puntos"]),
            "coste_h": float(fila["coste_h"]),
            "riesgo": "alto" if float(fila["margen_puntos"]) >= 3.0 else "medio",
            "criterio": fila["criterio"],
            "fecha": fila["fecha"],
            "que_pasa_si_falla": fila["que_pasa_si_falla"],
            "dueno": fila["dueno"],
            "pide": fila.get("pide", "software"),
            "commando": None,
        }
        for fila in datos["filas"]
    ]


def plan() -> dict[str, Any]:
    """Twelve rows: the eight priced ones plus the four that score nothing."""
    filas = _deudas_de_la_formula()
    filas.extend(dict(fila) for fila in SIN_PUNTOS)
    for fila in filas:
        coste = float(fila["coste_h"]) or 1.0
        fila["margen_por_hora"] = round(float(fila["margen_puntos"]) / coste, 4)
    filas.sort(key=lambda f: (-float(f["margen_por_hora"]), float(f["coste_h"])))
    ceros = json.loads((EJ / "ceros-v100.json").read_text(encoding="utf-8"))
    formula = json.loads(
        subprocess.run(
            [
                str(RAIZ / ".venv" / "Scripts" / "python.exe"),
                "-X",
                "utf8",
                "scripts/compute-capacity.py",
                "--json",
            ],
            cwd=str(RAIZ),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        ).stdout
    )
    capacidad = float(formula["capacidad"])
    return {
        "_about": (
            "R174 y R176: el plan de la ronda 100. Doce deudas, cada una con sus cinco campos, "
            "ordenadas por margen por hora con el criterio escrito antes. Las que no puntuan se "
            "publican con 0,00 y no se esconden"
        ),
        "_generated_by": "python scripts/plan-v100.py --escribe",
        "ronda": 100,
        "tickets": ["T81", "T82"],
        "generaciones": 0,
        "criterio_del_orden": CRITERIO,
        "capacidad_actual": capacidad,
        "objetivo_r38": 70.92,
        "falta_para_r38": round(70.92 - capacidad, 4),
        "techo_alcanzable": ceros["techo_alcanzable"],
        "filas": filas,
        "cuantas": len(filas),
        "las_que_puntuan": sum(1 for f in filas if float(f["margen_puntos"]) > 0),
        "las_que_no_puntuan": sum(1 for f in filas if float(f["margen_puntos"]) == 0),
        "lo_que_el_plan_no_dice": (
            "adding up the twelve margins does not give the ceiling: the items share a bench "
            "and touching one moves another. The plan orders where to start; it does not "
            "promise the sum"
        ),
    }


def escribe() -> int:
    """Write the artefact and the document, from the same dictionary."""
    documento = plan()
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    lineas = [
        "# Round 100 · the plan — twelve debts, each with its price",
        "",
        "> Generated by `python scripts/plan-v100.py --escribe`.",
        f"> Order criterion, fixed before the table: **`{CRITERIO}`**.",
        "",
        (
            f"Capacity **{documento['capacidad_actual']}** · R38 asks **70,92** · missing "
            f"**{documento['falta_para_r38']}** · collectable ceiling "
            f"**{documento['techo_alcanzable']}**."
        ),
        "",
        "| # | debt | margin (pts) | cost (h) | margin/h | risk | date | owner |",
        "| ---: | --- | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for indice, fila in enumerate(documento["filas"], 1):
        lineas.append(
            f"| {indice} | {fila['deuda']} | **{fila['margen_puntos']}** | {fila['coste_h']} | "
            f"{fila['margen_por_hora']} | {fila['riesgo']} | {fila['fecha']} | {fila['dueno']} |"
        )
    lineas += [
        "",
        (
            f"**{documento['las_que_puntuan']} of the twelve score; "
            f"{documento['las_que_no_puntuan']} do not, and they are on the list because they "
            "block the round, not because they pay.**"
        ),
        "",
        "## The five fields of R174, row by row",
        "",
    ]
    for fila in documento["filas"]:
        lineas += [
            f"### {fila['deuda']}",
            "",
            f"- **criterion:** {fila['criterio']}",
            f"- **date:** {fila['fecha']}",
            f"- **if it fails:** {fila['que_pasa_si_falla']}",
            f"- **cost:** {fila['coste_h']} h · **margin:** {fila['margen_puntos']} pts",
            "",
        ]
    lineas += [f"**What the plan does not say:** {documento['lo_que_el_plan_no_dice']}", ""]
    DOC.write_text("\n".join(lineas), encoding="utf-8", newline="\n")
    print(f"  {documento['cuantas']} rows · {documento['las_que_puntuan']} of them score")
    print(f"  escrito {SALIDA.relative_to(RAIZ)} y {DOC.relative_to(RAIZ)}")
    for fila in documento["filas"][:4]:
        print(f"    {fila['margen_por_hora']:>7} pts/h  {fila['deuda'][:52]}")
    return 0


def jetson() -> int:
    """The Jetson route, with the four fields R174 asks and no hardware touched."""
    print("  . the Jetson route, with its four fields (R174):")
    print("    criterion     ARM64 compiles and `docker/test-failover.sh` is green on two nodes")
    print("    date          round 102, when the holder connects the machine")
    print("    if it fails   it closes `falsified` with its table and the next route takes over")
    print("    cost          16,0 h of work plus the hardware, which is already bought")
    print("    figure        `nodos_fisicos` 2/3 -> +1,667 of the 3,3333 of margin")
    print("  . and it is not connected: R174 asks for the plan, not the execution")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Write the plan, or print the Jetson route."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true")
    parser.add_argument("--jetson", action="store_true")
    args = parser.parse_args(argv)
    if args.jetson:
        return jetson()
    if args.escribe:
        return escribe()
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
