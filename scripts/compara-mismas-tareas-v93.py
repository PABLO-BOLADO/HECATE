"""Compara los dos brazos sobre la MISMA lista de tareas.

# El defecto que evita

El brazo `con_instruccion` se midio sobre 35 tareas y el `sin_instruccion` sobre 140. Sus notas
agregadas (0,6758 y 0,6044) describen **conjuntos de tareas distintos**, asi que restarlas es el
defecto de la ronda 89: «un numero que sube al cambiar de banco no es un numero que sube».

Aqui se re-puntua el brazo de 140 **solo sobre las 35 tareas comunes** y se compara con el de 35.
"""

from __future__ import annotations

import json
import pathlib
import statistics
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"


def main() -> int:
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    volcado = json.loads((EJEMPLOS / "calidad-banco-v93.json").read_text(encoding="utf-8"))
    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    juez = TaskJudge()
    filas = volcado["generaciones"]

    ids_por_brazo = {
        b: {str(g["tarea"]) for g in filas if g["configuracion"] == b}
        for b in {str(g["configuracion"]) for g in filas}
    }
    comunes = sorted(set.intersection(*ids_por_brazo.values()))
    print(f"tareas comunes a los dos brazos: {len(comunes)}")
    print(f"  con_instruccion: {len(ids_por_brazo.get('con_instruccion', set()))} medidas")
    print(f"  sin_instruccion: {len(ids_por_brazo.get('sin_instruccion', set()))} medidas")
    print()

    resultado: dict[str, dict[str, float]] = {}
    for brazo in sorted(ids_por_brazo):
        propias = [g for g in filas if g["configuracion"] == brazo and str(g["tarea"]) in comunes]
        notas = [
            juez.puntuar_una(
                tarea=str(g["tarea"]),
                respuesta=str(g["texto"]),
                referencia=str(tareas[str(g["tarea"])]["referencia"]),
                keywords=list(tareas[str(g["tarea"])]["keywords"]),
            ).nota
            for g in propias
        ]
        tokens = [float(g["tokens"]) for g in propias if isinstance(g["tokens"], int)]
        truncadas = sum(1 for g in propias if g["truncada"])
        correctas = sum(1 for n in notas if n >= juez.umbral)
        resultado[brazo] = {
            "n": len(notas),
            "nota": round(statistics.fmean(notas), 4),
            "acierto": round(correctas / len(notas), 4),
            "tokens_media": round(statistics.fmean(tokens), 2),
            "truncadas": truncadas,
        }
        print(
            f"  {brazo:18s} n={len(notas):3d} nota={resultado[brazo]['nota']:.4f} "
            f"acierto={resultado[brazo]['acierto']:.4f} "
            f"tokens={resultado[brazo]['tokens_media']:7.2f} truncadas={truncadas:3d}"
        )

    con = resultado.get("con_instruccion")
    sin = resultado.get("sin_instruccion")
    if con and sin:
        print()
        print(
            f"  delta de nota (sin - con), sobre las MISMAS {len(comunes)} tareas: "
            f"{round(sin['nota'] - con['nota'], 4):+.4f}"
        )
        print(f"  delta de tokens: {sin['tokens_media'] - con['tokens_media']:+.2f}")
        print(f"  delta de acierto: {sin['acierto'] - con['acierto']:+.4f}")

    destino = EJEMPLOS / "comparacion-mismas-tareas-v93.json"
    destino.write_text(
        json.dumps(
            {
                "_que_es": (
                    "Los dos brazos sobre la MISMA lista de tareas. Sin esto, restar sus notas "
                    "agregadas compara conjuntos distintos."
                ),
                "tareas_comunes": comunes,
                "n": len(comunes),
                "brazos": resultado,
                "delta_nota_sin_menos_con": round(sin["nota"] - con["nota"], 4)
                if con and sin
                else None,
                "delta_tokens_sin_menos_con": (
                    round(sin["tokens_media"] - con["tokens_media"], 2) if con and sin else None
                ),
            },
            indent=1,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"\n  . {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
