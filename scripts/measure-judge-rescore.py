"""Re-puntua las 840 respuestas del organismo con el juez nuevo y recalcula las cuatro metricas.

# Que hace

`examples/emergence-raw-v2.json` guarda las respuestas de las **6 celulas a las 140 tareas** tal
como se generaron. Este script no vuelve a llamar a ningun modelo: **solo cambia el juez**. Asi la
comparacion entre el juez viejo y el nuevo es sobre las mismas respuestas, y cualquier diferencia
que aparezca es del juez y no de la generacion.

# El umbral, y por que se declara

El organismo define «tarea resuelta» con `RESUELVE = 0,7` en la escala de `TaskSetEvaluator`
(Jaccard contra palabras clave). El juez nuevo vive en otra escala (coseno). Se usa **el mismo 0,7**
porque es la misma exigencia declarada, y se publican tambien 0,6 y 0,8 para que se vea si la
conclusion depende del corte. Elegir el corte despues de ver los resultados seria hacer trampa.

Uso:
    python scripts/measure-judge-rescore.py
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

from hecate.runtime.embedding_judge import EmbeddingJudge

RAIZ = Path(__file__).resolve().parent.parent
CRUDO = RAIZ / "examples" / "emergence-raw-v2.json"
TAREAS = RAIZ / "examples" / "judge-tasks.json"
SALIDA = RAIZ / "examples" / "emergence-rescored.json"

UMBRAL = 0.7
CORTES_SENSIBILIDAD = (0.6, 0.7, 0.8)
CINCO_POR_CIENTO = 0.05


def main() -> int:
    """Ejecuta el re-puntuado y las cuatro metricas."""
    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    filas = crudo["filas"]
    celdas = [c["id"] for c in crudo["celdas"]]

    juez = EmbeddingJudge()
    pares = [
        (fila["respuesta"], tareas[fila["tarea"]]["referencia"])  # type: ignore[index]
        for fila in filas
    ]
    notas = juez.score_lote(pares)
    print(f"filas={len(filas)} celdas={len(celdas)}")

    # Matriz tarea -> celda -> nota.
    matriz: dict[str, dict[str, float]] = {}
    for fila, nota in zip(filas, notas, strict=True):
        matriz.setdefault(fila["tarea"], {})[fila["celda"]] = nota
    print(f"tareas_con_matriz={len(matriz)}")

    for corte in CORTES_SENSIBILIDAD:
        metricas = calcular(matriz, celdas, corte)
        etiqueta = "PRINCIPAL" if corte == UMBRAL else "sensibilidad"
        print(f"--- corte={corte:.1f} ({etiqueta}) ---")
        for clave, valor in metricas.items():
            print(f"  {clave}={valor}")

    SALIDA.write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-judge-rescore.py",
                "juez": juez.nombre,
                "umbral": UMBRAL,
                "cortes_sensibilidad": list(CORTES_SENSIBILIDAD),
                "metricas": {str(c): calcular(matriz, celdas, c) for c in CORTES_SENSIBILIDAD},
                "notas": {
                    tarea: {celda: round(nota, 6) for celda, nota in valores.items()}
                    for tarea, valores in matriz.items()
                },
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"escrito {SALIDA}")
    return 0


def calcular(
    matriz: dict[str, dict[str, float]], celdas: list[str], corte: float
) -> dict[str, object]:
    """Las cuatro metricas del ADR 0027, recalculadas con un corte dado."""
    tareas = sorted(matriz)
    resueltas: dict[str, set[str]] = {celda: set() for celda in celdas}
    for tarea in tareas:
        for celda, nota in matriz[tarea].items():
            if nota >= corte:
                resueltas[celda].add(tarea)
    union = {tarea for tarea in tareas if any(tarea in resueltas[c] for c in celdas)}
    mejor_celda = max(celdas, key=lambda c: len(resueltas[c]))
    cobertura = len(union) - len(resueltas[mejor_celda])

    # Redundancia: cuantas celulas se pueden quitar sin perder mas del 5 % de la union.
    quitables = 0
    for celda in celdas:
        sin_ella = {
            tarea for tarea in tareas if any(tarea in resueltas[c] for c in celdas if c != celda)
        }
        if len(union) == 0 or (len(union) - len(sin_ella)) / len(union) <= CINCO_POR_CIENTO:
            quitables += 1

    # Celula debil: nunca gana su tarea en ninguna de las 140.
    gana = dict.fromkeys(celdas, 0)
    for tarea in tareas:
        notas = matriz[tarea]
        mejor = max(notas.values())
        for celda, nota in notas.items():
            if nota >= mejor - 1e-12 and mejor > 0:
                gana[celda] += 1
    debiles = [c for c in celdas if gana[c] == 0]

    # Especializacion: cuando el oraculo y una constante aciertan la celula ganadora.
    constantes = {}
    for celda in celdas:
        aciertos = sum(1 for tarea in tareas if matriz[tarea][celda] >= corte)
        constantes[celda] = aciertos
    mejor_constante = max(constantes.values())
    media_mejor = statistics.fmean(max(matriz[tarea].values()) for tarea in tareas)
    return {
        "resueltas_union": len(union),
        "resueltas_mejor_celda": len(resueltas[mejor_celda]),
        "mejor_celda": mejor_celda,
        "cobertura": cobertura,
        "celdas_quitables": quitables,
        "celdas_debiles": ",".join(debiles) if debiles else "ninguna",
        "aciertos_mejor_constante": mejor_constante,
        "nota_media_del_oraculo": round(media_mejor, 4),
    }


if __name__ == "__main__":
    sys.exit(main())
