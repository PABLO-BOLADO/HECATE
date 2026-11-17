"""How often the review layer fires, and how often its own criterion says it should.

Layer 5 of the bus asks another cell to review an answer of low confidence. In `ingress.rs`,
`complete` calls `revisar_capa5` **before** `anotar_calidad`: the review reads the confidence
before the score exists, falls to `CONFIANZA_DESCONOCIDA`, and compares it with
`UMBRAL_REVISION`. This script reads those two constants and the order of the two calls **from
the source** and computes, on the 840 answers that exist since round 79, with zero generations:

* the opportunities (answers with at least one known peer),
* the fire rate today,
* the fire rate if the layer read the node's own score after scoring (the embedding judge),
* the fire rate if it read the confidence derived from the engine's log-probability,
* the waste between the first and the last, and
* the curve: for each threshold, how many reviews, and what is left unreviewed.

It also measures what a review request would weigh on the wire, and declares what it cannot
measure from here: the generation the review costs in the peer.

Every definition that decides a prediction is in the seal
(`examples/bis-predicciones-v101ter.json`), written before this script existed.

Usage:
    python scripts/bis-revision-v101ter.py --mide
    python scripts/bis-revision-v101ter.py --verifica
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "bis-revision-v101ter.json"
NOTAS: Final[Path] = EJ / "bis-notas-v101ter.json"
VOLCADO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"
INGRESS: Final[Path] = RAIZ / "crates/core/hecate-node/src/ingress.rs"
CABLEADO: Final[Path] = RAIZ / "crates/core/hecate-node/src/cableado.rs"
CELLBUS: Final[Path] = RAIZ / "crates/core/mesh-worker-net/src/cellbus.rs"

#: The grid of the curve, declared in the seal: 0.50 to 0.95 in steps of 0.05.
REJILLA: Final[tuple[float, ...]] = tuple(round(0.50 + 0.05 * i, 2) for i in range(10))
REPETICIONES_DEL_COSTE: Final[int] = 200


def cargar(nombre: str) -> Any:
    ruta = RAIZ / "scripts" / nombre
    especificacion = importlib.util.spec_from_file_location(nombre.replace("-", "_")[:-3], ruta)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[especificacion.name] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def constantes() -> dict[str, Any]:
    """The two constants and the order of the two calls, read from the source (R159)."""

    def constante(ruta: Path, nombre: str) -> tuple[float, int]:
        for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
            hallado = re.search(rf"pub const {nombre}: f64 = ([0-9.]+);", linea)
            if hallado:
                return float(hallado.group(1)), numero
        raise SystemExit(f"{nombre} is not in {ruta}")

    umbral, linea_umbral = constante(CABLEADO, "UMBRAL_REVISION")
    desconocida, linea_desconocida = constante(CELLBUS, "CONFIANZA_DESCONOCIDA")
    lineas = INGRESS.read_text(encoding="utf-8").splitlines()
    revisa = next(n for n, t in enumerate(lineas, 1) if "self.revisar_capa5(&prompt" in t)
    anota = next(n for n, t in enumerate(lineas, 1) if "self.anotar_calidad(&prompt" in t)
    descarta = [n for n, t in enumerate(lineas, 1) if "let _peticion = self" in t]
    return {
        "UMBRAL_REVISION": umbral,
        "donde_umbral": f"crates/core/hecate-node/src/cableado.rs:{linea_umbral}",
        "CONFIANZA_DESCONOCIDA": desconocida,
        "donde_desconocida": f"crates/core/mesh-worker-net/src/cellbus.rs:{linea_desconocida}",
        "linea_de_revisar_capa5": revisa,
        "linea_de_anotar_calidad": anota,
        "la_revision_va_antes_de_la_nota": revisa < anota,
        "dispara_siempre": desconocida < umbral,
        "lineas_donde_la_peticion_se_descarta": descarta,
        "fichero": "crates/core/hecate-node/src/ingress.rs",
    }


def decision(filas: list[dict[str, Any]], dispara: list[bool]) -> dict[str, Any]:
    """What a firing rule does, counted: reviews, and what it leaves unreviewed."""
    n = len(filas)
    disparos = sum(dispara)
    no_resueltas = [not f["resuelta"] for f in filas]
    aceptadas = [f for f, d in zip(filas, dispara, strict=True) if not d]
    malas_aceptadas = sum(1 for f in aceptadas if not f["resuelta"])
    malas_revisadas = sum(1 for d, m in zip(dispara, no_resueltas, strict=True) if d and m)
    return {
        "disparos": disparos,
        "oportunidades": n,
        "tasa_de_disparo": round(disparos / n, 4),
        "sin_revisar": len(aceptadas),
        "cobertura": round(len(aceptadas) / n, 4),
        "no_resueltas_sin_revisar": malas_aceptadas,
        "riesgo_de_lo_no_revisado": round(malas_aceptadas / len(aceptadas), 4)
        if aceptadas
        else None,
        "por_que_no_hay_riesgo": None if aceptadas else "nothing is left unreviewed",
        "revisiones_sobre_no_resueltas": malas_revisadas,
        "precision": round(malas_revisadas / disparos, 4) if disparos else None,
        "alcance_sobre_no_resueltas": round(malas_revisadas / sum(no_resueltas), 4),
    }


def curva(filas: list[dict[str, Any]], columna: str, hoy: int) -> dict[str, Any]:
    """One point per threshold of the grid, and the turning point the seal defined."""
    puntos = []
    for umbral in REJILLA:
        punto = decision(filas, [f[columna] < umbral for f in filas])
        punto["umbral"] = umbral
        punto["revisiones_ahorradas"] = hoy - punto["disparos"]
        puntos.append(punto)
    giro = None
    for alto, bajo in zip(reversed(puntos), list(reversed(puntos))[1:], strict=False):
        if alto["riesgo_de_lo_no_revisado"] is None or bajo["riesgo_de_lo_no_revisado"] is None:
            continue
        sube_el_riesgo = bajo["riesgo_de_lo_no_revisado"] - alto["riesgo_de_lo_no_revisado"]
        sube_la_cobertura = bajo["cobertura"] - alto["cobertura"]
        if sube_el_riesgo > sube_la_cobertura:
            giro = {
                "de": alto["umbral"],
                "a": bajo["umbral"],
                "sube_el_riesgo": round(sube_el_riesgo, 4),
                "sube_la_cobertura": round(sube_la_cobertura, 4),
            }
            break
    # Youden's J over the grid: the threshold that best tells unresolved from resolved. Stated
    # here before being computed, but NOT in the seal: it is published as `no_sellado`.
    mejor = max(
        puntos,
        key=lambda p: (
            p["alcance_sobre_no_resueltas"]
            - (p["disparos"] - p["revisiones_sobre_no_resueltas"])
            / max(1, sum(f["resuelta"] for f in filas))
        ),
    )
    return {
        "columna": columna,
        "puntos": puntos,
        "punto_de_giro": giro,
        "por_que_no_hay_giro": None
        if giro
        else (
            "going down the grid the risk of what is left unreviewed never rises by more points "
            "than the coverage: the curve has no knee by the sealed definition"
        ),
        "umbral_de_mejor_separacion": {
            "umbral": mejor["umbral"],
            "criterio": "Youden's J over the grid (hit rate on unresolved - false alarm rate)",
            "no_sellado": True,
            "tasa_de_disparo": mejor["tasa_de_disparo"],
            "riesgo_de_lo_no_revisado": mejor["riesgo_de_lo_no_revisado"],
        },
    }


def recortar(texto: str, maximo: int) -> str:
    """`cableado::recortar`: at most `maximo` **bytes** of UTF-8, cut on a character boundary."""
    crudo = texto.encode("utf-8")
    if len(crudo) <= maximo:
        return texto
    return crudo[:maximo].decode("utf-8", errors="ignore")


def peticion_de_revision(solicitante: str, revisor: str, prompt: str, respuesta: str) -> bytes:
    """The JSON `serde_json` would write for a `PeticionRevision`, as `pedir_revision` builds it."""
    recortado = recortar(prompt.strip(), 120)
    pregunta = (
        "¿la respuesta es coherente con un enunciado vacío?"
        if not recortado
        else "Resuelve el enunciado por el camino más corto y responde solo con el resultado: "
        + recortado
    )
    cuerpo = {
        "solicitante": solicitante,
        "revisor": revisor,
        "pregunta": pregunta,
        "respuesta": recortar(respuesta, 512),
    }
    return json.dumps(cuerpo, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def coste() -> dict[str, Any]:
    """Bytes of the review request over the 840 rows, and the CPU of building them."""
    juez_py = cargar("bis-juez-v101bis.py")
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    filas = json.loads(VOLCADO.read_text(encoding="utf-8"))["filas"]
    celdas = sorted({f["celda"] for f in filas})

    def construir() -> list[int]:
        tamanos = []
        for fila in filas:
            # Today's reviewer: the first known cell, in alphabetical order, that is not the local.
            revisor = next(c for c in celdas if c != fila["celda"])
            tamanos.append(
                len(
                    peticion_de_revision(
                        fila["celda"], revisor, tareas[fila["tarea"]]["prompt"], fila["respuesta"]
                    )
                )
            )
        return tamanos

    antes_sistema = juez_py.tiempos_del_sistema()
    cpu_antes, pared_antes = time.process_time(), time.perf_counter()
    for _ in range(REPETICIONES_DEL_COSTE):
        tamanos = construir()
    cpu, pared = time.process_time() - cpu_antes, time.perf_counter() - pared_antes
    despues_sistema = juez_py.tiempos_del_sistema()
    if antes_sistema and despues_sistema and despues_sistema[1] > antes_sistema[1]:
        ocioso = despues_sistema[0] - antes_sistema[0]
        total = despues_sistema[1] - antes_sistema[1]
        maquina: dict[str, Any] = {
            "medido": True,
            "unidad": "% of all cores during the batch",
            "valor": round(100.0 * (1.0 - ocioso / total), 2),
        }
    else:
        maquina = {"medido": False, "por_que": "GetSystemTimes is only read on Windows"}
    construidas = REPETICIONES_DEL_COSTE * len(filas)
    return {
        "que_se_mide": (
            "the `PeticionRevision` that `pedir_revision` builds for each of the 840 answers, "
            "serialized as serde_json would: what would travel if the request were sent"
        ),
        "bytes_de_la_peticion": {
            "unidad": "bytes of JSON, UTF-8",
            "p50": juez_py.percentil([float(t) for t in tamanos], 50),
            "p95": juez_py.percentil([float(t) for t in tamanos], 95),
            "maximo": max(tamanos),
            "minimo": min(tamanos),
            "media": round(sum(tamanos) / len(tamanos), 1),
            "n": len(tamanos),
            "tope": "the prompt is cut at 120 bytes and the answer at 512, so the size is bounded",
        },
        "construirla": {
            "unidad": "microseconds of CPU per request built, in this Python port",
            "valor": round(cpu / construidas * 1e6, 3),
            "peticiones_construidas": construidas,
            "cpu_del_proceso_s": round(cpu, 3),
            "pared_s": round(pared, 3),
            "nucleos_ocupados": round(cpu / pared, 3) if pared else None,
            "cpu_de_la_maquina": maquina,
            "que_no_es": (
                "the cost in the Rust binary: it is the cost of this port, published to show the "
                "request is cheap to build, not to quote a figure of the node"
            ),
        },
        "llamadas_por_peticion_hoy": {
            "unidad": "review requests that reach a peer per answer that fires the layer",
            "valor": 0,
            "clase_del_cero": (
                "a real zero, measured: `revisar_si_duda` builds the request and drops it"
            ),
            "quien_lo_mide": (
                "cargo test -p hecate_node --test tasa_de_revision: a fake peer counts what "
                "reaches it"
            ),
        },
        "coste_en_el_par": {
            "medido": False,
            "por_que": (
                "a review that were sent would cost the reviewer one generation. That is paid by "
                "the other node. Measuring it here needs a second engine on this machine, and "
                "two engine processes on it run at 0.341x (round 100): the figure would measure "
                "the contention. And today no review is sent, so there is nothing to time"
            ),
            "comando": (
                "on a second machine, with its engine up and the review wired: "
                "python scripts/measure-emergence.py --solo <reviewer cell>, reading `ms` and "
                "`tokens` of the answers to the derived questions"
            ),
        },
    }


def mide() -> dict[str, Any]:
    c = constantes()
    umbral = c["UMBRAL_REVISION"]
    filas = json.loads(NOTAS.read_text(encoding="utf-8"))["filas"]
    por_tarea: dict[str, set[str]] = {}
    for fila in filas:
        por_tarea.setdefault(fila["tarea"], set()).add(fila["celda"])
    con_par = [f for f in filas if len(por_tarea[f["tarea"]]) > 1]

    hoy = decision(con_par, [c["CONFIANZA_DESCONOCIDA"] < umbral for _ in con_par])
    con_la_nota = decision(con_par, [f["embeddings"] < umbral for f in con_par])
    con_logprob = decision(con_par, [f["confianza"] < umbral for f in con_par])
    al_lado = {
        "task_judge": decision(con_par, [f["task_judge"] < umbral for f in con_par]),
        "jaccard": decision(con_par, [f["jaccard"] < umbral for f in con_par]),
    }
    desperdicio = (hoy["disparos"] - con_logprob["disparos"]) / hoy["disparos"]
    ahorro_con_la_nota = (hoy["disparos"] - con_la_nota["disparos"]) / hoy["disparos"]

    por_celda = {}
    for celda in sorted({f["celda"] for f in con_par}):
        propias = [f for f in con_par if f["celda"] == celda]
        por_celda[celda] = {
            "oportunidades": len(propias),
            "con_la_nota": sum(f["embeddings"] < umbral for f in propias),
            "con_logprob": sum(f["confianza"] < umbral for f in propias),
            "resueltas": sum(f["resuelta"] for f in propias),
        }

    return {
        "generado_por": "scripts/bis-revision-v101ter.py",
        "documento": "PROMPT 101-TER · package 2 (T14 to T23)",
        "generaciones": 0,
        "fuente": "examples/bis-notas-v101ter.json (840 rows, scored with zero generations)",
        "constantes_leidas_del_fuente": c,
        "oportunidades": {
            "valor": len(con_par),
            "de": len(filas),
            "definicion": "a row (task, cell) for which another cell answered the same task",
            "por_que_son_todas": (
                "the dump is 6 cells by 140 tasks: every answer has five peers by construction. "
                "On the binary the denominator is measured, not assumed: "
                "`un_nodo_sin_pares_no_finge_una_revision` shows 0 reviews with no peer"
            ),
        },
        "tasa_de_disparo": {
            "unidad": "reviews fired / opportunities",
            "umbral": umbral,
            "hoy": hoy,
            "con_la_nota_del_nodo": con_la_nota,
            "con_la_confianza_de_logprob": con_logprob,
            "al_lado_y_sin_decidir_nada": al_lado,
            "formulas": {
                "hoy": "CONFIANZA_DESCONOCIDA < UMBRAL_REVISION, the same for every answer",
                "con_la_nota_del_nodo": "embedding score against the reference < 0.7",
                "con_la_confianza_de_logprob": "exp(mean token log-probability) < 0.7",
            },
            "resolucion": "one answer: these are counts over 840, not estimates",
        },
        "desperdicio": {
            "unidad": "fraction of today's reviews",
            "formula": "(disparos_hoy - disparos_con_logprob) / disparos_hoy",
            "valor": round(desperdicio, 4),
            "revisiones_de_mas": hoy["disparos"] - con_logprob["disparos"],
            "si_solo_se_moviera_el_orden": {
                "formula": "(disparos_hoy - disparos_con_la_nota) / disparos_hoy",
                "valor": round(ahorro_con_la_nota, 4),
                "revisiones_de_menos": hoy["disparos"] - con_la_nota["disparos"],
                "lectura": (
                    "moving the review after the score, and nothing else, saves this much: the "
                    "judge's score is below 0.7 for almost every answer"
                ),
            },
        },
        "por_celda": por_celda,
        "curva_con_logprob": curva(con_par, "confianza", hoy["disparos"]),
        "curva_con_la_nota_del_nodo": curva(con_par, "embeddings", hoy["disparos"]),
        "coste": coste(),
        "veredicto": {
            "sobre": "the order of the two calls: `revisar_capa5` before `anotar_calidad`",
            "r75": "efecto_real",
            "mecanismo": (
                "the review reads `quality_score` before `anotar_calidad` writes it; the lookup "
                "of the local quality is by model id in a map keyed by peer node id and never "
                "hits; the confidence is therefore CONFIANZA_DESCONOCIDA, which is below "
                "UMBRAL_REVISION for every answer"
            ),
            "por_que_no_es_fragil_ni_artefacto": (
                "it is arithmetic on two constants read from the source, and the binary shows it: "
                "`tasa_de_revision` fires on 10 of 10 answers its own judge scored 1.0"
            ),
            "lo_que_el_veredicto_no_dice": (
                "that fixing the order is enough. It is not: see "
                "`desperdicio.si_solo_se_moviera_el_orden`"
            ),
        },
    }


def verifica() -> int:
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    tasa = datos["tasa_de_disparo"]
    problemas = []
    if datos["oportunidades"]["de"] != 840:
        problemas.append("not 840 rows")
    if datos["generaciones"] != 0:
        problemas.append("generations were declared")
    esperado = (tasa["hoy"]["disparos"] - tasa["con_la_confianza_de_logprob"]["disparos"]) / tasa[
        "hoy"
    ]["disparos"]
    if not math.isclose(esperado, datos["desperdicio"]["valor"], abs_tol=1e-4):
        problemas.append("the waste does not follow from the two counts")
    if len(datos["curva_con_logprob"]["puntos"]) != len(REJILLA):
        problemas.append("the curve does not have its ten points")
    if datos["coste"]["coste_en_el_par"]["medido"] is not False:
        problemas.append("the cost in the peer was declared measured")
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        print(
            f"bis-revision: today {tasa['hoy']['disparos']}/{tasa['hoy']['oportunidades']}, "
            f"with the node's score {tasa['con_la_nota_del_nodo']['disparos']}, with log-prob "
            f"{tasa['con_la_confianza_de_logprob']['disparos']}; waste "
            f"{datos['desperdicio']['valor']}"
        )
    return 1 if problemas else 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--mide", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.mide:
        datos = mide()
        SALIDA.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return verifica()


if __name__ == "__main__":
    sys.exit(main())
