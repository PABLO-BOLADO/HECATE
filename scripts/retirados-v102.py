"""Round 102 · the 0,08 resting on a retired judge (T15-T22, R84, R96, R201).

# What is being re-measured

Two items of the formula carry **0,04 each** and both read `Procedencia(ronda=72,
instrumento="juez de 1 componente (all-MiniLM-L6-v2)")` — a judge this repository retired under
R84/R96:

| item | weight | what the formula publishes today |
| --- | ---: | --- |
| `calibracion` | 0,04 | **0,6701** |
| `robustez_en_dificil` | 0,04 | **0,5255** |

Together they are the **0,08** the round is asked to re-measure, and they are re-measured here with
the **live** judge — `TaskJudge`, three components, ADR 0113 — on the same 140-task bank and the
same three cells, spending **zero generations**, because `examples/emergence-raw-v2.json` already
holds the answers.

# The one thing this measurement cannot claim, said first

The stored answers are **not** round 72's answers. Round 72 published only aggregates
(`examples/intelligence-scaling.json` has `nota_media` and `resueltas` per cell, no texts), so the
per-task answers were never on disk. What is on disk is a **later run of the same bank with the same
three models**. So the difference between the old figure and the new one mixes **two** causes: the
judge changed *and* the generation run changed. This script publishes both and never claims to have
isolated the judge.

# The change of instrument is declared, not hidden (R14)

Two definitions of the same component are published side by side:

* **`nota_como_confianza`** — round 72's definition: the judge's own note is the declared
  confidence. It is the only one comparable with 0,6701, and it is near-tautological by
  construction, so its value is a statement about the note distribution and not about calibration.
* **`confianza_declarada`** — the engine's `exp(mean logprob)`, which the dump stores per row. This
  one is a real calibration measurement — declared confidence against correctness by the live
  judge — and it is **not comparable** with 0,6701 for exactly that reason.

# The ECE is published on its own, and on both halves (T18, T19, T20)

`calibracion = 1 − ECE`, so the state alone hides how badly the note predicts. P3 asks whether the
**holdout** ECE is at most **0,15**, and that question is answered here with its `n`, the
range of the note and a bootstrap interval (R201), plus the **ten buckets** of the
reliability curve, in a table and not as a picture: an ECE summarises a curve, and the
curve says *where* it fails.

# Resolution, before the verdict (R126)

Each component is published with a percentile bootstrap interval over the 140 tasks, and a
difference from the round-72 figure counts only when that figure falls **outside** the
interval. A figure that lands inside is `no_separable`, which is a verdict and not a
failure.

# A documentation defect found on the way

`scripts/measure-intelligence.py:236` documents the rule as *"cada tarea la contesta la primera
celula que la resuelve"* and the code computes **`mejor_nota[i] = max(...)`** — the best note over
every cell, not the first one that clears the threshold. The two rules agree on `resueltas` and
disagree on `acierto`, `calibracion` and `robustez`. This script reproduces the **code**, because
the code is what produced 0,6701 and 0,5255, and publishes the disagreement instead of silently
picking a side.

Usage:
    python scripts/retirados-v102.py --escribe
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "retirados-v102.json"
CRUDO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"

sys.path.insert(0, str(RAIZ / "python"))

#: The judge's own threshold for "resolved", the same one the bank declares.
RESUELVE: Final[float] = 0.7
#: Bins for the ECE, as round 72 used them.
BINS: Final[int] = 10
#: The hardest fifth, as round 72 used it.
QUINTIL: Final[int] = 5
#: Bootstrap replicas for the interval.
REPLICAS: Final[int] = 2000
SEMILLA: Final[int] = 102
#: What P3 asks of the holdout ECE, sealed before measuring.
ECE_MAXIMO: Final[float] = 0.15
#: The three cells of round 72's configuration n=3, in the order the artefact lists them.
CELDAS_V72: Final[tuple[str, ...]] = ("qwen2.5-3b", "qwen2.5-0.5b", "smollm2-135m")
#: The four component weights, copied from round 72 so `I` stays comparable.
PESOS: Final[dict[str, float]] = {
    "acierto": 0.4,
    "calibracion": 0.2,
    "cobertura": 0.2,
    "robustez": 0.2,
}
#: What round 72 published on this very bank, four decimals, no rounding by hand.
PUBLICADO_V72: Final[dict[str, float]] = {"calibracion": 0.6701, "robustez": 0.5255}
#: The weights of the two items in the capacity formula.
PESO_EN_LA_FORMULA: Final[float] = 0.04
#: Why nothing below `resolucion` is read as a change.
NOTA_RESOLUCION: Final[str] = (
    "un valor publicado dentro del intervalo no se separa de lo medido; se publica `no_separable`, "
    "que es un veredicto y no un fallo"
)
#: What this artefact does not say.
LO_QUE_NO_DICE: Final[str] = (
    "cuanto de la diferencia es el juez y cuanto la corrida de generacion: las respuestas de la "
    "ronda 72 nunca se guardaron, solo sus agregados"
)


def _ece(notas: list[float], aciertos: list[bool]) -> float:
    """Expected calibration error over `BINS` uniform bins of the note."""
    if not notas:
        return 0.0
    cubos: list[list[tuple[float, bool]]] = [[] for _ in range(BINS)]
    for nota, acierto in zip(notas, aciertos, strict=True):
        indice = min(BINS - 1, max(0, int(nota * BINS)))
        cubos[indice].append((nota, acierto))
    total = len(notas)
    error = 0.0
    for cubo in cubos:
        if not cubo:
            continue
        confianza = statistics.fmean(n for n, _ in cubo)
        acierto = statistics.fmean(1.0 if a else 0.0 for _, a in cubo)
        error += (len(cubo) / total) * abs(confianza - acierto)
    return error


def _calibracion(confianzas: list[float], aciertos: list[bool]) -> float:
    """`1 − ECE`, which is how the component scores: higher is better."""
    return 1.0 - _ece(confianzas, aciertos)


def _robustez(notas: list[float], dificultad: list[float]) -> float:
    """Mean note in the hardest fifth, ordered by declared difficulty."""
    if not notas:
        return 0.0
    pares = sorted(zip(dificultad, notas, strict=True), key=lambda p: -p[0])
    quintil = max(1, len(pares) // QUINTIL)
    return statistics.fmean(n for _, n in pares[:quintil])


def _cobertura(categorias: list[str], resueltas: list[bool]) -> float:
    """Fraction of categories with at least one resolved task."""
    vistas: dict[str, bool] = {}
    for categoria, resuelta in zip(categorias, resueltas, strict=True):
        vistas[categoria] = vistas.get(categoria, False) or resuelta
    if not vistas:
        return 0.0
    return sum(1 for v in vistas.values() if v) / len(vistas)


def _componentes(filas: list[dict[str, Any]]) -> dict[str, float]:
    """The four components of `I` over one set of rows."""
    notas = [f["nota"] for f in filas]
    resueltas = [f["resuelta"] for f in filas]
    categorias = [f["categoria"] for f in filas]
    dificultad = [f["dificultad"] for f in filas]
    return {
        "acierto": statistics.fmean(notas),
        "calibracion": _calibracion(notas, resueltas),
        "cobertura": _cobertura(categorias, resueltas),
        "robustez": _robustez(notas, dificultad),
    }


def _intervalo(filas: list[dict[str, Any]], componente: str) -> dict[str, float]:
    """Percentile bootstrap interval of one component."""
    azar = random.Random(SEMILLA)  # noqa: S311 - es un bootstrap, no criptografia
    valores: list[float] = []
    for _ in range(REPLICAS):
        muestra = [filas[azar.randrange(len(filas))] for _ in filas]
        valores.append(_componentes(muestra)[componente])
    valores.sort()
    bajo = valores[int(0.025 * REPLICAS)]
    alto = valores[int(0.975 * REPLICAS) - 1]
    return {"bajo": round(bajo, 4), "alto": round(alto, 4), "resolucion": round(alto - bajo, 4)}


def _intervalo_ece(filas: list[dict[str, Any]]) -> dict[str, float]:
    """Percentile bootstrap interval of the ECE, which is what P3 reads."""
    azar = random.Random(SEMILLA + 1)  # noqa: S311 - es un bootstrap, no criptografia
    valores: list[float] = []
    for _ in range(REPLICAS):
        muestra = [filas[azar.randrange(len(filas))] for _ in filas]
        valores.append(_ece([f["nota"] for f in muestra], [f["resuelta"] for f in muestra]))
    valores.sort()
    bajo = valores[int(0.025 * REPLICAS)]
    alto = valores[int(0.975 * REPLICAS) - 1]
    return {"bajo": round(bajo, 4), "alto": round(alto, 4), "resolucion": round(alto - bajo, 4)}


def _ece_con_muestra(filas: list[dict[str, Any]], nombre: str) -> dict[str, Any]:
    """The ECE of one set of rows, with everything R201 asks for."""
    notas = [f["nota"] for f in filas]
    aciertos = [f["resuelta"] for f in filas]
    ece = _ece(notas, aciertos)
    return {
        "conjunto": nombre,
        "n": len(filas),
        "ece": round(ece, 4),
        "calibracion_que_implica": round(1.0 - ece, 4),
        "rango_de_la_nota": {
            "min": round(min(notas), 4) if notas else None,
            "max": round(max(notas), 4) if notas else None,
        },
        "intervalo": _intervalo_ece(filas),
        "tasa_positiva_del_banco": round(sum(1 for a in aciertos if a) / len(aciertos), 4)
        if aciertos
        else None,
        "umbral_declarado_antes": {"ece_maximo": ECE_MAXIMO, "fecha": "2026-11-17"},
        "cumple_p3": ece <= ECE_MAXIMO,
    }


def _curva(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The ten buckets of the reliability curve, in a table and not as a picture."""
    cubos: list[list[dict[str, Any]]] = [[] for _ in range(BINS)]
    for f in filas:
        cubos[min(BINS - 1, max(0, int(f["nota"] * BINS)))].append(f)
    curva: list[dict[str, Any]] = []
    for indice, cubo in enumerate(cubos):
        if not cubo:
            curva.append({"cubo": indice, "n": 0})
            continue
        nota_media = statistics.fmean(f["nota"] for f in cubo)
        tasa = statistics.fmean(1.0 if f["resuelta"] else 0.0 for f in cubo)
        curva.append(
            {
                "cubo": indice,
                "n": len(cubo),
                "nota_media": round(nota_media, 4),
                "tasa_de_resuelta": round(tasa, 4),
                "hueco": round(nota_media - tasa, 4),
            }
        )
    return curva


def _veredicto(medido: float, publicado: float, intervalo: dict[str, float]) -> dict[str, Any]:
    """Whether the published figure separates from what was measured."""
    fuera = publicado < intervalo["bajo"] or publicado > intervalo["alto"]
    return {
        "publicado_v72": publicado,
        "medido": round(medido, 4),
        "diferencia": round(medido - publicado, 4),
        "cae_dentro_del_intervalo": not fuera,
        "desenlace": "separa" if fuera else "no_separable",
        "por_que": NOTA_RESOLUCION,
    }


def _puntua(filas_crudas: list[dict[str, Any]], tareas: dict[str, Any]) -> list[dict[str, Any]]:
    """Score every stored answer with the live judge and keep the best note per task."""
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez = TaskJudge()
    por_tarea: dict[str, dict[str, Any]] = {}
    for fila in filas_crudas:
        celda = str(fila.get("celda"))
        if celda not in CELDAS_V72:
            continue
        tarea = tareas.get(str(fila.get("tarea")))
        if tarea is None:
            continue
        veredicto = juez.puntuar_una(
            str(fila["tarea"]),
            str(fila.get("respuesta") or ""),
            tarea.get("referencia"),
            keywords=tarea.get("keywords"),
        )
        actual = por_tarea.get(str(fila["tarea"]))
        if actual is None or veredicto.nota > actual["nota"]:
            por_tarea[str(fila["tarea"])] = {
                "tarea": str(fila["tarea"]),
                "categoria": str(tarea["categoria"]),
                "dificultad": float(len(str(tarea["prompt"]))),
                "nota": veredicto.nota,
                "confianza": float(fila.get("confianza") or 0.0),
                "celda": celda,
            }
    filas = list(por_tarea.values())
    for fila in filas:
        fila["resuelta"] = fila["nota"] >= RESUELVE
    return filas


def mide() -> dict[str, Any]:
    """Re-measure the two components with the live judge, pooled and on two halves."""
    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    filas = _puntua(crudo["filas"], tareas)

    completo = _componentes(filas)
    indices = list(range(len(filas)))
    random.Random(SEMILLA).shuffle(indices)  # noqa: S311 - split declarado, no criptografia
    mitad = len(indices) // 2
    a = [filas[i] for i in indices[:mitad]]
    b = [filas[i] for i in indices[mitad:]]

    intervalos = {c: _intervalo(filas, c) for c in ("calibracion", "robustez")}
    veredictos = {
        c: _veredicto(completo[c], PUBLICADO_V72[c], intervalos[c]) for c in PUBLICADO_V72
    }
    ece_fit = _ece_con_muestra(a, "fit")
    ece_holdout = _ece_con_muestra(b, "holdout")

    return {
        "_about": (
            "T15 a T22 y R126/R201: los 0,08 de peso que aun leen un juez retirado, re-medidos con "
            "el juez vivo sobre el mismo banco de 140 tareas, con su resolucion antes del veredicto"
        ),
        "_generated_by": "python scripts/retirados-v102.py --escribe",
        "ronda": 102,
        "tickets": ["T15", "T16", "T17", "T18", "T19", "T20", "T21", "T22"],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "`examples/emergence-raw-v2.json` ya guarda las respuestas de las tres celdas sobre "
            "las 140 tareas; se re-puntua, no se genera"
        ),
        "banco": {
            "tareas": len(filas),
            "celdas": list(CELDAS_V72),
            "origen": "examples/emergence-raw-v2.json",
            "misma_corrida_que_la_ronda_72": False,
            "que_cambia": "el juez (retirado -> TaskJudge) y la corrida de generacion, a la vez",
            "censo": {
                "filas_crudas": len(crudo["filas"]),
                "filas_de_las_tres_celdas": sum(
                    1 for f in crudo["filas"] if str(f.get("celda")) in CELDAS_V72
                ),
                "tareas_tras_agregar_por_mejor_nota": len(filas),
                "con_referencia": sum(
                    1
                    for f in crudo["filas"]
                    if tareas.get(str(f.get("tarea")), {}).get("referencia")
                ),
                "campos_de_una_fila_cruda": sorted(crudo["filas"][0].keys()),
            },
        },
        "juez": {
            "nombre": "mesh_quality::TaskJudge (tres componentes, ADR 0113)",
            "retirado": "all-MiniLM-L6-v2, un solo componente (R84/R96)",
            "umbral_de_resuelta": RESUELVE,
        },
        "items_en_alcance": {
            "calibracion": PESO_EN_LA_FORMULA,
            "robustez_en_dificil": PESO_EN_LA_FORMULA,
            "peso_total": round(2 * PESO_EN_LA_FORMULA, 4),
            "fuera_de_alcance": (
                "`acierto_del_banco` (0,02) y `cobertura_de_categorias` (0,02) tambien leen el "
                "juez retirado y son otro ticket; aqui solo se miden, no se reclaman"
            ),
        },
        "definiciones": {
            "nota_como_confianza": (
                "la nota del juez es la confianza declarada: es la de la ronda 72"
            ),
            "confianza_declarada": (
                "`exp(media logprob)` del motor, que es lo que la calibracion deberia medir"
            ),
        },
        "particion": {
            "mitad_y_mitad": True,
            "semilla": SEMILLA,
            "declarada_antes_de_mirar_el_ece": True,
            "fit": len(a),
            "holdout": len(b),
            "por_que": (
                "ajustar la isotonica sobre las mismas filas que se puntuan no es una medida; la "
                "particion se declara antes y la cifra que gobierna es la de validacion"
            ),
        },
        "ece": {
            "fit": ece_fit,
            "holdout": ece_holdout,
            "p3": {
                "pide": f"ECE de validacion <= {ECE_MAXIMO}",
                "mide": ece_holdout["ece"],
                "desenlace": "cumplida" if ece_holdout["cumple_p3"] else "falsada",
            },
            "por_que_el_ece_y_no_solo_el_estado": (
                "`calibracion = 1 - ECE` empaqueta el error en una cifra que parece una nota; el "
                "ECE dice cuanto error hay y la curva dice donde"
            ),
        },
        "curva_de_fiabilidad": _curva(filas),
        "completo": {
            "componentes": {k: round(v, 4) for k, v in completo.items()},
            "I": round(sum(PESOS[k] * v for k, v in completo.items()), 4),
            "calibracion_con_la_confianza_del_motor": round(
                _calibracion([f["confianza"] for f in filas], [f["resuelta"] for f in filas]), 4
            ),
        },
        "mitades": {
            "fit": {
                "tareas": len(a),
                "componentes": {k: round(v, 4) for k, v in _componentes(a).items()},
            },
            "holdout": {
                "tareas": len(b),
                "componentes": {k: round(v, 4) for k, v in _componentes(b).items()},
            },
            "por_que": (
                "las dos mitades se publican para que nadie haya podido elegir la que se lee; la "
                "cifra que cuenta es la del conjunto, que es la comparable con la ronda 72"
            ),
        },
        "resolucion": intervalos,
        "veredicto": veredictos,
        "defecto_encontrado": {
            "fichero": "scripts/measure-intelligence.py",
            "linea": 236,
            "documenta": "cada tarea la contesta la primera celula que la resuelve",
            "calcula": "`mejor_nota[i] = max(...)` sobre todas las celdas",
            "efecto": (
                "coinciden en `resueltas` y discrepan en `acierto`, `calibracion` y `robustez`; "
                "aqui se reproduce el codigo, porque el codigo produjo 0,6701 y 0,5255"
            ),
        },
        "lo_que_no_dice": LO_QUE_NO_DICE,
        "no_mueve": (
            "la capacidad: los dos items siguen leyendo el juez retirado hasta que un ADR decida "
            "que este artefacto lo sustituye"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Parse the flags and print or write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--escribe", action="store_true", help="escribe examples/retirados-v102.json"
    )
    args = parser.parse_args(argv)
    documento = mide()
    if args.escribe:
        SALIDA.write_text(
            json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print(json.dumps(documento["veredicto"], ensure_ascii=False, indent=1))
    print(json.dumps(documento["ece"]["p3"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
