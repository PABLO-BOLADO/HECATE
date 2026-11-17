"""Package 5 of prompt 101-bis: is the engine's log-probability worth a `confianza` field.

The node's Rust adapter for `llama.cpp` never asks the engine for the probability of what it
writes, so outside the bank the confidence of an answer is the constant
`CONFIANZA_DESCONOCIDA = 0.5`. Adding `confianza` to the contract before the engine declares a
probability would transport that constant under a field name.

This script answers the prior question **without generating a token**: on the 840 answers that
exist since round 79 (`examples/emergence-raw-v2.json`), does the mean log-probability separate the
answers the judge calls resolved from the ones it does not?

Where the log-probability comes from. The dump was produced by `scripts/measure-emergence.py`,
which asked `llama-server` for `logprobs: true, top_logprobs: 1` on `/v1/chat/completions` and
stored `confianza = exp(mean(logprob of each generated token))`. So, per row:

    logprob_media = ln(confianza)          # mean log-probability per generated token
    confianza     = exp(logprob_media)     # geometric mean of the token probabilities

`logprob_min` is **not** in the dump —only the mean was kept— and recovering it needs the per-token
values, that is, generations. It is published as `medido: false` with its command (R15).

`resuelta` is the verdict of `hecate.runtime.task_judge.TaskJudge` (`nota >= umbral`), the same
judge and threshold round 92 used on this bank.

The threshold of the prediction (AUC >= 0.65) and the three-way verdict below were written before
this script computed anything; `REGLA_DEL_VEREDICTO` is that text.

Usage:
    python scripts/bis-logprob-v101bis.py --mide
    python scripts/bis-logprob-v101bis.py --verifica
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "bis-logprob-v101bis.json"
VOLCADO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"

sys.path.insert(0, str(RAIZ / "python"))

UMBRAL_AUC: Final[float] = 0.65
REMUESTREOS: Final[int] = 2000
SEMILLA: Final[int] = 101

REGLA_DEL_VEREDICTO: Final[dict[str, str]] = {
    "no_sirve": "pooled AUC < 0.65: P6 is falsified and round 102 changes mechanism",
    "artefacto": (
        "pooled AUC >= 0.65 but the mean AUC **within** a cell is < 0.55: the pooled figure "
        "separates big models from small ones, not good answers from bad ones"
    ),
    "fragil": (
        "pooled AUC >= 0.65 but the lower end of its 95 % interval is < 0.65, or the mean AUC "
        "within a cell is < 0.65"
    ),
    "efecto_real": (
        "pooled AUC >= 0.65, the lower end of its 95 % interval >= 0.65, and the mean AUC within "
        "a cell >= 0.65"
    ),
}


def auc(valores: list[float], positivos: list[bool]) -> float | None:
    """Area under the ROC curve: P(score of a resolved > score of an unresolved), ties as 1/2.

    Computed from mid-ranks (Mann-Whitney). `None` when one of the two classes is empty: there
    is no order to measure.
    """
    n_pos = sum(positivos)
    n_neg = len(positivos) - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    orden = sorted(range(len(valores)), key=valores.__getitem__)
    rangos = [0.0] * len(valores)
    i = 0
    while i < len(orden):
        j = i
        while j + 1 < len(orden) and valores[orden[j + 1]] == valores[orden[i]]:
            j += 1
        medio = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            rangos[orden[k]] = medio
        i = j + 1
    suma = sum(r for r, p in zip(rangos, positivos, strict=True) if p)
    return (suma - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def intervalo(valores: list[float], positivos: list[bool]) -> tuple[float, float]:
    """95 % percentile bootstrap of the AUC, resampling rows with a fixed seed."""
    azar = random.Random(SEMILLA)  # noqa: S311
    n = len(valores)
    muestras: list[float] = []
    while len(muestras) < REMUESTREOS:
        indices = [azar.randrange(n) for _ in range(n)]
        valor = auc([valores[i] for i in indices], [positivos[i] for i in indices])
        if valor is not None:
            muestras.append(valor)
    muestras.sort()
    return muestras[int(0.025 * REMUESTREOS)], muestras[int(0.975 * REMUESTREOS) - 1]


def curva(confianzas: list[float], positivos: list[bool]) -> list[dict[str, float]]:
    """Risk-coverage: answer only above a confidence threshold, and count what is wrong.

    One point per decile of the confidence. `cobertura` is the fraction of answers kept and
    `riesgo` the fraction of the kept ones that the judge does not call resolved.
    """
    ordenadas = sorted(confianzas)
    puntos: list[dict[str, float]] = []
    for decil in range(10):
        umbral = ordenadas[int(decil / 10 * len(ordenadas))]
        dentro = [p for c, p in zip(confianzas, positivos, strict=True) if c >= umbral]
        puntos.append(
            {
                "umbral_de_confianza": round(umbral, 6),
                "cobertura": round(len(dentro) / len(confianzas), 4),
                "riesgo": round(1.0 - sum(dentro) / len(dentro), 4),
                "respuestas": len(dentro),
            }
        )
    return puntos


def filas_puntuadas() -> list[dict[str, Any]]:
    """The 840 rows with their mean log-probability and the judge's verdict."""
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    volcado = json.loads(VOLCADO.read_text(encoding="utf-8"))
    juez = TaskJudge()
    filas: list[dict[str, Any]] = []
    for fila in volcado["filas"]:
        tarea = tareas[fila["tarea"]]
        veredicto = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=str(fila["respuesta"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        filas.append(
            {
                "tarea": fila["tarea"],
                "celda": fila["celda"],
                "categoria": tarea["categoria"],
                "confianza": float(fila["confianza"]),
                "logprob_media": math.log(float(fila["confianza"])),
                "tokens": int(fila["tokens"]),
                "resuelta": bool(veredicto.nota >= juez.umbral),
                "umbral": juez.umbral,
            }
        )
    return filas


def mide() -> dict[str, Any]:
    filas = filas_puntuadas()
    logprobs = [f["logprob_media"] for f in filas]
    resueltas = [f["resuelta"] for f in filas]
    agrupada = auc(logprobs, resueltas)
    assert agrupada is not None
    bajo, alto = intervalo(logprobs, resueltas)

    por_celda: dict[str, Any] = {}
    for celda in sorted({f["celda"] for f in filas}):
        propias = [f for f in filas if f["celda"] == celda]
        valor = auc([f["logprob_media"] for f in propias], [f["resuelta"] for f in propias])
        por_celda[celda] = {
            "n": len(propias),
            "resueltas": sum(f["resuelta"] for f in propias),
            "auc": None if valor is None else round(valor, 4),
            "logprob_media": round(statistics.fmean(f["logprob_media"] for f in propias), 4),
        }
    dentro = [c["auc"] for c in por_celda.values() if c["auc"] is not None]
    media_dentro = statistics.fmean(dentro)

    # The control: does the log-probability say more than the length of the answer does?
    por_longitud = auc([-float(f["tokens"]) for f in filas], resueltas)
    assert por_longitud is not None

    if agrupada < UMBRAL_AUC:
        veredicto = "no_sirve"
    elif media_dentro < 0.55:
        veredicto = "artefacto"
    elif bajo < UMBRAL_AUC or media_dentro < UMBRAL_AUC:
        veredicto = "fragil"
    else:
        veredicto = "efecto_real"

    puntos = curva([f["confianza"] for f in filas], resueltas)
    riesgo_total = 1.0 - sum(resueltas) / len(resueltas)
    return {
        "generado_por": "scripts/bis-logprob-v101bis.py",
        "documento": "PROMPT 101-BIS · package 5 (T24, T25, T26)",
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "the 840 answers and their mean log-probability exist since round 79 in "
            "examples/emergence-raw-v2.json"
        ),
        "fuente": {
            "volcado": "examples/emergence-raw-v2.json",
            "filas": len(filas),
            "celdas": len(por_celda),
            "tareas": len({f["tarea"] for f in filas}),
            "como_se_obtuvo_la_logprob": (
                "scripts/measure-emergence.py asked llama-server for `logprobs: true, "
                "top_logprobs: 1` on /v1/chat/completions and stored exp(mean token logprob)"
            ),
            "juez_de_resuelta": "hecate.runtime.task_judge.TaskJudge, nota >= umbral",
            "umbral_de_resuelta": filas[0]["umbral"],
            "resueltas": sum(resueltas),
        },
        "formula": {
            "logprob_media": "ln(confianza) = mean over generated tokens of ln p(token)",
            "confianza": "exp(logprob_media), the geometric mean of the token probabilities",
            "logprob_min": {
                "medido": False,
                "por_que": (
                    "the dump kept only the mean; the minimum needs the per-token values, which "
                    "means generating again, and this prompt declares zero generations"
                ),
                "comando": "python scripts/measure-emergence.py  (with the engine up; round 102)",
            },
        },
        "auc": {
            "unidad": "AUC, dimensionless in [0, 1]; 0.5 is chance",
            "umbral_de_p6": UMBRAL_AUC,
            "logprob_media_agrupada": round(agrupada, 4),
            "intervalo_95": [round(bajo, 4), round(alto, 4)],
            "como_se_calcula_el_intervalo": (
                f"percentile bootstrap, {REMUESTREOS} resamples of the 840 rows, seed {SEMILLA}"
            ),
            "resolucion": (
                "the interval is the resolution: a difference smaller than its half-width is not "
                "distinguishable on these rows (R126)"
            ),
            "por_celda": por_celda,
            "media_dentro_de_celda": round(media_dentro, 4),
            "minima_dentro_de_celda": min(dentro),
            "por_que_se_publica_por_celda": (
                "the pooled AUC also rewards telling a big model from a small one; inside a cell "
                "only the answer changes (R163: the tail is published)"
            ),
            "control_longitud": {
                "que_es": "AUC of `-tokens` (shorter answer = more confident) against resuelta",
                "auc": round(por_longitud, 4),
                "lectura": "what a confidence that only measured brevity would score",
            },
        },
        "riesgo_cobertura": {
            "unidad": "cobertura and riesgo are fractions in [0, 1]",
            "riesgo_sin_abstenerse": round(riesgo_total, 4),
            "puntos": puntos,
            "repeticion": "one pass over the 840 rows; ten thresholds, the deciles of confidence",
            "que_dice": (
                "if abstaining below a threshold does not lower the risk, the confidence does not "
                "let a cell abstain, whatever its AUC"
            ),
        },
        "regla_del_veredicto": REGLA_DEL_VEREDICTO,
        "veredicto": veredicto,
        "sirve_para_el_contrato": veredicto in {"efecto_real", "fragil"},
        "p6": {
            "pide": f"AUC >= {UMBRAL_AUC}",
            "auc": round(agrupada, 4),
            "se_cumple": agrupada >= UMBRAL_AUC,
        },
        "lo_que_necesita_la_ronda_102": {
            "en_el_motor": (
                "crates/core/mesh-worker-net/src/backend/llama_cpp.rs sends messages, max_tokens, "
                "temperature, stream and seed. It has to send `logprobs: true` and "
                "`top_logprobs: 1` on /v1/chat/completions (and `n_probs` on /completion) and read "
                "choices[0].logprobs.content[].logprob. It sends no `stop` either."
            ),
            "en_el_contrato": (
                "the field is worth adding only with this measurement behind it; the request "
                "changes, examples/instruccion-sistema.txt does not (R149)"
            ),
            "no_tocado_aqui": "llama_cpp.rs was not edited: the fix belongs to round 101",
        },
    }


def verifica() -> int:
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    problemas: list[str] = []
    if datos["fuente"]["filas"] != 840:
        problemas.append("not 840 rows")
    if datos["generaciones"] != 0:
        problemas.append("generations were declared")
    if datos["veredicto"] not in REGLA_DEL_VEREDICTO:
        problemas.append("a fourth verdict (R75)")
    if datos["p6"]["se_cumple"] != (datos["auc"]["logprob_media_agrupada"] >= UMBRAL_AUC):
        problemas.append("P6 does not follow from the AUC")
    if len(datos["riesgo_cobertura"]["puntos"]) != 10:
        problemas.append("the risk-coverage curve does not have its ten points")
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        print(
            f"bis-logprob: AUC {datos['auc']['logprob_media_agrupada']} "
            f"{datos['auc']['intervalo_95']} · within cell {datos['auc']['media_dentro_de_celda']}"
            f" · {datos['veredicto']}"
        )
    return 1 if problemas else 0


MINIMO: Final[Path] = EJ / "bis-logprob-min-v101ter.json"


def minimo() -> int:
    """T29 of prompt 101-ter: whether the minimum token log-probability is in the dump.

    It looks at the columns the dump really has instead of assuming them. If a per-token or a
    minimum column existed it would be measured; if not, the artifact says `medido: false` with
    the command that would produce it (R15).
    """
    filas = json.loads(VOLCADO.read_text(encoding="utf-8"))["filas"]
    columnas = sorted({clave for fila in filas for clave in fila})
    utiles = [c for c in columnas if "logprob" in c or c in {"min", "tokens_logprob"}]
    salida = {
        "generado_por": "scripts/bis-logprob-v101bis.py --min",
        "documento": "PROMPT 101-TER · T29",
        "generaciones": 0,
        "volcado": "examples/emergence-raw-v2.json",
        "filas": len(filas),
        "columnas_del_volcado": columnas,
        "columnas_con_logprob_por_token_o_minimo": utiles,
        "logprob_min": {
            "medido": bool(utiles),
            "por_que": (
                "the dump has one confidence per answer, exp(mean token log-probability). The "
                "per-token values were read by scripts/measure-emergence.py and not stored, so "
                "the minimum cannot be recovered from the mean"
            ),
            "comando": (
                "with the engine up, on a machine of its own: python scripts/measure-emergence.py "
                "after making it store min(logprob) next to the mean; then "
                "python scripts/bis-logprob-v101bis.py --mide reads the new column"
            ),
            "generaciones_que_costaria": len(filas),
        },
    }
    MINIMO.write_text(json.dumps(salida, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"bis-logprob --min: columns {columnas}; logprob_min measured: "
        f"{salida['logprob_min']['medido']}"
    )
    return 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--mide", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    grupo.add_argument("--min", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.min:
        return minimo()
    if argumentos.mide:
        datos = mide()
        SALIDA.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return verifica()


if __name__ == "__main__":
    sys.exit(main())
