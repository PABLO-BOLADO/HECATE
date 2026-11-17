"""Round 101 · the mean log-probability as a measure of confidence (T35-T43, R159, R194, R197).

# The question, and why it is the only one left that can pay R38

The formula carries **`calibracion`** (weight 0,04, margin **1,3196**) and **`robustez_en_dificil`**
(weight 0,04, margin 1,8980), and both read a **retired judge**: `Procedencia(ronda=72,
instrumento="juez de 1 componente")`. Re-scoring the stored answers with the live judge costs **zero
generations**, and `examples/emergence-raw-v2.json` already holds 840 rows with their
`confianza` — which `scripts/measure-emergence.py` produced as `exp(mean logprob)` from
`llama-server` with `logprobs: true`.

So the question is measurable **today, without spending a token**: does that confidence separate the
answers the judge calls resolved from the ones it calls unresolved?

# Why the AUC and not a threshold

The AUC is invariant under monotone transformations, so it answers "does the ordering carry
information" without choosing a cut. Choosing the cut after seeing the numbers is the defect the
round-99 closure already paid for. The risk-coverage curve then publishes **what a threshold would
buy**, so the answer is readable without pretending the threshold was chosen in advance.

# What the artefact has to publish, and what it must not

* `auc` with its **bootstrap interval** — a number without a band is a number that cannot be
  compared with next round's.
* The **three** candidate confidences the audit asked to discard or keep, measured side by side:
  mean log-probability, the judge's own note, and the task length. **The length is in the table on
  purpose**: `MockEvaluator` was 0,9076 `R²` on length, and a confidence that is really length would
  reproduce that defect under a new name.
* `generaciones: 0`, and the reason.

Usage:
    python scripts/logprob-v101.py --escribe
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "logprob-v101.json"
CRUDO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"

sys.path.insert(0, str(RAIZ / "python"))

#: The judge's own threshold for "resolved", the same one the emergence artefact declares.
RESUELVE: Final[float] = 0.7
#: P4's threshold, sealed before measuring.
AUC_MINIMO: Final[float] = 0.65
#: The limit of the measurement, stated in the artefact itself.
LO_QUE_NO_DICE: Final[str] = (
    "el coste de pedir `n_probs` en el camino de la peticion. El motor ya lo devuelve cuando se "
    "le pide; cablearlo en el contrato es la ronda 102 (ADR 0259)"
)

#: Why the two discarded candidates are named at all.
DESCARTE_LONGITUD: Final[str] = (
    "AUC {}: si fuera alto, la confianza seria longitud disfrazada y el defecto del "
    "`MockEvaluator` volveria con otro nombre"
)
DESCARTE_NOTA: Final[str] = (
    "AUC {}: la nota no puede predecir `resuelta` porque `resuelta` ES la nota por encima del "
    "umbral; un AUC alto aqui es tautologia y se publica para que se vea que es tautologia"
)

#: Why length is in the table at all.
NOTA_LONGITUD: Final[str] = (
    "la longitud esta en la tabla a proposito: `MockEvaluator` era 0,9076 de R2 sobre la "
    "longitud, y una confianza que en realidad fuese longitud repetiria ese defecto con otro "
    "nombre"
)

#: The six cells the dump was built from.
MODELOS: Final[str] = (
    "llama-3.2-3b, qwen2.5-3b, qwen2.5-coder-1.5b, qwen2.5-0.5b, qwen2.5-coder-0.5b, smollm2-360m"
)
#: Bootstrap replicas for the interval.
REPLICAS: Final[int] = 2000
SEMILLA: Final[int] = 101


def _auc(positivos: list[float], negativos: list[float]) -> float | None:
    """Area under the ROC curve by the Mann-Whitney statistic, with ties counted half.

    It is computed by ranks and not by trapezoids: with 840 rows and many tied confidences, a
    trapezoidal AUC depends on how the ties are ordered, and that is an artefact of the sort.
    """
    if not positivos or not negativos:
        return None
    ganado = 0.0
    for p in positivos:
        for n in negativos:
            if p > n:
                ganado += 1.0
            elif p == n:
                ganado += 0.5
    return ganado / (len(positivos) * len(negativos))


def _auc_por_rangos(valores: list[float], etiquetas: list[bool]) -> float | None:
    """The same statistic in O(n log n), for the bootstrap."""
    parejas = sorted(zip(valores, etiquetas, strict=True))
    n = len(parejas)
    rango = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and parejas[j + 1][0] == parejas[i][0]:
            j += 1
        medio = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            rango[k] = medio
        i = j + 1
    positivos = [rango[k] for k in range(n) if parejas[k][1]]
    n_pos = len(positivos)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    suma = sum(positivos)
    return (suma - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def _bootstrap(valores: list[float], etiquetas: list[bool]) -> dict[str, Any]:
    """The interval, resampling rows with replacement."""
    generador = random.Random(SEMILLA)  # noqa: S311 - control reproducible, no criptografia
    n = len(valores)
    muestras: list[float] = []
    for _ in range(REPLICAS):
        indices = [generador.randrange(n) for _ in range(n)]
        v = [valores[i] for i in indices]
        e = [etiquetas[i] for i in indices]
        a = _auc_por_rangos(v, e)
        if a is not None:
            muestras.append(a)
    if not muestras:
        return {"replicas": 0, "por_que_no": "ninguna remuestra tuvo las dos clases"}
    muestras.sort()
    return {
        "replicas": len(muestras),
        "ic95_bajo": round(muestras[int(0.025 * len(muestras))], 4),
        "ic95_alto": round(muestras[int(0.975 * len(muestras)) - 1], 4),
        "metodo": "bootstrap por filas, 2 000 remuestras, semilla 101",
    }


def _curva_riesgo_cobertura(valores: list[float], aciertos: list[bool]) -> list[dict[str, Any]]:
    """What a threshold buys: keep the most confident fraction and measure accuracy there."""
    orden = sorted(range(len(valores)), key=lambda i: -valores[i])
    curva: list[dict[str, Any]] = []
    for cobertura in (0.10, 0.20, 0.30, 0.50, 0.70, 1.00):
        cuantas = max(1, round(cobertura * len(orden)))
        elegidas = orden[:cuantas]
        acierto = sum(1 for i in elegidas if aciertos[i]) / cuantas
        curva.append(
            {
                "cobertura": cobertura,
                "filas": cuantas,
                "confianza_minima": round(valores[elegidas[-1]], 6),
                "acierto": round(acierto, 4),
            }
        )
    return curva


def mide() -> int:
    """Score the 840 stored rows, build the three candidates, and measure the AUC."""
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    juez = TaskJudge()

    filas: list[dict[str, Any]] = []
    sin_referencia = 0
    for fila in crudo["filas"]:
        tarea = tareas.get(str(fila.get("tarea")))
        if tarea is None:
            continue
        veredicto = juez.puntuar_una(
            str(fila["tarea"]),
            str(fila.get("respuesta") or ""),
            tarea.get("referencia"),
            keywords=tarea.get("keywords"),
        )
        if tarea.get("referencia") is None:
            sin_referencia += 1
        filas.append(
            {
                "confianza": float(fila.get("confianza") or 0.0),
                "nota": veredicto.nota,
                "longitud": len(str(fila.get("respuesta") or "")),
                "resuelta": veredicto.nota >= RESUELVE,
                "error": str(fila.get("error") or ""),
            }
        )

    utiles = [f for f in filas if not f["error"] and f["confianza"] > 0.0]
    candidatos = {
        "logprob_media": [f["confianza"] for f in utiles],
        "nota_del_juez": [f["nota"] for f in utiles],
        "longitud": [float(f["longitud"]) for f in utiles],
    }
    etiquetas = [f["resuelta"] for f in utiles]
    aciertos = list(etiquetas)

    medidas: dict[str, Any] = {}
    for nombre, valores in candidatos.items():
        auc = _auc_por_rangos(valores, etiquetas)
        medidas[nombre] = {
            "auc": None if auc is None else round(auc, 4),
            "intervalo": _bootstrap(valores, etiquetas) if auc is not None else None,
            "nota": NOTA_LONGITUD if nombre == "longitud" else None,
        }

    auc_logprob = medidas["logprob_media"]["auc"]
    cumple = auc_logprob is not None and auc_logprob >= AUC_MINIMO
    documento = {
        "_about": (
            "R159 y R197: la log-probabilidad media como medida de confianza, medida sobre las 840 "
            "filas que ya existen. AUC contra `resuelta`, con su intervalo, y cero generaciones"
        ),
        "_generated_by": "python scripts/logprob-v101.py --escribe",
        "ronda": 101,
        "tickets": ["T35", "T36", "T37", "T38", "T39", "T40", "T41", "T42", "T43"],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "`examples/emergence-raw-v2.json` guarda 840 respuestas con su `confianza`, que es "
            "`exp(media logprob)` del motor con `logprobs: true`: el volcado ya lleva la senal"
        ),
        "origen": "examples/emergence-raw-v2.json (840 filas, 6 celulas x 140 tareas)",
        "backend": "llama-server 0.7.0-dev con logprobs: true, top_logprobs: 1",
        "modelo": MODELOS,
        "juez": "mesh_quality::TaskJudge (tres componentes, ADR 0113)",
        "umbral_de_resuelta": RESUELVE,
        "filas_totales": len(filas),
        "filas_utiles": len(utiles),
        "filas_con_error": sum(1 for f in filas if f["error"]),
        "filas_sin_referencia": sin_referencia,
        "resueltas": sum(1 for f in utiles if f["resuelta"]),
        "tasa_de_resueltas": round(
            sum(1 for f in utiles if f["resuelta"]) / max(1, len(utiles)), 4
        ),
        "candidatos": medidas,
        "auc_de_la_logprobabilidad": auc_logprob,
        "umbral_de_p4": AUC_MINIMO,
        "p4_cumple": cumple,
        "curva_riesgo_cobertura": _curva_riesgo_cobertura(candidatos["logprob_media"], aciertos),
        "los_dos_candidatos_descartados": {
            "longitud": DESCARTE_LONGITUD.format(medidas["longitud"]["auc"]),
            "nota_del_juez": DESCARTE_NOTA.format(medidas["nota_del_juez"]["auc"]),
        },
        "lo_que_esto_no_dice": LO_QUE_NO_DICE,
    }
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    print(
        f"  . {len(utiles)} filas utiles de {len(filas)} · resueltas "
        f"{documento['resueltas']} ({documento['tasa_de_resueltas']})"
    )
    for nombre, fila in medidas.items():
        icono = (
            ""
            if fila["intervalo"] is None
            else f" IC95 [{fila['intervalo']['ic95_bajo']}, {fila['intervalo']['ic95_alto']}]"
        )
        print(f"  . AUC {nombre:<16} {fila['auc']}{icono}")
    print(f"  . P4 (AUC >= {AUC_MINIMO}): {'CUMPLE' if cumple else 'FALSADA'}")
    for punto in documento["curva_riesgo_cobertura"]:
        print(
            f"    cobertura {punto['cobertura']:.0%}: {punto['filas']} filas, "
            f"acierto {punto['acierto']}"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Measure and write."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true")
    parser.parse_args(argv)
    return mide()


if __name__ == "__main__":
    sys.exit(main())
