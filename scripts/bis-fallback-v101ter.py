"""A pair on which the two judges disagree, for the precondition of the fallback test (T30).

The fallback test of prompt 101-bis checked "the score is the Jaccard fallback" on the mock
engine's text, for which the embedding judge and Jaccard both say 0. A precondition that is 0 on
both sides cannot tell the fallback from its absence.

This script looks, in the 840 answers already scored (`examples/bis-notas-v101ter.json`), for
pairs where the embedding score and the Jaccard score differ by more than 0.1 with neither at
zero, and picks one by a rule stated here before it is applied:

    among the pairs with both scores >= 0.2 whose answer is one line of at most 160 ASCII
    characters without a double quote (so that it can be a Rust literal), the one with the
    largest absolute difference; ties go to the first in the order of the dump.

`--verifica` also reads `crates/core/hecate-node/tests/fallback_jaccard.rs` and fails if the
task, the answer or the embedding score written there are not the ones of the artifact.

Usage:
    python scripts/bis-fallback-v101ter.py --busca-par
    python scripts/bis-fallback-v101ter.py --verifica
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "bis-fallback-v101ter.json"
NOTAS: Final[Path] = EJ / "bis-notas-v101ter.json"
VOLCADO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"
TEST: Final[Path] = RAIZ / "crates/core/hecate-node/tests/fallback_jaccard.rs"

DIFERENCIA_MINIMA: Final[float] = 0.1
SUELO: Final[float] = 0.2
LARGO_MAXIMO: Final[int] = 160


def sirve_de_literal(texto: str) -> bool:
    return len(texto) <= LARGO_MAXIMO and texto.isascii() and '"' not in texto and "\n" not in texto


def busca() -> dict[str, Any]:
    notas = json.loads(NOTAS.read_text(encoding="utf-8"))["filas"]
    volcado = json.loads(VOLCADO.read_text(encoding="utf-8"))["filas"]
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    diferencias = [abs(f["embeddings"] - f["jaccard"]) for f in notas]
    distintos = [
        i
        for i, f in enumerate(notas)
        if diferencias[i] > DIFERENCIA_MINIMA and f["embeddings"] > 0 and f["jaccard"] > 0
    ]
    candidatos = [
        i
        for i in distintos
        if notas[i]["embeddings"] >= SUELO
        and notas[i]["jaccard"] >= SUELO
        and sirve_de_literal(volcado[i]["respuesta"])
    ]
    elegido = max(candidatos, key=lambda i: (diferencias[i], -i)) if candidatos else None
    par = None
    if elegido is not None:
        fila = notas[elegido]
        tarea = tareas[fila["tarea"]]
        par = {
            "tarea": fila["tarea"],
            "celda": fila["celda"],
            "prompt": tarea["prompt"],
            "referencia": tarea["referencia"],
            "respuesta": volcado[elegido]["respuesta"],
            "embeddings": fila["embeddings"],
            "jaccard": fila["jaccard"],
            "diferencia": round(diferencias[elegido], 6),
        }
    return {
        "generado_por": "scripts/bis-fallback-v101ter.py",
        "documento": "PROMPT 101-TER · T30",
        "generaciones": 0,
        "fuente": "examples/bis-notas-v101ter.json",
        "regla_de_eleccion": (
            "both scores >= 0.2, the answer one line of at most 160 ASCII characters without a "
            "double quote, largest absolute difference, ties to the first in the dump"
        ),
        "filas": len(notas),
        "pares_que_difieren": {
            "definicion": "absolute difference > 0.1 and neither score at zero",
            "cuantos": len(distintos),
            "fraccion": round(len(distintos) / len(notas), 4),
        },
        "ambos_cero": sum(1 for f in notas if f["embeddings"] == 0 and f["jaccard"] == 0),
        "diferencia_absoluta_media": round(statistics.fmean(diferencias), 4),
        "candidatos_a_literal": len(candidatos),
        "par": par,
        "p6": {"pide": "a pair with embeddings != Jaccard exists", "se_cumple": bool(distintos)},
        "usado_en": "crates/core/hecate-node/tests/fallback_jaccard.rs",
    }


def verifica() -> int:
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    problemas: list[str] = []
    par = datos["par"]
    if par is None:
        problemas.append("no pair was found")
    else:
        if par["diferencia"] <= DIFERENCIA_MINIMA or min(par["embeddings"], par["jaccard"]) <= 0:
            problemas.append("the pair does not separate the judges")
        fuente = TEST.read_text(encoding="utf-8")

        def constante(nombre: str) -> str:
            hallado = re.search(rf"const {nombre}: [^=]+= ([^;]+);", fuente)
            return hallado.group(1).strip().strip('"') if hallado else ""

        if constante("TAREA") != par["tarea"]:
            problemas.append("the test uses another task")
        if constante("RESPUESTA") != par["respuesta"]:
            problemas.append("the test uses another answer")
        escrita = float(constante("NOTA_DE_EMBEDDINGS").replace("_", "") or "nan")
        if abs(escrita - par["embeddings"]) > 1e-6:
            problemas.append("the test quotes another embedding score")
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        print(
            f"bis-fallback: {datos['pares_que_difieren']['cuantos']} of {datos['filas']} pairs "
            f"differ; chosen {par['tarea']}/{par['celda']}: embeddings {par['embeddings']}, "
            f"Jaccard {par['jaccard']}"
        )
    return 1 if problemas else 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--busca-par", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.busca_par:
        datos = busca()
        SALIDA.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return verifica()


if __name__ == "__main__":
    sys.exit(main())
