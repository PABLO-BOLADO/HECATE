"""Mide el `GradedJudge` contra el resto de jueces y comprueba si el banco es graduable.

# Las dos preguntas

1. **¿El banco se puede graduar?** El ticket 5 pide 3–5 componentes por referencia. Si la
   referencia es «4», no se puede. Se cuenta.
2. **¿El juez graduado aporta algo?** Se mide su ``R²`` de longitud, su acuerdo con los otros
   jueces, y una prueba de relleno que el informe necesita: añadir paja a la respuesta.

Uso:
    python scripts/measure-judge-graded.py
"""

from __future__ import annotations

import json
import statistics
from collections import Counter
from pathlib import Path

from hecate.runtime.graded_judge import GradedJudge, graduar_banco

RAIZ = Path(__file__).resolve().parent.parent
TAREAS = RAIZ / "examples" / "judge-tasks.json"
PROBE = RAIZ / "examples" / "judge-probe.json"
SALIDA = RAIZ / "examples" / "judge-references-graded.json"


def pearson(x: list[float], y: list[float]) -> float:
    """Correlacion de Pearson."""
    mx = statistics.fmean(x)
    my = statistics.fmean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    if sx == 0 or sy == 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True)) / (sx * sy)


def rangos(valores: list[float]) -> list[float]:
    """Rangos con empates promediados."""
    orden = sorted(range(len(valores)), key=lambda i: valores[i])
    salida = [0.0] * len(valores)
    i = 0
    while i < len(orden):
        j = i
        while j + 1 < len(orden) and valores[orden[j + 1]] == valores[orden[i]]:
            j += 1
        promedio = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            salida[orden[k]] = promedio
        i = j + 1
    return salida


def spearman(x: list[float], y: list[float]) -> float:
    """Correlacion de Spearman."""
    return pearson(rangos(x), rangos(y))


def main() -> int:
    """Ejecuta la medicion."""
    tareas = json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    muestras = json.loads(PROBE.read_text(encoding="utf-8"))["muestras"]

    graduadas = graduar_banco(tareas)
    conteo = Counter(len(g.componentes) for g in graduadas.values())
    print(f"tareas={len(graduadas)}")
    print(f"componentes_min={min(conteo)}")
    print(f"componentes_max={max(conteo)}")
    print(f"componentes_histograma={dict(sorted(conteo.items()))}")
    print(f"tareas_graduables_3a5={sum(1 for g in graduadas.values() if g.descomponible)}")

    juez = GradedJudge(graduadas)
    notas = [juez.score(str(m["prompt"]), str(m["respuesta"]), str(m["id"])) for m in muestras]
    longitudes = [float(m["longitud"]) for m in muestras]  # type: ignore[arg-type]
    viejo = [float(m["nota_juez_viejo"]) for m in muestras]  # type: ignore[arg-type]
    ref = [m["nota_reference_evaluator"] for m in muestras]

    r = pearson(longitudes, notas)
    print(f"graded_r2_longitud={r * r:.4f}")
    print(f"graded_pearson_longitud={r:.4f}")
    print(f"graded_spearman_vs_viejo={spearman(notas, viejo):.4f}")

    pares = [(float(a), b) for a, b in zip(ref, notas, strict=True) if a is not None]
    print(
        f"graded_spearman_vs_reference={spearman([b for _, b in pares], [a for a, _ in pares]):.4f}"
    )

    por_tarea: dict[str, dict[str, float]] = {}
    for muestra, nota in zip(muestras, notas, strict=True):
        por_tarea.setdefault(str(muestra["id"]), {})[str(muestra["variante"])] = nota
    gana_loro = sum(
        1 for v in por_tarea.values() if v.get("loro", 0) > v.get("referencia", 0)
    )
    print(f"loro_gana={gana_loro}")
    for clave in ("referencia", "loro", "rellena", "vacia"):
        print(f"nota_media_{clave}={statistics.fmean(v[clave] for v in por_tarea.values()):.4f}")

    # La prueba que el informe necesita: un juez de cobertura es ciego a lo que sobra.
    respuesta_correcta = "Paris"
    referencia_paris = "Paris"
    graduada = graduar_banco([{"id": "x", "referencia": referencia_paris}])["x"]
    solo = GradedJudge({"x": graduada})
    con_paja = "Paris " + "y ademas conviene senalar que " * 50
    print(f"prueba_precision_sin_paja={solo.score('', respuesta_correcta, 'x'):.4f}")
    print(f"prueba_precision_con_paja={solo.score('', con_paja, 'x'):.4f}")

    SALIDA.write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-judge-graded.py",
                "graduables_3_a_5": sum(1 for g in graduadas.values() if g.descomponible),
                "total": len(graduadas),
                "referencias": {
                    identificador: [
                        {"texto": c.texto, "peso": round(c.peso, 6), "tokens": list(c.tokens)}
                        for c in graduada.componentes
                    ]
                    for identificador, graduada in graduadas.items()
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


if __name__ == "__main__":
    raise SystemExit(main())
