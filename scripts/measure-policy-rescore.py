"""Recalcula los numeros de politica del router con el juez nuevo, sobre las mismas 840 respuestas.

# Que se puede recalcular y que no

La **seleccion** de `utility_matching` no depende del juez: se calcula con los perfiles de celula
(GFLOPS, VRAM) y los requisitos de la tarea, y no mira la calidad de la respuesta. Lo que cambia
con el juez es **la nota de la respuesta elegida**.

Por tanto:

- **Constante, oraculo y azar top-2** se recalculan aqui sin ambiguedad: su seleccion es fija.
- **`utility_matching`** necesita el vector de seleccion del router, que vive en Rust. Se publica su
  **cota**: como mucho puede sacar lo que el oraculo (0,6154) y como minimo lo que la peor celula
  constante. Cualquier valor dentro de ese rango es compatible con estas 840 respuestas.

Uso:
    python scripts/measure-policy-rescore.py
"""

from __future__ import annotations

import json
import random
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REPUNTUADO = RAIZ / "examples" / "emergence-rescored.json"

CELDA_CONSTANTE = "llama-3.2-3b"
SEMILLA = 0x4845_4341_5445
REPETICIONES_AZAR = 200


def main() -> int:
    """Calcula las politicas cuya seleccion no depende del juez."""
    datos = json.loads(REPUNTUADO.read_text(encoding="utf-8"))
    notas: dict[str, dict[str, float]] = datos["notas"]
    celdas = sorted({celda for valores in notas.values() for celda in valores})
    tareas = sorted(notas)
    print(f"tareas={len(tareas)} celdas={len(celdas)}")

    medias = {celda: statistics.fmean(notas[t][celda] for t in tareas) for celda in celdas}
    print("celda,nota_media")
    for celda, valor in sorted(medias.items(), key=lambda par: -par[1]):
        print(f"  {celda},{valor:.4f}")

    constante = medias[CELDA_CONSTANTE]
    oraculo = statistics.fmean(max(notas[t].values()) for t in tareas)
    peor = min(medias.values())

    # Azar top-2: elegir dos celulas al azar por tarea y quedarse con la mejor de las dos. Se
    # repite con semilla fija; con 200 repeticiones la media esta estable y el resultado es
    # reproducible, que es lo que hace falta para citarlo.
    # PRNG con semilla fija a proposito: se busca reproducibilidad, no seguridad.
    generador = random.Random(SEMILLA)  # noqa: S311
    medias_azar = []
    for _ in range(REPETICIONES_AZAR):
        suma = 0.0
        for tarea in tareas:
            par = generador.sample(celdas, 2)
            suma += max(notas[tarea][celda] for celda in par)
        medias_azar.append(suma / len(tareas))

    azar = statistics.fmean(medias_azar)
    print(f"constante_{CELDA_CONSTANTE}={constante:.4f}")
    print(f"azar_top2={azar:.4f}")
    print(f"oraculo={oraculo:.4f}")
    print(f"peor_constante={peor:.4f}")
    print(f"margen_oraculo_sobre_constante={oraculo - constante:.4f}")
    print(f"cota_inferior_utility_matching={peor:.4f}")
    print(f"cota_superior_utility_matching={oraculo:.4f}")
    print(f"repeticiones_azar={REPETICIONES_AZAR}")
    print(f"desviacion_azar={statistics.pstdev(medias_azar):.6f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
