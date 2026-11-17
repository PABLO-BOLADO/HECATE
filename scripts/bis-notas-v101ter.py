"""The 840 existing answers, each with every score the review layer could read.

Prompt 101-ter asks how often the review layer fires and how often it would fire if it read a
real confidence. Answering needs, per row of `examples/emergence-raw-v2.json`:

* `embeddings` — the score the node writes in `quality_score`: its default judge, the embedding
  sidecar, against the task's reference;
* `jaccard` — the score of the fallback judge, the one a node without its sidecar uses;
* `task_judge` and `resuelta` — the verdict of `hecate.runtime.task_judge.TaskJudge`, the judge
  of the bank, the same one `scripts/bis-logprob-v101bis.py` used;
* `confianza` — `exp(mean token log-probability)`, stored in the dump since round 79.

The embedding model scores text; it generates nothing. No engine is started.

Usage:
    python scripts/bis-notas-v101ter.py --escribe
    python scripts/bis-notas-v101ter.py --verifica
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "bis-notas-v101ter.json"
VOLCADO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"

sys.path.insert(0, str(RAIZ / "python"))


def cargar(nombre: str) -> Any:
    """Loads a sibling script as a module (their names have hyphens)."""
    ruta = RAIZ / "scripts" / nombre
    especificacion = importlib.util.spec_from_file_location(nombre.replace("-", "_")[:-3], ruta)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[especificacion.name] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def escribe() -> dict[str, Any]:
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez_py = cargar("bis-juez-v101bis.py")
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    volcado = json.loads(VOLCADO.read_text(encoding="utf-8"))["filas"]

    sidecar = juez_py.Sidecar()
    try:
        embeddings = sidecar.puntuar(
            [(f["respuesta"], tareas[f["tarea"]]["referencia"]) for f in volcado]
        )
        modelo = sidecar.modelo
    finally:
        sidecar.cerrar()

    juez = TaskJudge()
    filas = []
    for fila, crudo in zip(volcado, embeddings, strict=True):
        tarea = tareas[fila["tarea"]]
        veredicto = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=str(fila["respuesta"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        filas.append(
            {
                "tarea": fila["tarea"],
                "celda": fila["celda"],
                "tokens": int(fila["tokens"]),
                "embeddings": round(min(1.0, max(0.0, float(crudo))), 6),
                "jaccard": round(
                    juez_py.jaccard_con_referencia(tarea["referencia"], fila["respuesta"]), 6
                ),
                "task_judge": round(float(veredicto.nota), 6),
                "resuelta": bool(veredicto.nota >= juez.umbral),
                "confianza": float(fila["confianza"]),
            }
        )
    return {
        "generado_por": "scripts/bis-notas-v101ter.py",
        "documento": "PROMPT 101-TER",
        "generaciones": 0,
        "fuente": "examples/emergence-raw-v2.json x examples/judge-tasks.json",
        "juez_de_embeddings": modelo,
        "umbral_de_resuelta": juez.umbral,
        "columnas": {
            "embeddings": "cosine of the sidecar, clamped to [0, 1]: the node's `quality_score`",
            "jaccard": "mesh_quality::reference::jaccard_con_referencia (the fallback judge)",
            "task_judge": "hecate.runtime.task_judge.TaskJudge().puntuar_una(...).nota",
            "resuelta": "task_judge >= umbral_de_resuelta",
            "confianza": "exp(mean token log-probability), from the dump",
        },
        "filas": filas,
    }


def verifica() -> int:
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    filas = datos["filas"]
    problemas = []
    if len(filas) != 840:
        problemas.append("not 840 rows")
    if any(not 0.0 <= f[c] <= 1.0 for f in filas for c in ("embeddings", "jaccard", "confianza")):
        problemas.append("a score outside [0, 1]")
    if datos["generaciones"] != 0:
        problemas.append("generations were declared")
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        print(
            f"bis-notas: {len(filas)} rows; embeddings >= 0.7 in "
            f"{sum(f['embeddings'] >= 0.7 for f in filas)}, resolved "
            f"{sum(f['resuelta'] for f in filas)}"
        )
    return 1 if problemas else 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--escribe", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.escribe:
        datos = escribe()
        SALIDA.write_text(json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return verifica()


if __name__ == "__main__":
    sys.exit(main())
