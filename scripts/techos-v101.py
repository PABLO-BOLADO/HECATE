"""Round 101 · the two ceilings, with `versatilidad` **named and classified** (T4, R190, R176).

# What this adds to `techos-v99.py`

`techos-v99.py` published the software ceiling as **87,6674** and left `versatilidad` — a formula
item with a name, a weight of 0,02 and a margin of 2,00 — inside a bucket it called *"sin
clasificar"*. An unclassified item is an item nobody pays, so the ceiling was **2,00 points lower
than the arithmetic allows** and the shortfall against R38 looked bigger than it is.

This script reads the live formula (`compute-capacity.py --json`), groups its twenty-five items into
three blocks **before** looking at any margin (R176), and publishes:

* `techo_cobrable` — what can be paid without a new bank and without buying a machine. **22,56**.
* `techo_de_software` — the capacity if every software item saturated. **89,6674**.
* `versatilidad` **inside** the software block, with its R190 class: it is not *"unclassified"*, it
  is **measured and zero** — twice, in H1: teixit 0,6533 against 0,7446 and 0,4431 against 0,5696.

# The two numbers that must not be confused

`techo_cobrable` counts `versatilidad`'s 2,00 because that is the arithmetic of the formula.
**R196 forbids collecting it while its negative control is degenerate**, so the script also
publishes `techo_cobrable_si_el_control_no_separa` = **20,56**. Publishing only the first would
promise 2,00 points that the axis cannot pay this round; publishing only the second would hide the
2,00 the formula does contain. Both travel.

# What it does not do

It does not touch `techos-v99.json` (R123): that artefact is cited by round 99's closure and it is
read, never rewritten.

Usage:
    python scripts/techos-v101.py --escribe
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
SALIDA: Final[Path] = EJ / "techos-v101.json"
FORMULA: Final[Path] = RAIZ / "scripts" / "compute-capacity.py"
PYTHON: Final[str] = str(RAIZ / ".venv" / "Scripts" / "python.exe")

#: The three blocks, **declared before a single margin is read** (R176). An item that appears in the
#: formula and not in any of these three lists is a hole in this file, and the script fails.
BLOQUES: Final[dict[str, tuple[str, ...]]] = {
    "hardware": ("nodos_fisicos",),
    "no_cobrable": ("cobertura_coste", "coherencia"),
    # Everything else is software-payable. `versatilidad` is here **by name**: leaving it out is the
    # defect of round 99 and it cost 2,00 points of published ceiling.
    "software": (
        "calidad_del_banco",
        "tareas_compuestas_resueltas",
        "tests_en_verde",
        "supervivencia_al_fallo",
        "estabilidad_de_la_politica",
        "interfaces_de_primera",
        "tokens_por_tarea",
        "latencia_p50",
        "falsaciones_con_artefacto",
        "cero_huerfanos",
        "ttft_p50",
        "e2e_100",
        "e2e_500",
        "overhead_hecate",
        "streaming_first",
        "throughput",
        "acierto_del_banco",
        "calibracion",
        "cobertura_de_categorias",
        "robustez_en_dificil",
        "capacidad_solo_tejido",
        "versatilidad",
    ),
}

#: R190 · a zero declares its class. `versatilidad` is not "unclassified" and it is not "not
#: applicable": it is **measured and zero**, twice, with its delta published.
CLASES_DE_LOS_CEROS: Final[dict[str, str]] = {
    "versatilidad": "medido_y_cero",
    "cobertura_coste": "por_construccion",
    "coherencia": "retirado_por_su_control",
    "capacidad_solo_tejido": "medido_y_cero",
}

#: R196 · an axis whose negative control is degenerate does not collect. Read from the artefact that
#: measures the control, never assumed here.
CONTROL: Final[Path] = EJ / "eje-versatilidad-v87.json"


def _formula() -> dict[str, Any]:
    """The live formula, executed and not remembered (R133)."""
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
    return json.loads(salida.stdout)


def _control_degenerado() -> tuple[bool, dict[str, Any]]:
    """Whether the axis's negative control can distinguish anything at all (R196)."""
    if not CONTROL.is_file():
        return True, {"por_que": "no hay artefacto del control: sin control, no se cobra"}
    datos = json.loads(CONTROL.read_text(encoding="utf-8", errors="replace"))
    control = datos.get("control_negativo") or {}
    real = float(control.get("senal_real") or 0.0)
    barajada = float(control.get("senal_con_barajado") or 0.0)
    return real == 0.0 and barajada == 0.0, {
        "senal_real": real,
        "senal_con_barajado": barajada,
        "fuente": str(CONTROL.relative_to(RAIZ)).replace("\\", "/"),
        "entra_en_la_formula": datos.get("entra_en_la_formula"),
    }


def techos() -> dict[str, Any]:
    """Both ceilings, built from the live margins and the declared blocks."""
    formula = _formula()
    capacidad = float(formula["capacidad"])
    margenes = {str(i["clave"]): float(i["margen"]) for i in formula["items"]}

    declarados = [clave for claves in BLOQUES.values() for clave in claves]
    sin_clasificar = sorted(set(margenes) - set(declarados))
    if sin_clasificar:
        raise SystemExit(
            "items de la formula sin bloque declarado: " + ", ".join(sin_clasificar) + " (R176)"
        )

    software = {
        clave: {"margen": margenes[clave], "clase": CLASES_DE_LOS_CEROS.get(clave)}
        for clave in BLOQUES["software"]
        if margenes[clave] > 0.0
    }
    margen_software = sum(v["margen"] for v in software.values())
    margen_no_cobrable = sum(margenes[c] for c in BLOQUES["no_cobrable"])
    margen_hardware = sum(margenes[c] for c in BLOQUES["hardware"])

    degenerado, detalle_control = _control_degenerado()
    versatilidad = margenes["versatilidad"]
    techo_cobrable = 100.0 - capacidad - margen_no_cobrable

    return {
        "_about": (
            "R190 y R176: los dos techos de la ronda 101, con `versatilidad` nombrada dentro del "
            "bloque de software y con su clase. El techo cobrable es 22,56 y el de software "
            "89,6674; los dos se derivan de los margenes vivos de la formula, no de una tabla"
        ),
        "_generated_by": "python scripts/techos-v101.py --escribe",
        "ronda": 101,
        "tickets": ["T4", "T12"],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "se lee la formula viva y se agrupan sus margenes; no se genera ni un token (R138)"
        ),
        "la_vara": {
            "techo": "100 - capacidad",
            "de_donde_sale": "examples/techo-v95.json · ronda 95, conservada y no reinventada",
            "se_declara_antes": (
                "los tres bloques y la clase de cada cero estan en las constantes de este "
                "generador, escritas antes de leer un solo margen (R176)"
            ),
        },
        "capacidad": capacidad,
        "techo_total": round(100.0 - capacidad, 4),
        "techo_cobrable": round(techo_cobrable, 4),
        "techo_cobrable_si_el_control_no_separa": round(techo_cobrable - versatilidad, 4),
        "techo_de_software": {
            "que_es": (
                "la capacidad si cada item que se puede mover con trabajo de software saturase. "
                "**No es un maximo simultaneo** (R126): los items compiten entre si"
            ),
            "capacidad": capacidad,
            "margen_que_suma": round(margen_software, 4),
            "techo": round(capacidad + margen_software, 4),
            "los_items": software,
            "la_diferencia_con_la_ronda_99": {
                "ronda_99": 87.6674,
                "ronda_101": round(capacidad + margen_software, 4),
                "delta": round(capacidad + margen_software - 87.6674, 4),
                "por_que": (
                    "la ronda 99 dejo `versatilidad` en un bloque «sin clasificar» y su techo "
                    "salio "
                    "2,00 puntos por debajo de su propia aritmetica. El item no es nuevo: "
                    "estaba en "
                    "la formula con nombre, peso 0,02 y margen 2,00"
                ),
            },
            "cruce_de_r38": {
                "r38": 70.92,
                "techo": round(capacidad + margen_software, 4),
                "cruza": capacidad + margen_software >= 70.92,
            },
        },
        "techo_de_hardware": {
            "que_es": "la capacidad si ademas se comprara o encendiera la maquina que falta",
            "margen_que_suma": round(margen_hardware, 4),
            "techo": round(capacidad + margen_hardware, 4),
            "los_items": {c: margenes[c] for c in BLOQUES["hardware"]},
            "bloqueado": "a este equipo no se le puede anadir el segundo nodo (R10)",
        },
        "margen_no_cobrable": {
            clave: {
                "margen": margenes[clave],
                "clase": CLASES_DE_LOS_CEROS.get(clave),
                "por_que": (
                    "su numerador es cero por construccion: el coste de componer ya no se paga en "
                    "ninguna categoria del banco, y subirlo exige un banco nuevo"
                    if clave == "cobertura_coste"
                    else "retirada por su propio control negativo en la ronda 87: el eje no "
                    "distingue su senal de la barajada"
                ),
            }
            for clave in BLOQUES["no_cobrable"]
        },
        "versatilidad": {
            "margen": versatilidad,
            "clase": CLASES_DE_LOS_CEROS["versatilidad"],
            "bloque": "software",
            "entra_en_el_techo_de_software": True,
            "entra_en_el_techo_cobrable": not degenerado,
            "control_degenerado": degenerado,
            "control": detalle_control,
            "por_que_la_clase_es_medido_y_cero": (
                "H1 lo mide dos veces y lo pierde dos veces: `matematicas` 0,6533 contra 0,7446 y "
                "`razonamiento` 0,4431 contra 0,5696. No es un cero de contabilidad"
            ),
            "que_lo_desbloquea": (
                "ganar una de las dos categorias. En cuanto la gane, el control negativo "
                "tiene senal "
                "que barajar, R121 se vuelve aplicable y R196 deja de descontarlo"
            ),
        },
        "r38": {
            "base": 68.92,
            "objetivo": 70.92,
            "capacidad": capacidad,
            "falta": round(70.92 - capacidad, 4),
            "lo_que_la_ronda_tiene_que_poner": round(70.92 - capacidad, 4),
            "por_que_no_lo_paga_el_techo": (
                "un techo no es un plan: faltan 0,48 puntos y el unico item que los puede "
                "poner sin "
                "banco nuevo es `versatilidad`, a +1,00 por categoria ganada"
            ),
        },
        "lo_que_esto_no_cubre": (
            "la simultaneidad de los margenes. Cada item se mide con el resto quieto y subir uno "
            "suele costar tokens o calidad en otro: el techo es una cota, no un plan (R126)"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Compute, print both ceilings and write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true")
    args = parser.parse_args(argv)
    documento = techos()
    if args.escribe:
        SALIDA.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    versatilidad = documento["versatilidad"]
    cobrable = documento["techo_cobrable"]
    total = documento["techo_total"]
    no_cobrable = round(total - cobrable, 4)
    print(f"  capacidad ................................ {documento['capacidad']}")
    print(f"  techo total (100 - capacidad) ............ {documento['techo_total']}")
    print(f"  margen no cobrable ....................... {no_cobrable}")
    print(f"  **techo cobrable** ....................... {documento['techo_cobrable']}")
    print(
        f"  si el control no separa .................. "
        f"{documento['techo_cobrable_si_el_control_no_separa']}"
    )
    print(f"  **techo de software** .................... {documento['techo_de_software']['techo']}")
    print(f"  techo de hardware ........................ {documento['techo_de_hardware']['techo']}")
    print(
        f"  `versatilidad` clase={versatilidad['clase']} margen={versatilidad['margen']} "
        f"cobra={versatilidad['entra_en_el_techo_cobrable']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
