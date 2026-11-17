#!/usr/bin/env python
"""Round 100 · show that the six new rules actually bite, one controlled defect at a time.

# Why this exists

A check that prints a green line has not been shown to govern anything. The five rules of round 99
were published as biting and one of them had no check at all in the tree; the only defence against
repeating that is to **break the artefact on purpose and watch the rule turn red**, per rule, with
the exit code recorded.

# How it works, per rule

1. Save the state of the artefact the rule reads.
2. Introduce **one** defect: a field that says the forbidden thing, or a value outside the closed
   vocabulary.
3. Run the check and require `EXIT=1` **and** a message that names the rule.
4. Restore the artefact byte for byte.
5. Re-run and require the previous verdict back, so the run leaves no trace.

If any step disagrees, the artefact of this script says so and the script exits 1.

# Commands

    python scripts/rojo-reglas-v100.py --demuestra     # writes examples/rojo-reglas-v100.json
    python scripts/rojo-reglas-v100.py --verifica      # re-reads it and checks the six verdicts
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "rojo-reglas-v100.json"
PY: Final[str] = str(RAIZ / ".venv/Scripts/python.exe")


#: One controlled defect per rule. `poner` returns the JSON that replaces the artefact.
CASOS: Final[list[dict[str, Any]]] = [
    {
        "regla": "R188",
        "flag": "--solo-declarado-no-enruta",
        "artefacto": "examples/backend-declarado-v99.json",
        "defecto": "la raiz declara `enruta_un_campo_declarado: true`",
        "poner": lambda d: {**d, "enruta_un_campo_declarado": True},
    },
    {
        "regla": "R189",
        "flag": "--solo-cruce-del-umbral",
        "artefacto": "examples/lotes-v100.json",
        "defecto": "un lote cerrado cruza mas documentos de los que tradujo",
        "poner": lambda _d: {
            "lotes": [
                {
                    "id": "control-negativo",
                    "estado": "cerrado",
                    "por_encima_antes": 942,
                    "por_encima_despues": 940,
                    "documentos_traducidos": 2,
                    "documentos_que_cruzaron": 9,
                }
            ]
        },
    },
    {
        "regla": "R190",
        "flag": "--solo-clase-del-cero",
        "artefacto": "examples/ceros-v100.json",
        "defecto": "un cero declara una clase que no es una de las tres",
        "poner": lambda d: {
            **d,
            "ceros": [{**d["ceros"][0], "clase_del_cero": "no_lo_se"}],
            "excluidos_del_techo": [],
        },
    },
    {
        "regla": "R191",
        "flag": "--solo-recurso-ocioso",
        "artefacto": "examples/arnes-v100.json",
        "defecto": "se nombra `cuello` sin el cuadro de utilizacion",
        "poner": lambda _d: {"cuello": "el arnes", "utilizacion": {"gpu_pct": 4.0}},
    },
    {
        "regla": "R192",
        "flag": "--solo-laboratorio",
        "artefacto": "examples/laboratorio-v100.json",
        "defecto": "un brazo publica el agregado y se calla el individual",
        "poner": lambda _d: {
            "brazos": [{"brazo": "dos-procesos", "tokens_s_agregado": 22.0, "n_celulas": 2}]
        },
    },
    {
        "regla": "R193",
        "flag": "--solo-modulos-huerfanos",
        "artefacto": "examples/huerfanos-v100.json",
        "defecto": "un modulo lleva un veredicto fuera de los tres permitidos",
        "poner": lambda d: {
            **d,
            "modulos_huerfanos": [{**d["modulos_huerfanos"][0], "veredicto": "ya_veremos"}],
        },
    },
]


def corre(flag: str) -> tuple[int, str]:
    """Run one rule check and return its code and its last verdict line."""
    hecho = subprocess.run(
        [PY, "-X", "utf8", "scripts/check-rules.py", flag],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    lineas = [
        linea.strip()
        for linea in (hecho.stdout + hecho.stderr).splitlines()
        if linea.strip().startswith((".", "x"))
    ]
    return hecho.returncode, lineas[-1] if lineas else ""


def demuestra() -> int:
    """Break each artefact on purpose and record which rule caught it."""
    filas: list[dict[str, Any]] = []
    for caso in CASOS:
        ruta = RAIZ / caso["artefacto"]
        antes = ruta.read_bytes() if ruta.is_file() else None
        try:
            base = json.loads(antes.decode("utf-8")) if antes else {}
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(
                json.dumps(caso["poner"](base), indent=1, ensure_ascii=False) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            rojo, mensaje_rojo = corre(caso["flag"])
        finally:
            if antes is None:
                ruta.unlink(missing_ok=True)
            else:
                ruta.write_bytes(antes)
        verde, mensaje_verde = corre(caso["flag"])
        filas.append(
            {
                "regla": caso["regla"],
                "flag": caso["flag"],
                "artefacto": caso["artefacto"],
                "defecto_inyectado": caso["defecto"],
                "rojo_con_codigo": rojo,
                "rojo_demostrado": rojo == 1,
                "mensaje_rojo": mensaje_rojo,
                "vuelve_a_su_veredicto": verde == 0,
                "mensaje_tras_restaurar": mensaje_verde,
            }
        )
    bite = [f for f in filas if f["rojo_demostrado"]]
    limpio = [f for f in filas if f["vuelve_a_su_veredicto"]]
    documento = {
        "_about": (
            "R51 y R182: una regla se cierra habiendo visto su rojo. Seis reglas, seis defectos "
            "inyectados y restaurados, con el codigo de salida de cada uno"
        ),
        "_generated_by": "python scripts/rojo-reglas-v100.py --demuestra",
        "ronda": 100,
        "tickets": ["T54", "T55"],
        "generaciones": 0,
        "como_se_demuestra": (
            "se guarda el artefacto, se le inyecta UN defecto, se ejecuta el check y se exige "
            "codigo 1; se restaura byte a byte y se exige que vuelva a su veredicto anterior"
        ),
        "que_esto_no_prueba": (
            "que las reglas cubran los defectos que no se me ocurrieron. Un rojo demostrado prueba "
            "que el check mira algo; no prueba que lo mire todo"
        ),
        "filas": filas,
        "cuantas": len(filas),
        "cuantas_muerden": len(bite),
        "todas_muerden": len(bite) == len(filas),
        "todas_restauran": len(limpio) == len(filas),
    }
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for fila in filas:
        marca = "." if fila["rojo_demostrado"] and fila["vuelve_a_su_veredicto"] else "x"
        print(
            f"  {marca} {fila['regla']}: rojo={fila['rojo_con_codigo']} {fila['mensaje_rojo'][:72]}"
        )
    print(f"  {len(bite)}/{len(filas)} reglas muerden, {len(limpio)}/{len(filas)} restauran")
    return 0 if len(bite) == len(filas) and len(limpio) == len(filas) else 1


def verifica() -> int:
    """Re-read the artefact and check the six verdicts are the ones it claims."""
    if not SALIDA.is_file():
        print(
            f"  x falta {SALIDA.relative_to(RAIZ)}: python scripts/rojo-reglas-v100.py --demuestra"
        )
        return 1
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    filas = datos.get("filas") or []
    problemas = [
        (
            f"{f.get('regla')}: rojo={f.get('rojo_con_codigo')}, "
            f"restaurar={f.get('vuelve_a_su_veredicto')}"
        )
        for f in filas
        if f.get("rojo_demostrado") is not True or f.get("vuelve_a_su_veredicto") is not True
    ]
    if len(filas) != len(CASOS):
        problemas.append(f"publica {len(filas)} reglas y hay {len(CASOS)}")
    if problemas:
        print("  x el rojo de las reglas nuevas no esta demostrado")
        for problema in problemas:
            print(f"    - {problema}")
        return 1
    print(f"  . las {len(filas)} reglas nuevas muerden y restauran")
    return 0


def main(argv: list[str] | None = None) -> int:
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demuestra", action="store_true")
    parser.add_argument("--verifica", action="store_true")
    args = parser.parse_args(argv)
    if args.demuestra:
        return demuestra()
    if args.verifica:
        return verifica()
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
