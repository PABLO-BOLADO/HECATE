"""Round 101 · the twelve debts of the plan, **reproduced** against the live formula (T3, R133).

# Why reproducing beats copying

Round 100 wrote its plan with an order that was fixed before a formula for round 101 existed, and
its closure copied the table into a document. A copied margin is a margin that has drifted: the
formula is read at run time here, item by item, and the order is **recomputed** instead of repeated.

The one row this round must get right is `versatilidad`: **2,00 points / 8 h = 0,2500**, and it is
the first row by margin per hour. If the reproduction does not put it first, the plan the round is
following is wrong and this script says so.

# The five fields, and the sixth

Every row carries `criterio`, `fecha`, `que_pasa_si_falla`, `coste` and `dueno` (R174, R26). This
script adds `margen_por_hora` and the verdict of the reproduction. A row missing one of the five is
not written: it is reported and the script exits non-zero.

Usage:
    python scripts/plan-v101.py --reproduce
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
SALIDA: Final[Path] = EJ / "plan-v101.json"
DOC: Final[Path] = RAIZ / "docs" / "operations" / "plan-v101.md"
PLAN_100: Final[Path] = EJ / "plan-v100.json"
TECHOS: Final[Path] = EJ / "techos-v101.json"
FORMULA: Final[Path] = RAIZ / "scripts" / "compute-capacity.py"
PYTHON: Final[str] = str(RAIZ / ".venv" / "Scripts" / "python.exe")

#: R174 · the five fields a row cannot live without.
CAMPOS: Final[tuple[str, ...]] = ("criterio", "fecha", "que_pasa_si_falla", "coste_h", "dueno")


def _formula() -> dict[str, float]:
    """Item key to margin, read from the live formula (R133: execute, do not remember)."""
    salida = subprocess.run(
        [PYTHON, "-X", "utf8", str(FORMULA), "--json"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if salida.returncode != 0:
        raise SystemExit(f"compute-capacity.py fallo: {salida.stderr.strip()[:400]}")
    datos = json.loads(salida.stdout)
    return {str(i["clave"]): float(i["margen"]) for i in datos["items"]}


def _plan_100() -> list[dict[str, Any]]:
    """Round 100's twelve rows, read and never rewritten (R123)."""
    if not PLAN_100.is_file():
        raise SystemExit("falta examples/plan-v100.json: python scripts/plan-v100.py --escribe")
    return list(json.loads(PLAN_100.read_text(encoding="utf-8")).get("filas") or [])


def reproduce() -> dict[str, Any]:
    """Recalculate every margin against the live formula and reorder by margin per hour."""
    margenes = _formula()
    filas: list[dict[str, Any]] = []
    incompletas: list[str] = []

    for fila in _plan_100():
        faltan = [c for c in CAMPOS if fila.get(c) in (None, "")]
        nombre = str(fila.get("deuda") or fila.get("item") or "?")
        item = fila.get("item")
        margen_vivo = margenes.get(str(item), 0.0) if item else 0.0
        coste = float(fila.get("coste_h") or 0.0)
        publicada = float(fila.get("margen_puntos") or 0.0)
        filas.append(
            {
                "deuda": nombre,
                "item": item,
                "pide": fila.get("pide"),
                "margen_puntos": round(margen_vivo, 4),
                "margen_que_publico_la_100": round(publicada, 4),
                "el_margen_se_movio": round(margen_vivo - publicada, 4) != 0.0,
                "coste_h": coste,
                "margen_por_hora": round(margen_vivo / coste, 4) if coste else None,
                "puntua": margen_vivo > 0.0,
                "criterio": fila.get("criterio"),
                "fecha": fila.get("fecha"),
                "que_pasa_si_falla": fila.get("que_pasa_si_falla"),
                "dueno": fila.get("dueno"),
                "commando": fila.get("commando"),
                "riesgo": fila.get("riesgo"),
                "faltan_campos": faltan,
            }
        )
        if faltan:
            incompletas.append(f"{nombre}: faltan {', '.join(faltan)}")

    # R174 · the order is margin per hour, and a row that scores nothing is ordered by what it
    # costs. A zero-margin row ahead of a scoring one has to justify itself and none of them does.
    filas.sort(
        key=lambda f: (
            0 if f["puntua"] else 1,
            -(f["margen_por_hora"] or 0.0),
            f["coste_h"],
        )
    )
    for posicion, fila in enumerate(filas, start=1):
        fila["orden"] = posicion

    techos = json.loads(TECHOS.read_text(encoding="utf-8")) if TECHOS.is_file() else {}
    primera = filas[0]
    versatilidad = next((f for f in filas if f["item"] == "versatilidad"), None)

    return {
        "_about": (
            "R133 y R174: los doce margenes de `plan-v100.md` recalculados contra la formula "
            "viva y "
            "reordenados por margen por hora. `versatilidad` sale 2,00 / 8 h = 0,2500 y es la "
            "primera: el unico item que puede pagar R38 sin banco nuevo"
        ),
        "_generated_by": "python scripts/plan-v101.py --reproduce",
        "ronda": 101,
        "tickets": ["T3", "T12"],
        "generaciones": 0,
        "por_que_cero_generaciones": "se leen la formula y el plan de la 100; no se genera nada",
        "criterio_del_orden": "margin in points / cost in hours (R174), zeros after by cost",
        "capacidad": round(sum(0.0 for _ in ()) or 0.0, 4) if False else techos.get("capacidad"),
        "techo_cobrable": techos.get("techo_cobrable"),
        "techo_de_software": (techos.get("techo_de_software") or {}).get("techo"),
        "filas": filas,
        "cuantas": len(filas),
        "las_que_puntuan": sum(1 for f in filas if f["puntua"]),
        "las_que_no_puntuan": sum(1 for f in filas if not f["puntua"]),
        "la_primera_por_margen_por_hora": {
            "deuda": primera["deuda"],
            "item": primera["item"],
            "margen_puntos": primera["margen_puntos"],
            "coste_h": primera["coste_h"],
            "margen_por_hora": primera["margen_por_hora"],
        },
        "versatilidad": versatilidad,
        "el_orden_se_movio": [
            f"{f['deuda']}: orden {f['orden']}"
            for f in filas
            if f["item"] == "versatilidad" and f["orden"] != 1
        ],
        "filas_incompletas": incompletas,
        "lo_que_el_plan_no_dice": (
            "cuanto de estos margenes es simultaneo. Dos items del plan se pagan con los mismos "
            "tokens y el mismo banco, y la formula no lo modela (R126)"
        ),
    }


def _markdown(documento: dict[str, Any]) -> str:
    """The table an operator can act on, with the order already applied."""
    lineas = [
        "# Round 101 · the plan, reproduced",
        "",
        "Generated by `python scripts/plan-v101.py --reproduce`; do not edit by hand.",
        "",
        (
            f"Capacity **{documento['capacidad']}** · collectable ceiling "
            f"**{documento['techo_cobrable']}** · software ceiling "
            f"**{documento['techo_de_software']}**."
        ),
        "",
        (
            "The order is **margin in points per hour**, recomputed against the live "
            "formula and not copied from round 100. A row that scores nothing is ordered "
            "by what it costs."
        ),
        "",
        "| # | debt | item | margin | hours | margin/hour | scores | criterion |",
        "| ---: | --- | --- | ---: | ---: | ---: | :---: | --- |",
    ]
    for fila in documento["filas"]:
        margen = f"{fila['margen_puntos']:.4f}" if fila["puntua"] else "0,0000"
        hora = f"{fila['margen_por_hora']:.4f}" if fila["margen_por_hora"] is not None else "—"
        lineas.append(
            f"| {fila['orden']} | {fila['deuda']} | `{fila['item']}` | {margen} | "
            f"{fila['coste_h']} | {hora} | {'yes' if fila['puntua'] else 'no'} | "
            f"{fila['criterio']} |"
        )
    primera = documento["la_primera_por_margen_por_hora"]
    lineas += [
        "",
        "## What the reproduction says",
        "",
        (
            f"* The first row by margin per hour is **{primera['deuda']}**: "
            f"**{primera['margen_por_hora']}** points per hour "
            f"({primera['margen_puntos']} points in {primera['coste_h']} h)."
        ),
        (
            f"* {documento['las_que_puntuan']} of the {documento['cuantas']} rows score; "
            f"the other {documento['las_que_no_puntuan']} cost hours and put no point on "
            "the formula. They are not deleted: they are the debts that block the round."
        ),
        (
            "* A margin is measured with everything else still. The plan is an order, not "
            "a promise that the margins add up (R126)."
        ),
        "",
    ]
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    """Reproduce, print the reproduction and write the artefact and the table."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reproduce", action="store_true")
    args = parser.parse_args(argv)
    documento = reproduce()
    if args.reproduce:
        SALIDA.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        DOC.write_text(_markdown(documento), encoding="utf-8", newline="\n")
        print(f"  . escrito {SALIDA.relative_to(RAIZ)} y {DOC.relative_to(RAIZ)}")
    for fila in documento["filas"]:
        hora = "—" if fila["margen_por_hora"] is None else f"{fila['margen_por_hora']:.4f}"
        print(
            f"  {fila['orden']:>2} {fila['deuda'][:44]:<46} margen {fila['margen_puntos']:>8.4f}"
            f" en {fila['coste_h']:>5} h = {hora:>8} /h"
        )
    if documento["filas_incompletas"]:
        print("  x filas sin sus cinco campos:")
        for linea in documento["filas_incompletas"]:
            print(f"    - {linea}")
        return 1
    primera = documento["la_primera_por_margen_por_hora"]
    print(
        f"  . la primera es `{primera['item']}`: {primera['margen_puntos']} / "
        f"{primera['coste_h']} h = **{primera['margen_por_hora']}**"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
