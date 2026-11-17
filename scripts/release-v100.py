"""Round 100 · the capacity at closing, and the release decision by arithmetic (T83, R103, R38).

# The three deltas, and only one governs

R103 says a release publishes three deltas and only `delta_sistema` decides: the difference of
system against the previous release, with the definition held fixed. The other two are published so
that a definition change cannot hide as a system change.

# The decision is not a wish

R38 needs **+2,00** over the base of 68,92 to emit a minor, so the target is **70,92**. If closing
capacity is below it, the release is a patch and the shortfall is published with the item that would
have covered it. The item is named, and its margin is compared with the gap: naming an item that
cannot cover the gap is the defect ADR 0157 exists to prevent.

Usage:
    python scripts/release-v100.py [--escribe]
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
SALIDA: Final[Path] = EJ / "release-v100.json"

#: The two numbers of R38, written in the rule. They do not move.
BASE_R38: Final[float] = 68.92
OBJETIVO_R38: Final[float] = 70.92

#: The item named to reach the target, and its declared margin. The margin is re-read from the live
#: formula; this is only the name.
ITEM_NOMBRADO: Final[str] = "versatilidad"


def _json(comando: list[str]) -> dict[str, Any]:
    """Run a script that publishes JSON and read it."""
    hecho = subprocess.run(
        [str(RAIZ / ".venv" / "Scripts" / "python.exe"), "-X", "utf8", *comando],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if hecho.returncode != 0:
        raise SystemExit(f"{' '.join(comando)} fallo: {hecho.stderr[:300]}")
    return json.loads(hecho.stdout)


def _json_con_codigo(comando: list[str]) -> dict[str, Any]:
    """Run a script that prints JSON and may exit non-zero **because** of the figure it prints."""
    hecho = subprocess.run(
        [str(RAIZ / ".venv" / "Scripts" / "python.exe"), "-X", "utf8", *comando],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    try:
        return json.loads(hecho.stdout)
    except json.JSONDecodeError:
        return {}


def release() -> dict[str, Any]:
    """Capacity, the three deltas, the shortfall and the item that names it."""
    formula = _json(["scripts/compute-capacity.py", "--json"])
    capacidad = float(formula["capacidad"])
    margenes = {str(i["clave"]): round(float(i["margen"]), 4) for i in formula["items"]}
    metricas = json.loads((EJ / "metrics.json").read_text(encoding="utf-8"))

    # `check-capacity-delta.py` exits 1 when the delta does not meet its minimum **and still prints
    # the JSON**: reading a non-zero exit as a failure would throw away the figure that says the
    # check failed. It is read with a runner that tolerates the code (R110).
    delta = _json_con_codigo(["scripts/check-capacity-delta.py", "--json"])

    cobrado = round(capacidad - BASE_R38, 4)
    falta = round(OBJETIVO_R38 - capacidad, 4)
    margen_item = margenes.get(ITEM_NOMBRADO, 0.0)
    return {
        "_about": (
            "R38, R103 y R51: la capacidad al cerrar, los tres deltas con solo uno gobernando, y "
            "la decision de release por aritmetica y no por deseo"
        ),
        "_generated_by": "python scripts/release-v100.py",
        "ronda": 100,
        "tickets": ["T83"],
        "generaciones": 0,
        "version_al_abrir": metricas["version"],
        "version_al_cerrar": metricas["version"],
        "capacidad_al_abrir": 70.44,
        "capacidad_al_cerrar": capacidad,
        "base_r38": BASE_R38,
        "objetivo_r38": OBJETIVO_R38,
        "cobrado_sobre_la_base": cobrado,
        "falta_para_r38": falta,
        "deltas": {
            "delta_sistema": (delta or {}).get("delta_sistema"),
            "delta_definicion": (delta or {}).get("delta_definicion"),
            "delta_total": round(
                float((delta or {}).get("delta_definicion") or 0.0)
                + float((delta or {}).get("delta_sistema") or 0.0),
                4,
            ),
            "el_que_gobierna": "delta_sistema",
            "por_que": (
                "R103: los otros dos se publican para que un cambio de definicion no se disfrace "
                "de cambio de sistema"
            ),
        },
        "item_nombrado": ITEM_NOMBRADO,
        "margen_del_item_nombrado": margen_item,
        "el_item_cubre_la_carencia": margen_item >= falta,
        "es_minor": falta <= 0,
        "release": "minor" if falta <= 0 else "parche",
        "por_que_ese_release": (
            f"R38 pide +2,00 sobre {BASE_R38}, es decir {OBJETIVO_R38}. La capacidad de cierre es "
            f"{capacidad} y cobra {cobrado}: "
            + (
                "el minor esta justificado"
                if falta <= 0
                else f"faltan {falta} puntos y no hay minor"
            )
        ),
        "reparto_de_lo_que_falto": (
            None
            if falta <= 0
            else {
                "item": ITEM_NOMBRADO,
                "margen": margen_item,
                "alcanza": margen_item >= falta,
                "lo_que_hay_que_hacer": (
                    "un segundo `Specialist` con nicho distinto (R85), medido sobre el banco "
                    "entero (R167)"
                ),
            }
        ),
        "lo_que_no_se_hace": (
            "no se mueve el umbral de R38 ni se rebaja la condicion A de 80,00 (R171). Si la "
            "capacidad baja, se publica la bajada (R11)"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Compute, print the closing block, and write it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true")
    args = parser.parse_args(argv)
    documento = release()
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"  version                : {documento['version_al_cerrar']}")
    print(f"  capacidad al abrir     : {documento['capacidad_al_abrir']}")
    print(f"  capacidad al cerrar    : {documento['capacidad_al_cerrar']}")
    print(f"  cobrado sobre la base  : {documento['cobrado_sobre_la_base']} de 2,00")
    print(f"  falta para 70,92       : {documento['falta_para_r38']}")
    print(f"  delta de sistema       : {documento['deltas']['delta_sistema']}")
    print(f"  release                : {documento['release']}")
    if args.escribe:
        print(f"  escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
