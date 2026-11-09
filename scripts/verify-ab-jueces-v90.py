"""El A/B de los dos jueces, recalculable (T24, R3, R123).

Sobre las **mismas 840 respuestas** (140 tareas x 6 celulas), compara el juez de una componente
(`sentence-transformers/all-MiniLM-L6-v2`, coseno, corte 0,7) con el de tres componentes
(correccion 40, razonamiento 40, calibracion 20).

# Que publica

  - cuantas tareas coinciden en la celula ganadora;
  - el **kappa de Cohen** de esa eleccion (el acuerdo que no se debe al azar);
  - el **Pearson** de las notas (840 pares), que mide otra cosa: parecido, no acuerdo;
  - el recuento de ganadoras por juez.

# Por que las dos cifras no se contradicen (y por eso se publican juntas)

El Pearson puede ser moderado mientras el kappa es nulo: dos jueces dan notas parecidas en promedio
pero **eligen distinto** cuando hay que decidir. Un kappa de 0,015 sobre 140 decisiones significa
que el acuerdo es el del azar, y es lo que importa cuando el juez se usa para **seleccionar** una
celula.

Uso::

    python scripts/verify-ab-jueces-v90.py            # la tabla
    python scripts/verify-ab-jueces-v90.py --json     # el artefacto
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

#: El volcado del juez retirado, tarea a tarea.
FUENTE_VIEJA = "emergence-rescored.json"

#: El volcado de respuestas y confianzas, del que se re-puntua con el juez vigente.
FUENTE_RESPUESTAS = "emergence-raw-v2.json"


def _kappa(a: list[str], b: list[str]) -> float:
    """Kappa de Cohen para dos etiquetas categoricas.

    `po` es el acuerdo observado y `pe` el que se esperaria si las dos etiquetas fueran
    independientes con sus frecuencias marginales. El kappa descuenta el segundo: es la diferencia
    entre «aciertan lo mismo» y «aciertan lo mismo que acertarian tirando un dado con esas cargas».
    """
    n = len(a)
    if n == 0:
        return 0.0
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 0.0


def _notas_del_juez_vigente(
    catalogo: list[dict], por_celda: dict[str, dict[str, dict]]
) -> dict[str, dict[str, float]]:
    """La nota de cada (celda, tarea) con el juez de tres componentes y su calibracion de tanda."""
    juez = TaskJudge()
    nuevo: dict[str, dict[str, float]] = {}
    for celda, respuestas in sorted(por_celda.items()):
        veredictos = juez.puntuar_tanda(
            tareas=catalogo,
            respuestas={str(t["id"]): str(respuestas[str(t["id"])]["respuesta"]) for t in catalogo},
            confianzas={
                str(t["id"]): float(respuestas[str(t["id"])]["confianza"]) for t in catalogo
            },
        )
        nuevo[celda] = {str(t["id"]): v.nota for t, v in zip(catalogo, veredictos, strict=True)}
    return nuevo


def main(argv: list[str] | None = None) -> int:
    """Calcula el acuerdo entre los dos jueces y lo publica."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="solo el artefacto, sin la tabla")
    args = parser.parse_args(argv)

    viejo = json.loads((EJEMPLOS / FUENTE_VIEJA).read_text(encoding="utf-8"))["notas"]
    catalogo = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    crudo = json.loads((EJEMPLOS / FUENTE_RESPUESTAS).read_text(encoding="utf-8"))
    por_celda: dict[str, dict[str, dict]] = {}
    for fila in crudo["filas"]:
        por_celda.setdefault(fila["celda"], {})[fila["tarea"]] = fila

    nuevo = _notas_del_juez_vigente(catalogo, por_celda)
    celdas = sorted(por_celda)

    ganadoras_nuevo: list[str] = []
    ganadoras_viejo: list[str] = []
    pares: list[tuple[float, float]] = []
    for tarea in catalogo:
        tid = str(tarea["id"])
        ganadoras_nuevo.append(max(celdas, key=lambda c: nuevo[c][tid]))
        ganadoras_viejo.append(max(celdas, key=lambda c: float(viejo[tid][c])))
        pares.extend((float(viejo[tid][celda]), nuevo[celda][tid]) for celda in celdas)

    coinciden = sum(x == y for x, y in zip(ganadoras_nuevo, ganadoras_viejo, strict=True))
    n = len(catalogo)
    artefacto = {
        "generado_por": "scripts/verify-ab-jueces-v90.py",
        "reglas": "R3, R75, R123",
        "juez_retirado": "sentence-transformers/all-MiniLM-L6-v2 (coseno, corte 0,7)",
        "juez_vigente": "3 componentes (correccion 40, razonamiento 40, calibracion 20)",
        "tareas": n,
        "celdas": len(celdas),
        "pares_de_notas": len(pares),
        "coinciden_en_la_ganadora": coinciden,
        "proporcion_de_acuerdo": round(coinciden / n, 6),
        "kappa_de_cohen": round(_kappa(ganadoras_nuevo, ganadoras_viejo), 6),
        "pearson_de_las_notas": round(
            statistics.correlation([p[0] for p in pares], [p[1] for p in pares]), 6
        ),
        "ganadoras_por_juez": {
            "retirado": dict(Counter(ganadoras_viejo).most_common()),
            "vigente": dict(Counter(ganadoras_nuevo).most_common()),
        },
        "lectura": (
            "el kappa es el del azar mientras el Pearson es moderado: los dos jueces dan notas "
            "parecidas en promedio y eligen distinto cuando hay que decidir. Como el juez se usa "
            "para SELECCIONAR celula, manda el kappa (R75)"
        ),
    }

    if args.json:
        print(json.dumps(artefacto, ensure_ascii=False, indent=2))
        return 0

    print(f"=== A/B de los dos jueces · {n} tareas x {len(celdas)} celulas = {len(pares)} pares")
    print(f"  coinciden en la celula ganadora  {coinciden} de {n}  ({coinciden / n:.4f})")
    print(f"  kappa de Cohen                   {artefacto['kappa_de_cohen']:.4f}")
    print(f"  Pearson de las notas             {artefacto['pearson_de_las_notas']:.4f}")
    print()
    print("  ganadora mas frecuente por juez:")
    print(f"    retirado: {artefacto['ganadoras_por_juez']['retirado']}")
    print(f"    vigente:  {artefacto['ganadoras_por_juez']['vigente']}")
    print()
    print("  un kappa de 0,0149 sobre 140 decisiones es el acuerdo del azar.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
