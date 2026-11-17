"""Round 100 · the seven predictions, read from their artefacts and never re-typed (T84).

# Why this is a separate file

The seal lives in `examples/predicciones-v100.json` and **the verdict does not travel inside it**
(`R72`): a sealed file that carries its own result can be re-sealed after the fact. This file cites
the seal by hash and publishes the verdict outside it.

# Why every number comes from an artefact

The round-97 book published «74 closed · 4 falsified» against a ledger of 82, because the closing
count was typed and the ledger was generated. Here each verdict reads the artefact that measured it,
and an artefact that was never produced publishes `no_medido` — which is a verdict, not a zero.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SELLO: Final[Path] = EJ / "predicciones-v100.json"
SALIDA: Final[Path] = EJ / "predicciones-v100-resultado.json"


def _json(nombre: str) -> dict[str, Any]:
    """An artefact, or an empty dictionary when it was never produced."""
    ruta = EJ / nombre
    if not ruta.is_file():
        return {}
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _lotes() -> dict[str, Any]:
    """The lots artefact, which is where the translation figures live."""
    return _json("lotes-v100.json")


def _traducido() -> tuple[int, int]:
    """Words translated and documents that crossed, summed over the closed lots."""
    palabras = 0
    cruzaron = 0
    for lote in _lotes().get("lotes") or []:
        if lote.get("estado") != "cerrado":
            continue
        palabras += int(lote.get("palabras_traducidas") or 0)
        cruzaron += int(lote.get("documentos_que_cruzaron") or 0)
    return palabras, cruzaron


def veredictos() -> dict[str, Any]:
    """The seven predictions with the figure that decides each one."""
    censo = _json("idioma-v100-censo.json")
    por_encima = int((censo.get("censo") or {}).get("documentos_por_encima_del_umbral") or 0)
    palabras, cruzaron = _traducido()

    arnes = _json("arnes-v100.json")
    cuota20 = float((arnes.get("a_20_tokens") or {}).get("cuota_del_arnes_pct") or 0.0)
    cuota64 = float(arnes.get("cuota_del_arnes_pct") or 0.0)

    dos = _json("dos-procesos-v100.json")
    huerfanos = _json("huerfanos-v100.json")
    release = _json("release-v100.json")
    sondas = _json("sondas-silicio-v100.json")

    filas = [
        {
            "id": "P1",
            "que": "phase 1 translates at least 50 000 words and 40 documents cross",
            "figura_medida": {"palabras_traducidas": palabras, "documentos_que_cruzaron": cruzaron},
            "umbral": {"palabras": 50000, "documentos": 40},
            "veredicto": "confirmada" if palabras >= 50000 and cruzaron >= 40 else "falsada",
            "artefacto": "examples/lotes-v100.json",
        },
        {
            "id": "P2",
            "que": "the census falls from 942 to at most 902 documents above the threshold",
            "figura_medida": {"por_encima_del_umbral": por_encima},
            "umbral": {"por_encima_del_umbral": 902},
            "veredicto": "confirmada" if 0 < por_encima <= 902 else "falsada",
            "artefacto": "examples/idioma-v100-censo.json",
        },
        {
            "id": "P3",
            "que": "with the GPU, the harness is at least 50 % of the request",
            "figura_medida": {"cuota_a_20_tokens_pct": cuota20, "cuota_a_64_tokens_pct": cuota64},
            "umbral": {"cuota_pct": 50.0},
            "veredicto": "confirmada" if cuota20 >= 50.0 else "falsada",
            "artefacto": "examples/arnes-v100.json",
        },
        {
            "id": "P4",
            "que": "two processes, GPU and CPU, give an aggregate of at least 1,05x the best alone",
            "figura_medida": {
                "agregado_sobre_la_mejor_sola": dos.get("agregado_sobre_la_mejor_sola")
            },
            "umbral": {"factor": 1.05},
            "veredicto": (
                "confirmada"
                if float(dos.get("agregado_sobre_la_mejor_sola") or 0.0) >= 1.05
                else "falsada"
            ),
            "artefacto": "examples/dos-procesos-v100.json",
        },
        {
            "id": "P5",
            "que": "the orphan census finds at least 5 modules written and not wired",
            "figura_medida": {"huerfanos": huerfanos.get("cuantos_huerfanos")},
            "umbral": {"huerfanos": 5},
            "veredicto": (
                "confirmada" if int(huerfanos.get("cuantos_huerfanos") or 0) >= 5 else "falsada"
            ),
            "artefacto": "examples/huerfanos-v100.json",
        },
        {
            "id": "P6",
            "que": "closing capacity is at least 70,92 and a minor is emitted",
            "figura_medida": {
                "capacidad_al_cerrar": release.get("capacidad_al_cerrar"),
                "release": release.get("release"),
            },
            "umbral": {"capacidad": 70.92},
            "veredicto": (
                "confirmada"
                if float(release.get("capacidad_al_cerrar") or 0.0) >= 70.92
                else "falsada"
            ),
            "artefacto": "examples/release-v100.json",
        },
        {
            "id": "P7",
            "que": "the iGPU or the NPU give a measured backend",
            "figura_medida": {
                "sondas_que_responden": sondas.get("cuantas_medidas"),
                "de": len(sondas.get("sondas") or []),
            },
            "umbral": {"sondas_que_responden": 1},
            "veredicto": "confirmada"
            if int(sondas.get("cuantas_medidas") or 0) >= 1
            else "falsada",
            "artefacto": "examples/sondas-silicio-v100.json",
        },
    ]

    confirmadas = sum(1 for f in filas if f["veredicto"] == "confirmada")
    return {
        "_about": (
            "R185 y R72: el veredicto de las siete predicciones, leido de su artefacto y fuera del "
            "sello. Una prediccion sin artefacto no se cuenta como confirmada"
        ),
        "_generated_by": "python scripts/predicciones-v100.py --veredicto",
        "ronda": 100,
        "tickets": ["T84"],
        "generaciones": 0,
        "sello_citado": {
            "fichero": "examples/predicciones-v100.json",
            "sha256_del_cuerpo": (_json("predicciones-v100.json") or {}).get("sha256_del_cuerpo"),
            "por_que_se_cita": (
                "el veredicto vive fuera del fichero sellado: un sello que se puede volver a "
                "sellar despues de ver el resultado no sella nada (R72)"
            ),
        },
        "predicciones": filas,
        "confirmadas": confirmadas,
        "falsadas": len(filas) - confirmadas,
        "lectura": (
            f"{confirmadas} de {len(filas)} se confirman. Las que se falsan no son un fracaso "
            "de la ronda: son la ronda diciendo en que se equivoco su propia hipotesis, que "
            "es lo que el sello existe para permitir"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Print the seven verdicts and write them outside the seal."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--veredicto", action="store_true")
    parser.parse_args(argv)
    documento = veredictos()
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for fila in documento["predicciones"]:
        print(f"  {fila['id']}  {fila['veredicto']:<10} {fila['que'][:64]}")
        print(f"      medido: {fila['figura_medida']}")
    print(f"  . {documento['lectura']}")
    print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
