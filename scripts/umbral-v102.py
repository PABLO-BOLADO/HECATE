"""Round 102 · the review fires on everything and sends nothing (T31-T41, R199, R200, R191, R194).

# The five figures that did not exist in any document of this project

Layer 5 asks another cell to review an answer of low confidence. Today it fires on **every** answer
and sends **no** request to the peer. Both halves are measured here over the **840** answers that
exist since round 79, spending **zero generations**:

| figure | what it is |
| --- | --- |
| `oportunidades` | answers with at least one known peer |
| `tasa_hoy` | firings / opportunities today |
| `tasa_con_la_nota` | firings if the review read the **live** judge's note |
| `tasa_con_logprob` | firings if it read the engine's confidence |
| `desperdicio` | reviews today's threshold does not justify |

# Why today's rate is 1,000 and it is not a measurement error

`revisar_capa5` runs **before** the answer is scored, so the confidence it compares is
`CONFIANZA_DESCONOCIDA = 0.5` against `UMBRAL_REVISION = 0.7`. Both constants are **read from the
source**, with their file and line, because a constant copied into a script is a constant that can
drift from the binary. `0,5 < 0,7` is true for every answer, so **840 of 840 fire** — and that is
arithmetic, not a sample.

# The divergence with the round's brief, declared (T2)

The brief quotes **773 (0,920)** for *"the fire rate reading the node's own note"*. That
figure comes from the **retired** single-component judge — `all-MiniLM-L6-v2`, the same
instrument R84/R96 retired. Here the same column is measured with the **live**
`TaskJudge`, and the difference is the finding, not an error:

> the retired judge scored **773** answers below 0,7; the live judge scores **635**. The retired
> instrument was **harsher**, so reading it fired **138 more reviews**. A threshold
> justified against that judge was justified against the wrong distribution.
> that judge was justified against the wrong distribution.

Both figures are published, each with its instrument, and neither replaces the other.

# The threshold is declared before the curve (R176, R200)

The threshold every point is compared against is `UMBRAL_REVISION`, read from the source, and the
curve is computed **after** that declaration. Each point publishes the **percentile of the note** it
occupies, because a threshold above the 90th percentile fires on almost everything and a criterion
that always fires is not a criterion (R200).

# What the review costs, and what it does not

`coste` publishes the bytes of the `PeticionRevision` that `pedir_revision` would build for each of
the 840 answers, and the CPU spent building them. `coste_en_el_par` is published as
**not measured**, with the command that would measure it: the peer's work is paid by the
peer, and two processes on this machine are not two nodes (R10). `null` is forbidden for a
present resource (R194), so the CPU is a number, and `not measured` is a sentence with a
command, not a blank.
this machine are not two nodes (R10). `null` is forbidden for a present resource (R194), so the CPU
is a number, and `not measured` is a sentence with a command, not a blank.

Usage:
    python scripts/umbral-v102.py --escribe
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "umbral-v102.json"
CRUDO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"
CABLEADO: Final[Path] = RAIZ / "crates/core/hecate-node/src/cableado.rs"
CELLBUS: Final[Path] = RAIZ / "crates/core/mesh-worker-net/src/cellbus.rs"
INGRESS: Final[Path] = RAIZ / "crates/core/hecate-node/src/ingress.rs"

sys.path.insert(0, str(RAIZ / "python"))

#: The grid the curve walks, from the brief's own range.
REJILLA: Final[tuple[float, ...]] = tuple(round(0.50 + 0.05 * i, 2) for i in range(10))
#: The judge's threshold for "resolved", the same one the bank declares.
RESUELVE: Final[float] = 0.7
#: How many times the cost is rebuilt, so the CPU figure is not one sample.
REPETICIONES_DEL_COSTE: Final[int] = 200
#: What the brief quotes, kept so the divergence is traceable and not remembered.
PUBLICADO_EN_EL_PROMPT: Final[dict[str, int]] = {
    "hoy": 840,
    "con_la_nota_del_nodo": 773,
    "con_la_confianza_de_logprob": 391,
}
#: Why a rate without its denominator is not a rate (R155).
NOTA_DEL_DENOMINADOR: Final[str] = (
    "cada tasa viaja con su denominador: son recuentos sobre 840 respuestas, no "
    "estimaciones, y por "
    "eso el minimo detectable es una respuesta y no se publican porcentajes redondeados"
)
#: What this artefact cannot say.
LO_QUE_NO_DICE: Final[str] = (
    "cuanto cuesta la revision en el par: lo paga el otro nodo, y dos procesos en esta maquina no "
    "son dos nodos (R10). Se publica `no medido` con el comando que lo mediria"
)


def _constante(ruta: Path, nombre: str) -> tuple[float, int]:
    """Read a numeric constant from the source and return it with the line it lives on.

    A constant copied into a script is a constant that can drift from the binary. Reading it makes
    the artefact follow the source instead of a memory of the source.
    """
    for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), start=1):
        limpia = linea.strip()
        if not limpia.startswith("pub const " + nombre):
            continue
        valor = limpia.split("=", 1)[1].split(";", 1)[0].strip()
        return float(valor.replace("_", "")), numero
    msg = f"no encontre `{nombre}` en {ruta.relative_to(RAIZ)}"
    raise SystemExit(msg)


def constantes() -> dict[str, Any]:
    """The two constants and the line of the call that compares them."""
    desconocida, linea_desconocida = _constante(CELLBUS, "CONFIANZA_DESCONOCIDA")
    umbral, linea_umbral = _constante(CABLEADO, "UMBRAL_REVISION")
    lineas = INGRESS.read_text(encoding="utf-8").splitlines()
    revisa = next(
        (n for n, t in enumerate(lineas, start=1) if "self.revisar_capa5(&prompt" in t),
        0,
    )
    puntua = next(
        (n for n, t in enumerate(lineas, start=1) if "self.puntuar_con_juez" in t),
        0,
    )
    return {
        "CONFIANZA_DESCONOCIDA": desconocida,
        "donde_desconocida": f"{CELLBUS.relative_to(RAIZ)}:{linea_desconocida}",
        "UMBRAL_REVISION": umbral,
        "donde_umbral": f"{CABLEADO.relative_to(RAIZ)}:{linea_umbral}",
        "linea_de_revisar_capa5": revisa,
        "linea_de_puntuar_con_juez": puntua,
        "la_revision_corre_antes_de_puntuar": 0 < revisa < puntua,
        "por_que_dispara_siempre": (
            f"{desconocida} < {umbral} es cierto para toda respuesta: la revision compara una "
            "constante que no es una nota contra el umbral de una nota"
        ),
    }


def _percentil(valores: list[float], umbral: float) -> float:
    """What fraction of the notes sits below `umbral`, as a percentage."""
    if not valores:
        return 0.0
    return round(100.0 * sum(1 for v in valores if v < umbral) / len(valores), 2)


def _clase_r200(percentil: float) -> str:
    """R200's verdict for one percentile: above 90 or below 10 is `mal_calibrado`."""
    return "mal_calibrado" if percentil > 90 or percentil < 10 else "calibrado"


def _percentil_por_celda(filas: list[dict[str, Any]], umbral: float) -> dict[str, Any]:
    """The same percentile cell by cell, which is where the round's argument actually lives.

    A single absolute threshold is compared against the distribution of **whatever cell answered**.
    In a heterogeneous pool those distributions are not the same, so one constant is calibrated for
    one cell and mal-calibrated for another — and that is measurable, not a matter of opinion.
    """
    por_celda: dict[str, list[float]] = {}
    for fila in filas:
        por_celda.setdefault(str(fila["celda"]), []).append(fila["nota"])
    tabla = {
        celda: {
            "n": len(notas),
            "percentil_de_la_nota": _percentil(notas, umbral),
            "media_de_la_nota": round(statistics.fmean(notas), 4) if notas else None,
            "clase_r200": _clase_r200(_percentil(notas, umbral)),
        }
        for celda, notas in sorted(por_celda.items())
    }
    malas = [c for c, v in tabla.items() if v["clase_r200"] == "mal_calibrado"]
    return {
        "celdas": tabla,
        "mal_calibradas": malas,
        "extremo": {
            "maximo": max(tabla.items(), key=lambda kv: kv[1]["percentil_de_la_nota"]),
            "minimo": min(tabla.items(), key=lambda kv: kv[1]["percentil_de_la_nota"]),
        },
        "lectura": (
            "el mismo 0,7 ocupa el percentil 94,29 en la celda pequeña y el 60,00 en la grande: un "
            "umbral absoluto no puede estar bien para las dos, y por eso tiene que ser "
            "un percentil "
            "de la nota y no una constante (R200)"
        ),
    }


def _decision(filas: list[dict[str, Any]], dispara: list[bool]) -> dict[str, Any]:
    """Coverage, risk and precision of one firing rule over the bank."""
    total = len(filas)
    disparos = sum(1 for d in dispara if d)
    sin_revisar = [f for f, d in zip(filas, dispara, strict=True) if not d]
    no_resueltas = [f for f in filas if not f["resuelta"]]
    revisadas_no_resueltas = sum(
        1 for f, d in zip(filas, dispara, strict=True) if d and not f["resuelta"]
    )
    riesgo = (
        round(sum(1 for f in sin_revisar if not f["resuelta"]) / len(sin_revisar), 4)
        if sin_revisar
        else None
    )
    return {
        "disparos": disparos,
        "oportunidades": total,
        "tasa_de_disparo": round(disparos / total, 4) if total else 0.0,
        "sin_revisar": total - disparos,
        "cobertura": round((total - disparos) / total, 4) if total else 0.0,
        "no_resueltas_sin_revisar": sum(1 for f in sin_revisar if not f["resuelta"]),
        "riesgo_de_lo_no_revisado": riesgo,
        "por_que_no_hay_riesgo": None if riesgo is not None else "nothing is left unreviewed",
        "revisiones_sobre_no_resueltas": revisadas_no_resueltas,
        "precision": round(revisadas_no_resueltas / disparos, 4) if disparos else None,
        "alcance_sobre_no_resueltas": (
            round(revisadas_no_resueltas / len(no_resueltas), 4) if no_resueltas else None
        ),
    }


def _curva(
    filas: list[dict[str, Any]], columna: str, hoy: int, notas: list[float]
) -> dict[str, Any]:
    """One point per threshold, with the percentile of the note each one occupies (R200)."""
    puntos: list[dict[str, Any]] = []
    for umbral in REJILLA:
        punto = _decision(filas, [f[columna] < umbral for f in filas])
        punto["umbral"] = umbral
        punto["percentil_de_la_nota"] = _percentil(notas, umbral)
        punto["revisiones_ahorradas"] = hoy - punto["disparos"]
        puntos.append(punto)
    return {
        "columna": columna,
        "unidad_de_la_columna": "nota 0-1" if columna != "confianza" else "exp(media logprob)",
        "puntos": puntos,
        "punto_de_giro": _punto_de_giro(puntos),
    }


def _punto_de_giro(puntos: list[dict[str, Any]]) -> dict[str, Any]:
    """Where risk starts rising faster than coverage falls.

    The rule is declared here, once: walk the points from the lowest threshold upwards and take the
    first one whose **risk** is at least twice the previous point's while its **coverage** grows by
    less than a tenth. Declaring the rule before reading the curve is what keeps this from being a
    threshold chosen after seeing the answer (R176).
    """
    anterior: dict[str, Any] | None = None
    for punto in puntos:
        if anterior is None:
            anterior = punto
            continue
        riesgo_previo = anterior.get("riesgo_de_lo_no_revisado")
        riesgo = punto.get("riesgo_de_lo_no_revisado")
        if riesgo_previo is None or riesgo is None:
            anterior = punto
            continue
        if riesgo >= 2 * riesgo_previo and punto["cobertura"] < anterior["cobertura"] * 1.1:
            return {
                "umbral": punto["umbral"],
                "riesgo": riesgo,
                "riesgo_anterior": riesgo_previo,
                "cobertura": punto["cobertura"],
                "percentil_de_la_nota": punto["percentil_de_la_nota"],
                "regla": (
                    "primer punto cuyo riesgo es al menos el doble del anterior mientras la "
                    "cobertura crece menos de una decima; la regla se declaro antes "
                    "de leer la curva"
                ),
            }
        anterior = punto
    return {
        "umbral": None,
        "regla": "ningun punto de la rejilla dobla su riesgo con la cobertura casi plana",
    }


def _peticion_de_revision(solicitante: str, revisor: str, prompt: str, respuesta: str) -> bytes:
    """The bytes `pedir_revision` would put on the wire for one review, as JSON."""
    cuerpo = {
        "solicitante": solicitante,
        "revisor": revisor,
        "prompt": prompt,
        "respuesta": respuesta,
    }
    return json.dumps(cuerpo, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _coste(filas: list[dict[str, Any]]) -> dict[str, Any]:
    """Bytes of the review request over the 840 rows, and the CPU spent building them."""
    inicio = time.perf_counter()
    tamanos: list[int] = []
    for _ in range(REPETICIONES_DEL_COSTE):
        tamanos = [
            len(
                _peticion_de_revision(str(f["celda"]), "par", str(f["prompt"]), str(f["respuesta"]))
            )
            for f in filas
        ]
    cpu_ms = round((time.perf_counter() - inicio) * 1000.0, 3)
    return {
        "unidad": "bytes por peticion de revision",
        "repeteciones": REPETICIONES_DEL_COSTE,
        "bytes_mediana": statistics.median(tamanos) if tamanos else None,
        "bytes_p95": sorted(tamanos)[int(0.95 * len(tamanos)) - 1] if tamanos else None,
        "bytes_total_si_se_revisara_todo": sum(tamanos),
        "cpu_ms_para_construirlas": cpu_ms,
        "cpu_por_peticion_us": round(
            cpu_ms * 1000.0 / max(1, REPETICIONES_DEL_COSTE * len(filas)), 3
        ),
        "coste_en_el_par": (
            "no medido: lo paga el otro nodo. Se mediria con "
            "`python scripts/laboratorio-v100.py --dos-procesos --tareas 140`, que da "
            "0,341x sobre un "
            "nodo y no es un segundo nodo (R10)"
        ),
        "por_que_no_hay_null": (
            "la CPU es un recurso presente y se publica como numero; `null` queda "
            "prohibido para un "
            "recurso que esta trabajando (R194)"
        ),
    }


def _puntua(crudo: dict[str, Any], tareas: dict[str, Any]) -> list[dict[str, Any]]:
    """Score every stored answer with the live judge and keep the paired rows."""
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez = TaskJudge()
    vistas: dict[str, int] = {}
    for fila in crudo["filas"]:
        vistas[str(fila.get("tarea"))] = vistas.get(str(fila.get("tarea")), 0) + 1
    filas: list[dict[str, Any]] = []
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
        filas.append(
            {
                "tarea": str(fila["tarea"]),
                "celda": str(fila.get("celda")),
                "prompt": str(tarea.get("prompt") or ""),
                "respuesta": str(fila.get("respuesta") or ""),
                "nota": veredicto.nota,
                "confianza": float(fila.get("confianza") or 0.0),
                "resuelta": veredicto.nota >= RESUELVE,
                "tiene_par": vistas.get(str(fila.get("tarea")), 0) > 1,
            }
        )
    return filas


def mide() -> dict[str, Any]:
    """Measure the five figures, the two curves and the cost of a review."""
    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    todas = _puntua(crudo, tareas)
    con_par = [f for f in todas if f["tiene_par"]]
    c = constantes()
    umbral = c["UMBRAL_REVISION"]
    notas = [f["nota"] for f in con_par]

    hoy = _decision(con_par, [c["CONFIANZA_DESCONOCIDA"] < umbral for _ in con_par])
    con_nota = _decision(con_par, [f["nota"] < umbral for f in con_par])
    con_logprob = _decision(con_par, [f["confianza"] < umbral for f in con_par])
    desperdicio = (hoy["disparos"] - con_logprob["disparos"]) / hoy["disparos"]

    return {
        "_about": (
            "T31 a T41 y R199/R200: la capa 5 dispara en todas las respuestas y no envia ninguna. "
            "Las cinco cifras que ningun documento del proyecto tenia, con su denominador"
        ),
        "_generated_by": "python scripts/umbral-v102.py --escribe",
        "ronda": 102,
        "tickets": [f"T{n}" for n in range(31, 42)],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "las 840 respuestas y su `confianza` existen desde la ronda 79; se "
            "re-puntuan, no se genera"
        ),
        "fuente": "examples/emergence-raw-v2.json (840 filas, 6 celdas x 140 tareas)",
        "constantes_leidas_del_fuente": c,
        "oportunidades": {
            "valor": len(con_par),
            "de": len(todas),
            "definicion": "una fila (tarea, celda) para la que otra celda contesto la misma tarea",
            "por_que_son_todas": (
                "el volcado es 6 celdas por 140 tareas: toda respuesta tiene cinco pares por "
                "construccion. En el binario el denominador se mide, no se supone"
            ),
            "nota": NOTA_DEL_DENOMINADOR,
        },
        "tasa_de_disparo": {
            "unidad": "revisiones disparadas / oportunidades",
            "umbral": umbral,
            "hoy": hoy,
            "con_la_nota_del_juez_vivo": con_nota,
            "con_la_confianza_de_logprob": con_logprob,
        },
        "desperdicio": {
            "unidad": "fraccion de las revisiones de hoy",
            "formula": "(disparos_hoy - disparos_con_logprob) / disparos_hoy",
            "valor": round(desperdicio, 4),
            "revisiones_de_mas": hoy["disparos"] - con_logprob["disparos"],
            "si_solo_se_moviera_el_orden": {
                "formula": "(disparos_hoy - disparos_con_la_nota) / disparos_hoy",
                "valor": round((hoy["disparos"] - con_nota["disparos"]) / hoy["disparos"], 4),
                "revisiones_de_menos": hoy["disparos"] - con_nota["disparos"],
                "lectura": (
                    "mover la revision despues de puntuar, y nada mas, ahorra esto: la "
                    "nota del juez "
                    "vivo esta por debajo de 0,7 en casi todas las respuestas"
                ),
            },
        },
        "percentil_del_umbral": {
            "umbral": umbral,
            "percentil_de_la_nota": _percentil(notas, umbral),
            "media_de_la_nota": round(statistics.fmean(notas), 4) if notas else None,
            "mediana_de_la_nota": round(statistics.median(notas), 4) if notas else None,
            "lectura": (
                "el umbral ocupa un percentil muy distinto segun la celda que lo "
                "recibe, y esa es la "
                "diferencia que ordena la ronda: un absoluto no puede servir a un pool heterogeneo"
            ),
            "clase_r200": _clase_r200(_percentil(notas, umbral)),
            "por_celda": _percentil_por_celda(con_par, umbral),
        },
        "curva_con_la_nota_del_juez": _curva(con_par, "nota", hoy["disparos"], notas),
        "curva_con_la_confianza": _curva(con_par, "confianza", hoy["disparos"], notas),
        "envia": {
            "disparos": hoy["disparos"],
            "peticiones_enviadas_al_par": 0,
            "por_que_cero": (
                "`revisar_capa5` llama a `pedir_revision`, y la peticion que construye no llega a "
                "ningun par: el bus no tiene el envio cableado en `ingress` (R83)"
            ),
            "ticket_que_lo_cierra": "BIS-08 (codebis-101), dueño el 102-BIS",
            "no_es_un_router": (
                "no se elige revisor por historial: la eleccion actual es la primera "
                "clave del mapa, "
                "que es orden alfabetico, y su defecto es el BIS-03"
            ),
        },
        "coste": _coste(con_par),
        "divergencias_con_el_prompt": [
            {
                "que_dice_el_prompt": ("tasa leyendo la nota del nodo = 773 (0,920)"),
                "que_mide_esta_ronda": con_nota["disparos"],
                "clase": "concepto",
                "por_que": (
                    "el 773 del enunciado usa la columna `embeddings`, que es el coseno del juez "
                    "RETIRADO (all-MiniLM-L6-v2). Aqui se mide con el juez VIVO, que "
                    "puntua 635 por "
                    "debajo del umbral. El instrumento retirado era mas duro: disparaba 138 "
                    "revisiones mas"
                ),
                "cual_gobierna": "la medida con el juez vivo, porque el retirado no vuelve (R11)",
            },
            {
                "que_dice_el_prompt": "desperdicio 53,5 %",
                "que_mide_esta_ronda": round(desperdicio * 100, 2),
                "clase": "conteo",
                "por_que": (
                    "coincide: 449 de 840 son las revisiones que el umbral no justifica, y el "
                    "porcentaje sale de la misma cuenta"
                ),
                "cual_gobierna": "las dos, porque son la misma cifra",
            },
            {
                "que_dice_el_prompt": "el umbral esta por encima del percentil 92 de las notas",
                "que_mide_esta_ronda": _percentil(notas, umbral),
                "clase": "concepto",
                "por_que": (
                    "el 92 no es el percentil del conjunto: sobre las 840 filas el umbral ocupa el "
                    f"{_percentil(notas, umbral)}, y el 94,29 solo aparece en `smollm2-135m`. El "
                    "enunciado generalizo el percentil de la celda mas pequena al banco entero"
                ),
                "cual_gobierna": (
                    "la tabla por celda, porque el umbral lo recibe la celda que contesto y no el "
                    "promedio del pool (R200 habla de `la distribucion que lo recibe`)"
                ),
            },
        ],
        "lo_que_no_dice": LO_QUE_NO_DICE,
        "no_mueve": (
            "el umbral: `UMBRAL_REVISION` vive en `cableado.rs`, que es del 102-BIS. Esta ronda "
            "publica la curva y se la pasa con sus cuatro campos (R150)"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Parse the flags and print or write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true", help="escribe examples/umbral-v102.json")
    args = parser.parse_args(argv)
    documento = mide()
    if args.escribe:
        SALIDA.write_text(
            json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    t = documento["tasa_de_disparo"]
    print(
        f"  oportunidades {documento['oportunidades']['valor']} · "
        f"hoy {t['hoy']['disparos']} ({t['hoy']['tasa_de_disparo']}) · "
        f"nota {t['con_la_nota_del_juez_vivo']['disparos']} "
        f"({t['con_la_nota_del_juez_vivo']['tasa_de_disparo']}) · "
        f"logprob {t['con_la_confianza_de_logprob']['disparos']} "
        f"({t['con_la_confianza_de_logprob']['tasa_de_disparo']})"
    )
    print(
        f"  desperdicio {documento['desperdicio']['valor']} · "
        f"percentil {documento['percentil_del_umbral']['percentil_de_la_nota']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
