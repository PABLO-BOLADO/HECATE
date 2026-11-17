"""Round 101 · the five new rules, each injected with a defect and watched to fail.

(T20, T34, T44, T57, T64)

# Why a script and not a claim

A check that has never been seen to fail is a check nobody knows the shape of. Every rule of this
round is run against an artefact that **should** be accepted, then against the same artefact with
one defect injected, and the second run must exit **1**. The artefact is restored byte for byte in
the same process, so the window in which the tree is wrong lasts milliseconds.

# The four rules that have no artefact yet

`R195`, `R196`, `R197` and `R198` read artefacts that this round has not produced. For those, the
demonstration writes a **minimal artefact carrying the defect**, watches the rule reject it, and
then removes the file. A rule whose gap is declared with a command is fine; a rule that cannot be
shown to reject the defect is not.

Usage:
    python scripts/rojo-reglas-v101.py [--escribe]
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
PY: Final[Path] = RAIZ / ".venv" / "Scripts" / "python.exe"
SALIDA: Final[Path] = EJ / "rojo-reglas-v101.json"


def _corre(bandera: str) -> int:
    """Exit code of `check-rules.py --solo-...`."""
    hecho = subprocess.run(
        [str(PY), "-X", "utf8", "scripts/check-rules.py", bandera],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return hecho.returncode


def _con_defecto(
    nombre: str, bandera: str, cuerpo: dict[str, Any], descripcion: str
) -> dict[str, Any]:
    """Write `cuerpo`, expect the rule to reject it, then delete the file.

    The artefact does not exist beforehand for the four rules whose instrument has not run, so
    deleting it restores the tree exactly. For `R194` the real artefact **does** exist, and its
    bytes are restored from memory.
    """
    ruta = EJ / nombre
    previo = ruta.read_bytes() if ruta.is_file() else None
    ruta.write_text(
        json.dumps(cuerpo, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    try:
        codigo = _corre(bandera)
    finally:
        if previo is None:
            ruta.unlink(missing_ok=True)
        else:
            ruta.write_bytes(previo)
    return {
        "bandera": bandera,
        "artefacto": nombre,
        "defecto_inyectado": descripcion,
        "exit_code": codigo,
        "muerde": codigo == 1,
    }


def main(argv: list[str] | None = None) -> int:
    """Inject one defect per rule, restore, and publish the six results."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true")
    args = parser.parse_args(argv)

    casos: list[dict[str, Any]] = []

    # R194 · a `null` on a resource that exists, with no `ausente_porque`.
    casos.append(
        _con_defecto(
            "utilizacion-v100.json",
            "--solo-utilizacion-no-nula",
            {
                "medido": True,
                "gpu_pct_mediana": None,
                "cpu_pct_mediana": 22.6,
                "ram_pct_mediana": 60.0,
                "muestras": 10,
            },
            "`gpu_pct_mediana: null` con la GPU presente y sin `ausente_porque`",
        )
    )

    # R195 · a curve with one repetition that still asserts a factor.
    casos.append(
        _con_defecto(
            "concurrencia-v101.json",
            "--solo-curva-con-resolucion",
            {
                "medido": True,
                "niveles": [
                    {
                        "nivel": 8,
                        "repeticiones": 1,
                        "mediana": 113.457,
                        "delta_minima": None,
                        "afirma_factor": True,
                    }
                ],
            },
            "un punto con `repeticiones: 1` afirmando un factor de 3,834x",
        )
    )

    # R196 · a degenerate control that still collects the axis.
    casos.append(
        _con_defecto(
            "eje-versatilidad-v101.json",
            "--solo-control-degenerado",
            {
                "estado": 0.0,
                "entra_en_la_formula": True,
                "margen_cobrado": True,
                "control_negativo": {
                    "senal_real": 0.0,
                    "senal_con_barajado": 0.0,
                    "caida": 0.0,
                    "desenlace": "fragil",
                },
            },
            "senal real = barajada = 0, `control_degenerado` ausente y el margen cobrado",
        )
    )

    # R197 · a quotient whose two terms were measured under different conditions.
    casos.append(
        _con_defecto(
            "predicciones-v101.json",
            "--solo-cociente-de-condiciones",
            {
                "cuerpo": {
                    "predicciones": [
                        {
                            "id": "P3",
                            "cociente": {
                                "tipo": "prediccion",
                                "terminos": [
                                    {
                                        "modelo": "qwen2.5-3b",
                                        "longitud_respuesta": 20,
                                        "backend": "cpu",
                                    },
                                    {
                                        "modelo": "qwen2.5-3b",
                                        "longitud_respuesta": 64,
                                        "backend": "cuda",
                                    },
                                ],
                            },
                        }
                    ]
                }
            },
            "un cociente con dos condiciones distintas declarado como `prediccion`",
        )
    )

    # R198 · a defect that can hang, closed without the red test.
    casos.append(
        _con_defecto(
            "juez-v101.json",
            "--solo-test-del-cuelgue",
            {
                "defectos": [
                    {
                        "id": "1",
                        "puede_colgar": True,
                        "test_que_lo_reproduce": "juez_colgado",
                        "rojo_demostrado": False,
                    }
                ]
            },
            "un defecto que puede colgar con el test nombrado y sin rojo demostrado",
        )
    )

    documento = {
        "_about": (
            "Ronda 101: las cinco reglas nuevas, cada una con un defecto inyectado y su EXIT=1. "
            "Una regla que no se ha visto morder no se sabe si comprueba"
        ),
        "_generated_by": "python scripts/rojo-reglas-v101.py",
        "ronda": 101,
        "tickets": ["T20", "T34", "T44", "T57", "T64"],
        "generaciones": 0,
        "casos": casos,
        "todas_muerden": all(c["muerde"] for c in casos),
        "cuantas": len(casos),
        "restaurado": (
            "cada artefacto se restaura en el mismo proceso: los que no existian se borran y el "
            "que existia se reescribe desde memoria"
        ),
    }
    if args.escribe:
        SALIDA.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    for caso in casos:
        marca = "muerde" if caso["muerde"] else "NO MUERDE"
        print(f"  {caso['bandera']:<34} EXIT={caso['exit_code']}  {marca}")
        if not caso["muerde"]:
            print(f"      {caso['defecto_inyectado']}")
    print(f"  . {documento['cuantas']} reglas · todas muerden: {documento['todas_muerden']}")
    if args.escribe:
        print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    return 0 if documento["todas_muerden"] else 1


if __name__ == "__main__":
    sys.exit(main())
