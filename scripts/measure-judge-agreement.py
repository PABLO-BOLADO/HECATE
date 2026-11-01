"""Mide el acuerdo entre los cuatro jueces del repositorio.

# Por que hace falta

Elegir un juez sin saber si mide lo mismo que los otros es arbitrario. Si cuatro formas de puntuar
coinciden, cualquiera sirve y se elige el mas barato. Si no coinciden, **estan midiendo cosas
distintas** y ninguno es sustituto de otro, aunque cada uno tenga su propio `R²` bonito.

# Que se calcula

- **Kappa de Cohen por pares**, sobre las notas discretizadas en terciles. Kappa corrige el
  acuerdo por azar; sin esa correccion, dos jueces que dieran siempre `1,0` tendrian acuerdo
  perfecto y no significaria nada.
- **Alfa de Krippendorff** global, con metrica de intervalo. Alfa no exige que los dos jueces usen
  la misma escala ni el mismo numero de categorias, que es lo que hace falta aqui: Jaccard y coseno
  no viven en la misma escala.

# Como se leen

Kappa por debajo de 0,40 es acuerdo pobre; 0,40–0,60 moderado; 0,60–0,80 sustancial. El ticket 7
para si el **maximo** acuerdo esta por debajo de 0,40: eso querria decir que los cuatro jueces no
comparten criterio y ninguno sustituye a otro.

Uso:
    python scripts/measure-judge-agreement.py
"""

from __future__ import annotations

import itertools
import json
import statistics
from pathlib import Path

import numpy as np

from hecate.runtime.embedding_judge import EmbeddingJudge
from hecate.runtime.graded_judge import GradedJudge, graduar_banco
from hecate.runtime.multi_criteria_judge import MultiCriteriaJudge, Pesos

RAIZ = Path(__file__).resolve().parent.parent
TAREAS = RAIZ / "examples" / "judge-tasks.json"
PROBE = RAIZ / "examples" / "judge-probe.json"
SALIDA = RAIZ / "examples" / "judge-agreement.json"

TERCILES = 3


def discretizar(valores: list[float]) -> list[int]:
    """Convierte notas continuas en terciles.

    Kappa de Cohen exige categorias. Se corta por los cuantiles de la propia serie, no por umbrales
    fijos: un juez con escala comprimida (todos los valores entre 0,9 y 1,0) quedaria con una sola
    categoria con umbrales fijos, y kappa no estaria definido.
    """
    ordenados = sorted(valores)
    n = len(ordenados)
    if n < TERCILES:
        return [0] * n
    cortes = [ordenados[int(n * k / TERCILES)] for k in (1, 2)]
    salida = []
    for valor in valores:
        if valor < cortes[0]:
            salida.append(0)
        elif valor < cortes[1]:
            salida.append(1)
        else:
            salida.append(2)
    return salida


def kappa_cohen(x: list[int], y: list[int]) -> float:
    """Kappa de Cohen entre dos series de categorias del mismo tamaño."""
    if len(x) != len(y) or not x:
        return float("nan")
    categorias = sorted(set(x) | set(y))
    n = len(x)
    observado = sum(1 for a, b in zip(x, y, strict=True) if a == b) / n
    esperado = 0.0
    for categoria in categorias:
        px = sum(1 for a in x if a == categoria) / n
        py = sum(1 for b in y if b == categoria) / n
        esperado += px * py
    if esperado >= 1.0:
        # Todos los jueces usan una sola categoria: no hay acuerdo que medir, no un 1.0.
        return float("nan")
    return (observado - esperado) / (1.0 - esperado)


def alfa_krippendorff(matriz: np.ndarray) -> float:
    """Alfa de Krippendorff con metrica de intervalo, datos completos.

    `matriz` es `[jueces, muestras]`. Todas las muestras estan puntuadas por todos los jueces, que
    es el caso de este experimento: los cuatro jueces ven las mismas 560 respuestas.
    """
    jueces, muestras = matriz.shape
    # Do: discrepancia observada, promediada sobre las muestras.
    do = 0.0
    for muestra in range(muestras):
        columna = matriz[:, muestra]
        suma = 0.0
        for i, j in itertools.permutations(range(jueces), 2):
            suma += (columna[i] - columna[j]) ** 2
        do += suma / (jueces - 1)
    do /= muestras

    # De: discrepancia esperada si las notas se repartieran al azar entre las muestras.
    plano = matriz.ravel()
    total = plano.size
    de = 0.0
    for i, j in itertools.permutations(range(total), 2):
        de += (plano[i] - plano[j]) ** 2
    de /= total * (total - 1)

    if de == 0:
        return float("nan")
    return 1.0 - do / de


def main() -> int:
    """Ejecuta la medicion."""
    tareas = json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    muestras = json.loads(PROBE.read_text(encoding="utf-8"))["muestras"]
    por_id = {str(t["id"]): t for t in tareas}

    embedding = EmbeddingJudge()
    senal_emb = embedding.score_lote(
        [(str(m["respuesta"]), str(por_id[str(m["id"])]["referencia"])) for m in muestras]
    )
    graduado = GradedJudge(graduar_banco(tareas))
    senal_grad = [
        graduado.score(str(m["prompt"]), str(m["respuesta"]), str(m["id"])) for m in muestras
    ]
    longitudes = [float(m["longitud"]) for m in muestras]  # type: ignore[arg-type]
    multi = MultiCriteriaJudge(Pesos(1.0, 1.0, 1.0))
    senal_multi = multi.puntuar(senal_emb, senal_grad, longitudes)

    jueces: dict[str, list[float]] = {
        "MockEvaluator": [float(m["nota_juez_viejo"]) for m in muestras],  # type: ignore[arg-type]
        "ReferenceEvaluator": [
            float(m["nota_reference_evaluator"])  # type: ignore[arg-type]
            for m in muestras
            if m["nota_reference_evaluator"] is not None
        ],
        "EmbeddingJudge": senal_emb,
        "GradedJudge": senal_grad,
        "MultiCriteriaJudge": senal_multi,
    }
    print(f"muestras={len(muestras)}")
    for nombre, valores in jueces.items():
        print(f"juez_{nombre}_n={len(valores)}")

    # ReferenceEvaluator tiene `None` fuera del banco; aqui no hay ninguno, pero si lo hubiera el
    # resto de series tendria que recortarse igual. Se comprueba en vez de suponerlo.
    tamanos = {len(v) for v in jueces.values()}
    if len(tamanos) != 1:
        print("AVISO: los jueces no cubren las mismas muestras; el acuerdo no seria comparable")
        return 1

    discretizadas = {nombre: discretizar(valores) for nombre, valores in jueces.items()}

    print("pareja,kappa_cohen")
    parejas: list[dict[str, object]] = []
    for a, b in itertools.combinations(jueces, 2):
        k = kappa_cohen(discretizadas[a], discretizadas[b])
        print(f"  {a}|{b},{k:.4f}")
        parejas.append({"a": a, "b": b, "kappa": None if np.isnan(k) else round(k, 6)})

    validos = [p["kappa"] for p in parejas if p["kappa"] is not None]
    maximo = max(validos) if validos else float("nan")
    print(f"kappa_maximo={maximo:.4f}")

    matriz = np.array(list(jueces.values()), dtype=np.float64)
    alfa = alfa_krippendorff(matriz)
    print(f"alfa_krippendorff_intervalo={alfa:.4f}")

    # Alfa sobre los terciles. Es la version que hay que mirar: la metrica de intervalo trata un
    # salto de 0,5 como el mismo salto en todas las escalas, y aqui conviven un coseno, un Jaccard
    # y una cobertura de tokens. Un desacuerdo en la escala no es un desacuerdo en el criterio.
    matriz_terciles = np.array(list(discretizadas.values()), dtype=np.float64)
    alfa_terciles = alfa_krippendorff(matriz_terciles)
    print(f"alfa_krippendorff_terciles={alfa_terciles:.4f}")

    # Y sin el juez que el ADR 0033 declaro sesgado, para ver si el desacuerdo es suyo.
    sin_sesgado = {k: v for k, v in jueces.items() if k != "MockEvaluator"}
    alfa_sin = alfa_krippendorff(np.array(list(sin_sesgado.values()), dtype=np.float64))
    alfa_sin_terciles = alfa_krippendorff(
        np.array([discretizadas[k] for k in sin_sesgado], dtype=np.float64)
    )
    print(f"alfa_krippendorff_intervalo_sin_mock={alfa_sin:.4f}")
    print(f"alfa_krippendorff_terciles_sin_mock={alfa_sin_terciles:.4f}")

    SALIDA.write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-judge-agreement.py",
                "muestras": len(muestras),
                "jueces": list(jueces),
                "parejas": parejas,
                "kappa_maximo": None if np.isnan(maximo) else round(maximo, 6),
                "alfa_krippendorff": None if np.isnan(alfa) else round(alfa, 6),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"escrito {SALIDA}")
    print(
        f"media_notas_por_juez={statistics.fmean(statistics.fmean(v) for v in jueces.values()):.4f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
