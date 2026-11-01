"""A/B de las politicas de reparto sobre las mismas 840 respuestas, con el juez nuevo.

# Que compara y que no

Se comparan las politicas cuya **seleccion no depende del juez**: constante, azar top-2 y oraculo.
`utility_matching` queda fuera porque su vector de seleccion vive en Rust y no esta exportado; su
cota se publica en `docs/benchmarks/policy-confidence-intervals-v2.md`.

Los tiempos y los tokens **no** son del juez nuevo: son los de la generacion original, que no se ha
repetido. Se incluyen porque una politica que gana calidad gastando el triple es una decision
distinta, y ocultarlo seria vender media tabla.

Uso:
    python scripts/measure-policies-ab.py
"""

from __future__ import annotations

import json
import random
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CRUDO = RAIZ / "examples" / "emergence-raw-v2.json"
REPUNTUADO = RAIZ / "examples" / "emergence-rescored.json"
SALIDA = RAIZ / "examples" / "policies-ab-v39.json"

SEMILLA = 0x4845_4341_5445
REPETICIONES = 200


def percentil(valores: list[float], fraccion: float) -> float:
    """Percentil por interpolacion lineal sobre la lista ordenada."""
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    posicion = fraccion * (len(ordenados) - 1)
    bajo = int(posicion)
    alto = min(bajo + 1, len(ordenados) - 1)
    peso = posicion - bajo
    return ordenados[bajo] * (1 - peso) + ordenados[alto] * peso


def main() -> int:
    """Calcula la tabla A/B."""
    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    notas: dict[str, dict[str, float]] = json.loads(REPUNTUADO.read_text(encoding="utf-8"))["notas"]
    celdas = sorted({celda for valores in notas.values() for celda in valores})
    tareas = sorted(notas)

    # Tiempos y tokens por (tarea, celda), de la generacion original.
    tiempo: dict[tuple[str, str], float] = {}
    tokens: dict[tuple[str, str], float] = {}
    for fila in crudo["filas"]:
        tiempo[(fila["tarea"], fila["celda"])] = float(fila["ms"])
        tokens[(fila["tarea"], fila["celda"])] = float(fila["tokens"])

    generador = random.Random(SEMILLA)  # noqa: S311 - semilla fija, se busca reproducibilidad
    selecciones: dict[str, list[str]] = {}
    selecciones["oraculo"] = [max(celdas, key=lambda c: notas[t][c]) for t in tareas]
    for celda in celdas:
        selecciones[f"constante_{celda}"] = [celda] * len(tareas)
    for nombre in ("azar_top2",):
        elegidas = []
        for tarea in tareas:
            par = generador.sample(celdas, 2)
            elegidas.append(max(par, key=lambda c: notas[tarea][c]))
        selecciones[nombre] = elegidas

    filas: list[dict[str, object]] = []
    print("politica,nota,tokens,p50_ms,p95_ms")
    for nombre, elegidas in selecciones.items():
        valores = [notas[t][c] for t, c in zip(tareas, elegidas, strict=True)]
        tiempos = [tiempo[(t, c)] for t, c in zip(tareas, elegidas, strict=True)]
        gastados = [tokens[(t, c)] for t, c in zip(tareas, elegidas, strict=True)]
        fila = {
            "politica": nombre,
            "nota": round(statistics.fmean(valores), 4),
            "tokens": round(statistics.fmean(gastados), 1),
            "p50_ms": round(percentil(tiempos, 0.50), 1),
            "p95_ms": round(percentil(tiempos, 0.95), 1),
        }
        filas.append(fila)
        print(f"  {nombre},{fila['nota']},{fila['tokens']},{fila['p50_ms']},{fila['p95_ms']}")

    filas.sort(key=lambda f: -float(f["nota"]))  # type: ignore[arg-type]
    print("--- ordenado por nota ---")
    for fila in filas:
        print(f"  {fila['politica']}: {fila['nota']}")

    SALIDA.write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-policies-ab.py",
                "juez": "sentence-transformers/all-MiniLM-L6-v2 (coseno, corte 0,7)",
                "nota_sobre": "notas de examples/emergence-rescored.json",
                "tiempos_y_tokens": "generacion original de v3.6.0, NO repetida",
                "advertencia": (
                    "utility_matching no aparece: su seleccion vive en Rust y no esta exportada"
                ),
                "politicas": filas,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"escrito {SALIDA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
