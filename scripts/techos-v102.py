"""Round 102 · the ceiling republished, with the retired axis and three classes of zero.

T48, T51, T54, R190, R121, R123.

# What this artefact adds over `techos-v101.json`

Round 101 published `techo_cobrable: 22,56` and
`techo_cobrable_si_el_control_no_separa: 20,56`, and **the second is the one that governs**
because the control did not separate. But the formula in `scripts/compute-capacity.py` reads
the axis artifact from a **literal** — `"versatilidad": "eje-versatilidad-v87.json"` — while
ADR 0257 wrote its decision into **`versatilidad-v101.json`**, which no formula reader opens.
The published flag is therefore `true` while the decision is `false`.

This artefact publishes **both readings side by side**, names which one the formula uses, and does
not pick a side: it is a measurement of a disagreement, and the repair belongs to whoever wires the
registry. The capacity does not move either way — `0,0 × 0,02 = 0` under both flags — which is why
the defect went unnoticed for a round: it moves the **ceiling**, not the score.

# The three classes of zero (R190)

A zero by construction, a zero retired by its control and a measured zero are three
different things,
and collapsing them into "zero" is how a round publishes that it has nothing left while three
different reasons sit behind the same digit:

| class | what it means | where it comes from |
| --- | --- | --- |
| `por_construccion` | the numerator does not exist in any category | `cobertura_coste` |
| `retirado_por_su_control` | the control said the axis separates the wrong way |
| `coherencia`, `versatilidad` |
| `medido_y_cero` | it was measured, it is zero, and it has an owner | `capacidad_solo_tejido` |

Usage:
    python scripts/techos-v102.py --escribe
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
SALIDA: Final[Path] = EJ / "techos-v102.json"
ANTERIOR: Final[Path] = EJ / "techos-v101.json"
DECISION_VERSATILIDAD: Final[Path] = EJ / "versatilidad-v101.json"
DECISION_COHERENCIA: Final[Path] = EJ / "eje-coherencia-v87.json"

#: The two blocks that are not collectable, each with its class and its figure (R190).
NO_COBRABLES: Final[tuple[dict[str, Any], ...]] = (
    {
        "clave": "cobertura_coste",
        "puntos": 4.0,
        "clase": "por_construccion",
        "por_que": "su numerador no existe en ninguna categoria: no hay nada que cobrar",
    },
    {
        "clave": "coherencia",
        "puntos": 3.0,
        "clase": "retirado_por_su_control",
        "por_que": "ADR 0149: el control dijo que el eje separa al reves",
    },
    {
        "clave": "versatilidad",
        "puntos": 2.0,
        "clase": "retirado_por_su_control",
        "por_que": "ADR 0257: senal real -0,3029 contra barajada -0,1904",
    },
)


def _formula() -> dict[str, Any]:
    """The live formula, executed and not remembered."""
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proceso.returncode != 0:
        msg = f"compute-capacity.py devolvio {proceso.returncode}: {proceso.stderr[:400]}"
        raise SystemExit(msg)
    return json.loads(proceso.stdout)


def _lee(ruta: Path) -> dict[str, Any]:
    """A decision artefact, or an empty dict when it does not exist."""
    if not ruta.is_file():
        return {}
    return json.loads(ruta.read_text(encoding="utf-8", errors="replace"))


def _clases(formula: dict[str, Any]) -> dict[str, Any]:
    """Classify every zero of the formula, and flag the ones that are none of the three.

    # Una clave, una fila (R123)

    `versatilidad` aparece **dos veces** en la formula viva: como item con margen 2,00 y como
    eje con
    peso 0,02. Son el mismo concepto, y publicarlo dos veces hace que el recuento por clase diga
    **tres** retirados donde hay **dos**. Se queda la fila del **item**, que es la que lleva
    el margen
    en puntos, y el eje se cita dentro de ella. Medido antes de deduplicar: 3 retirados; despues: 2.
    """
    ceros: list[dict[str, Any]] = []
    vistos: dict[str, dict[str, Any]] = {}
    for item in formula.get("items") or []:
        if float(item.get("estado") or 0.0) != 0.0:
            continue
        clave = str(item.get("clave") or item.get("item") or "?")
        clase = next((n["clase"] for n in NO_COBRABLES if n["clave"] == clave), None)
        fila = {
            "clave": clave,
            "estado": 0.0,
            "margen": item.get("margen"),
            "clase": clase or "sin_clase",
            "por_que": next(
                (n["por_que"] for n in NO_COBRABLES if n["clave"] == clave),
                "un cero sin clase es el defecto que R190 cierra: no se sabe si "
                "mide, si se retiro o si no existe",
            ),
            "donde": "items",
        }
        vistos[clave] = fila
        ceros.append(fila)
    for eje in formula.get("ejes") or []:
        if float(eje.get("estado") or 0.0) != 0.0:
            continue
        clave = str(eje.get("clave") or "?")
        if clave in vistos:
            vistos[clave]["tambien_en"] = {
                "donde": "ejes",
                "peso": eje.get("peso"),
                "entra_en_la_formula": eje.get("entra_en_la_formula"),
            }
            continue
        clase = next((n["clase"] for n in NO_COBRABLES if n["clave"] == clave), None)
        fila = {
            "clave": clave,
            "estado": 0.0,
            "margen": eje.get("peso"),
            "clase": clase or "sin_clase",
            "por_que": next(
                (n["por_que"] for n in NO_COBRABLES if n["clave"] == clave),
                "eje en cero sin clase declarada",
            ),
            "donde": "ejes",
        }
        vistos[clave] = fila
        ceros.append(fila)
    cuenta: dict[str, int] = {}
    for cero in ceros:
        cuenta[cero["clase"]] = cuenta.get(cero["clase"], 0) + 1
    return {"ceros": ceros, "cuenta_por_clase": cuenta, "sin_clase": cuenta.get("sin_clase", 0)}


def mide() -> dict[str, Any]:
    """Build the artefact: the ceiling, its two readings, and the three classes of zero."""
    formula = _formula()
    capacidad = float(formula["capacidad"])
    total = round(100.0 - capacidad, 4)
    no_cobrable = sum(n["puntos"] for n in NO_COBRABLES)
    decision_versatilidad = _lee(DECISION_VERSATILIDAD)
    decision_coherencia = _lee(DECISION_COHERENCIA)
    # Lo que la FORMULA lee hoy, y lo que la DECISION dice: se publican los dos.
    eje_versatilidad = next(
        (e for e in (formula.get("ejes") or []) if e.get("clave") == "versatilidad"), {}
    )
    anterior = _lee(ANTERIOR)
    clases = _clases(formula)

    return {
        "_about": (
            "T48, T51 y T54 y R190: el techo republicado con el eje retirado, las tres clases de "
            "cero, y el desacuerdo entre lo que la formula lee y lo que el ADR decidio"
        ),
        "_generated_by": "python scripts/techos-v102.py --escribe",
        "ronda": 102,
        "tickets": ["T48", "T51", "T54"],
        "generaciones": 0,
        "capacidad": capacidad,
        "techo_total": total,
        "no_cobrables": list(NO_COBRABLES),
        "no_cobrable_puntos": round(no_cobrable, 4),
        "techo_cobrable": round(total - no_cobrable, 4),
        "aritmetica_del_techo": (
            f"{total} - {no_cobrable} = {round(total - no_cobrable, 4)}: el techo total menos los "
            "tres bloques no cobrables, cada uno con su clase"
        ),
        "de_software": (anterior.get("techo_de_software") or {}).get("techo"),
        "de_hardware": (anterior.get("techo_de_hardware") or {}).get("techo"),
        "tres_clases_de_cero": clases,
        "el_desacuerdo_del_eje_retirado": {
            "que_dice_la_decision": {
                "artefacto": DECISION_VERSATILIDAD.name,
                "entra_en_la_formula": decision_versatilidad.get("entra_en_la_formula"),
                "fuente": "ADR 0257 (ronda 101)",
            },
            "que_lee_la_formula": {
                "artefacto": "eje-versatilidad-v87.json (literal en compute-capacity.py)",
                "entra_en_la_formula": eje_versatilidad.get("entra_en_la_formula"),
                "superados": eje_versatilidad.get("superados"),
            },
            "por_que_no_se_mueve_la_capacidad": (
                "el estado del eje es 0,0: 0,0 x 0,02 = 0 con `true` y con `false`. Lo que se "
                "mueve "
                "es el TECHO cobrable, y por eso el defecto paso una ronda sin verse"
            ),
            "el_techo_con_las_dos_lecturas": {
                "si_se_lee_la_decision": round(total - no_cobrable, 4),
                "si_se_lee_el_literal_de_la_formula": round(total - no_cobrable + 2.0, 4),
                "cual_gobierna": "la decision, porque un eje retirado no se reparte (R121)",
            },
            "quien_lo_arregla": (
                "T47 y T48 lo publican; cablear el registro para que la formula abra el "
                "artefacto de "
                "decision es un cambio de `compute-capacity.py` y va en el commit de la fase 4"
            ),
        },
        "coherencia": {
            "artefacto": DECISION_COHERENCIA.name,
            "entra_en_la_formula": decision_coherencia.get("entra_en_la_formula"),
            "por_que": "ADR 0149 la retiro por su control y su 3,00 no vuelve",
        },
        "capacidad_solo_tejido": {
            "se_cobra": False,
            "margen": next(
                (
                    i.get("margen")
                    for i in (formula.get("items") or [])
                    if str(i.get("clave")) == "capacidad_solo_tejido"
                ),
                None,
            ),
            "por_que_no_se_cobra": (
                "la confianza tiene senal (AUC 0,8021) y le falta el cable; el contrato lo escribe "
                "el 102-BIS porque vive en `crates/` (R174)"
            ),
            "dueno": "102-BIS",
        },
        "lo_que_no_hace": (
            "no cambia la formula ni el registro de ejes: publica el desacuerdo y lo nombra. Un "
            "artefacto que arregla lo que mide deja de medirlo"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Parse the flags and print or write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true", help="escribe examples/techos-v102.json")
    args = parser.parse_args(argv)
    documento = mide()
    if args.escribe:
        SALIDA.write_text(
            json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print(
        f"  capacidad {documento['capacidad']} · techo total {documento['techo_total']} · "
        f"cobrable {documento['techo_cobrable']}"
    )
    print(f"  clases de cero: {documento['tres_clases_de_cero']['cuenta_por_clase']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
