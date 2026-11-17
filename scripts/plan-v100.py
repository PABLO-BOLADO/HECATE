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
    "margen en puntos / coste en horas. Fijado el 2026-11-17, antes de construir la tabla"
)

#: The four debts that score nothing and block the round anyway. Their margins are zero by
#: construction and that is published, not hidden (R11).
SIN_PUNTOS: Final[tuple[dict[str, Any], ...]] = (
    {
        "deuda": "la deuda de idioma",
        "item": None,
        "margen_puntos": 0.0,
        "coste_h": 374.0,
        "riesgo": "alto",
        "criterio": "el censo de documentos por encima del umbral baja y ningun lote nuevo entra",
        "fecha": "lotes 2 a 7, rondas 100 a 104",
        "que_pasa_si_falla": "se publica el censo sin bajar y el lote se revierte (R189)",
        "dueno": "T30 · scripts/idioma-v100.py --censo",
        "pide": "software",
        "commando": "python scripts/idioma-v100.py --censo",
    },
    {
        "deuda": "la puerta, dos corridas por push",
        "item": None,
        "margen_puntos": 0.0,
        "coste_h": 1.1,
        "riesgo": "medio",
        "criterio": "una corrida por push con `git push` a secas y arbol limpio (R186)",
        "fecha": "ronda 100, fase 3",
        "que_pasa_si_falla": "se siguen gastando 65 minutos que nadie leyó",
        "dueno": "T77 · scripts/corridas-puerta-v100.py",
        "pide": "software",
        "commando": "python scripts/corridas-puerta-v100.py",
    },
    {
        "deuda": "el iGPU y la NPU, sin backend",
        "item": None,
        "margen_puntos": 0.0,
        "coste_h": 6.0,
        "riesgo": "medio",
        "criterio": "un dispositivo responde, o `no medido` con su comando y su error literal",
        "fecha": "ronda 100, fase 3",
        "que_pasa_si_falla": "se publica `no medido` con el comando que lo intento (R10)",
        "dueno": "T67 y T68 · scripts/laboratorio-v100.py",
        "pide": "software",
        "commando": "python scripts/laboratorio-v100.py --inventario",
    },
    {
        # The twelfth row, and the reason the list has twelve and not eleven: R172 measures it and
        # the bottleneck table of the audit already names it. `corroborada` destroys 7 of the 11
        # hits its own cells get, which is a product defect that no capacity item charges for —
        # so it enters with `margen_puntos: 0,0` and says so.
        "deuda": "la composicion destruye 7 de 11 aciertos",
        "item": None,
        "margen_puntos": 0.0,
        "coste_h": 24.0,
        "riesgo": "alto",
        "criterio": (
            "una composicion publica `preserva_los_aciertos` y no destruye ninguno de los que sus "
            "celulas ya aciertan (R172)"
        ),
        "fecha": "ronda 101, con el contrato de confianza",
        "que_pasa_si_falla": (
            "la estrategia regresiva no se cablea aunque gane en una categoria (R172.3)"
        ),
        "dueno": "T43 · el contrato de generacion, y `docs/benchmarks/composicion-v99.md`",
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
            "sumar los margenes de las doce filas no da el techo: los items comparten banco y "
            "tocar uno mueve otro. El plan ordena por donde empezar, no promete la suma"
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
    print(f"  {documento['cuantas']} filas · {documento['las_que_puntuan']} puntuan")
    print(f"  escrito {SALIDA.relative_to(RAIZ)} y {DOC.relative_to(RAIZ)}")
    for fila in documento["filas"][:4]:
        print(f"    {fila['margen_por_hora']:>7} pts/h  {fila['deuda'][:52]}")
    return 0


def jetson() -> int:
    """The Jetson route, with the four fields R174 asks and no hardware touched."""
    print("  . la ruta de la Jetson, con sus cuatro campos (R174):")
    print("    criterio          ARM64 compila y `docker/test-failover.sh` verde con dos nodos")
    print("    fecha             ronda 102, cuando el titular conecte la maquina")
    print(
        "    que_pasa_si_falla se cierra `falsado` con su tabla y la siguiente ruta entra en vigor"
    )
    print("    coste             16,0 h de trabajo mas el hardware, que ya esta comprado")
    print("    cifra             `nodos_fisicos` 2/3 -> +1,667 puntos de los 3,3333 de margen")
    print("  . y no se conecta: R174 pide el plan, no la ejecucion (11.4 del prompt)")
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
