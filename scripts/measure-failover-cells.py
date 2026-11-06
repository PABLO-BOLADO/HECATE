"""Fiabilidad a fallo real: retirar una celula y contar las tareas que sobreviven (R64, V77-4).

# Que mide

La tercera dimension de la matriz del ADR 0086 se habia aproximado. Aqui se mide de verdad: se
**retira una celula del pool** y se cuenta cuantas de las 140 tareas siguen teniendo una celula que
las resuelva. No hace falta inferencia nueva: las notas por tarea y celula ya estan en
`examples/emergence-rescored.json`.

Dos numeros por celula:

- **cobertura_tras_fallo**: fraccion de tareas que siguen resueltas por alguna celula superviviente.
- **tareas_que_pierde**: cuantas tareas deja sin resolver, es decir, cuantas dependian **solo** de
  ella. Una celula que no pierde ninguna no aporta redundancia: aporta capacidad, que es distinto.

Salida: `examples/failover-cells-v78.json`.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS: Final = RAIZ / "examples"
SALIDA: Final = EJEMPLOS / "failover-cells-v78.json"

#: Umbral de «resuelta», el mismo que el resto del proyecto.
RESUELVE: Final[float] = 0.70


def main() -> int:
    datos = json.loads((EJEMPLOS / "emergence-rescored.json").read_text(encoding="utf-8"))
    notas: dict[str, dict[str, float]] = {
        str(tarea): {str(celda): float(nota) for celda, nota in suyas.items()}
        for tarea, suyas in datos["notas"].items()
    }
    celdas = sorted({celda for suyas in notas.values() for celda in suyas})

    resueltas_por: dict[str, list[str]] = {}
    for tarea, suyas in notas.items():
        resueltas_por[tarea] = [c for c, n in suyas.items() if n >= RESUELVE]

    total = len(resueltas_por)
    resueltas_enteras = sum(1 for cs in resueltas_por.values() if cs)
    sin_celda = {
        c: [t for t, cs in resueltas_por.items() if c in cs and len(cs) == 1] for c in celdas
    }

    filas: list[dict] = []
    for retirada in celdas:
        supervivientes = [c for c in celdas if c != retirada]
        siguen = sum(
            1 for tarea, cs in resueltas_por.items() if any(c in cs for c in supervivientes)
        )
        filas.append(
            {
                "retirada": retirada,
                "cobertura_tras_fallo": round(siguen / total, 4),
                "tareas_que_pierde": len(sin_celda[retirada]),
                "dependencia_exclusiva_pct": round(100 * len(sin_celda[retirada]) / total, 2),
            }
        )

    filas.sort(key=lambda f: f["tareas_que_pierde"])
    artefacto = {
        "regla": "R64 · ADR 0086 · tercera dimension medida, no aproximada",
        "tareas": total,
        "celdas": celdas,
        "umbral_resuelve": RESUELVE,
        "pool_completo_resueltas": resueltas_enteras,
        "pool_completo_cobertura": round(resueltas_enteras / total, 4),
        "peor_cobertura_tras_fallo": min(f["cobertura_tras_fallo"] for f in filas),
        "mediana_cobertura_tras_fallo": round(
            statistics.median(f["cobertura_tras_fallo"] for f in filas), 4
        ),
        "celulas_que_no_pierden_ninguna": [
            f["retirada"] for f in filas if f["tareas_que_pierde"] == 0
        ],
        "por_celula": filas,
        "nota": (
            "Una celula que no pierde ninguna tarea no aporta redundancia: aporta capacidad. "
            "La redundancia del pool es la mediana de cobertura tras fallo, no el maximo."
        ),
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"pool completo: {resueltas_enteras}/{total} resueltas")
    for fila in filas:
        print(
            f"  sin {fila['retirada']:22s} cobertura {fila['cobertura_tras_fallo']:.4f} "
            f"pierde {fila['tareas_que_pierde']:3d} ({fila['dependencia_exclusiva_pct']:.2f} %)"
        )
    print(f"\nmediana de cobertura tras fallo: {artefacto['mediana_cobertura_tras_fallo']:.4f}")
    print(f"artefacto -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
