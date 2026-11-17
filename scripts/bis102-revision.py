"""The review layer's thresholds, justified against the distribution they cut (R199, R200).

Layer 5 of the bus asks another cell to review an answer of low confidence. Until prompt 102-bis
it compared the constant 0.5 with the absolute threshold 0.7, so it fired on every answer. A
threshold has to be a point of the distribution of the signal it is compared with, and say which.

This script scores the 840 answers that exist since round 79 (`examples/emergence-raw-v2.json`)
with the two signals the review can read, with **zero generations**:

* `nota` — the node's own `quality_score`: the embedding judge against the task's reference;
* `confianza` — `exp(mean token log-probability)`, stored in the dump.

For each it publishes the distribution (every fifth percentile), the threshold at the declared
percentile, and the fire rate that threshold implies on the bank next to the fire rate of the
old rule. `crates/core/hecate-node/tests/umbral.rs` reads this file: the constants in
`cableado.rs` have to be the values written here.

The percentile is `PERCENTIL`. The prompt asks for the value round 102 measures on its curve;
that value did not exist when this was written, so the median is used and marked provisional.

Usage:
    python scripts/bis102-revision.py --escribe
    python scripts/bis102-revision.py --verifica
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "bis102-revision.json"
VOLCADO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"
SIDECAR: Final[Path] = RAIZ / "scripts" / "embedding_judge_sidecar.py"
CABLEADO: Final[Path] = RAIZ / "crates/core/hecate-node/src/cableado.rs"

sys.path.insert(0, str(RAIZ / "python"))

#: The percentile of each signal below which an answer is sent to review. Provisional.
PERCENTIL: Final[int] = 50
#: The rule before prompt 102-bis: the constant 0.5 against the absolute 0.7.
UMBRAL_ANTERIOR: Final[float] = 0.7
CONFIANZA_ANTERIOR: Final[float] = 0.5


def percentil(valores: list[float], p: float) -> float:
    """Nearest-rank percentile: the smallest value with at least `p` % of the data at or below."""
    ordenados = sorted(valores)
    return ordenados[max(0, math.ceil(p / 100.0 * len(ordenados)) - 1)]


def puntuar_con_el_juez(pares: list[tuple[str, str]]) -> tuple[list[float], str]:
    """One batch to the real embedding sidecar, over its binary protocol. Nothing is generated."""
    entorno = dict(os.environ)
    entorno.update(
        {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "TOKENIZERS_PARALLELISM": "false"}
    )
    proceso = subprocess.Popen(
        [sys.executable, str(SIDECAR)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=entorno
    )
    assert proceso.stdin is not None
    assert proceso.stdout is not None
    entrada, salida = proceso.stdin, proceso.stdout

    def leer() -> bytes:
        estado, longitud = struct.unpack(">BI", salida.read(5))
        cuerpo = salida.read(longitud)
        if estado != 0:
            raise RuntimeError(f"the sidecar answered an error: {cuerpo[:200]!r}")
        return cuerpo

    try:
        entrada.write(bytes([1]))
        entrada.flush()
        modelo = leer().decode("utf-8")
        peticion = bytearray([2]) + struct.pack(">I", len(pares))
        for respuesta, referencia in pares:
            for parte in (respuesta, referencia):
                crudo = parte.encode("utf-8")
                peticion += struct.pack(">I", len(crudo)) + crudo
        entrada.write(bytes(peticion))
        entrada.flush()
        cuerpo = leer()
        cuantos = struct.unpack(">I", cuerpo[:4])[0]
        notas = [struct.unpack(">d", cuerpo[4 + 8 * i : 12 + 8 * i])[0] for i in range(cuantos)]
        entrada.write(bytes([0]))
        entrada.flush()
    finally:
        proceso.kill()
    return [min(1.0, max(0.0, n)) for n in notas], modelo


def senal(nombre: str, valores: list[float], resueltas: list[bool]) -> dict[str, Any]:
    """The distribution of one signal, its threshold, and what the threshold does on the bank."""
    umbral = percentil(valores, PERCENTIL)
    dispara = [v < umbral for v in valores]
    sin_revisar = [r for d, r in zip(dispara, resueltas, strict=True) if not d]
    revisadas = [r for d, r in zip(dispara, resueltas, strict=True) if d]
    return {
        "senal": nombre,
        "n": len(valores),
        "media": round(sum(valores) / len(valores), 4),
        "percentiles": {str(p): round(percentil(valores, p), 6) for p in range(5, 100, 5)},
        "percentil_del_umbral": PERCENTIL,
        "umbral": round(umbral, 6),
        "regla": "an answer is sent to review when its signal is strictly below the threshold",
        "tasa_de_disparo": {
            "disparos": sum(dispara),
            "oportunidades": len(valores),
            "valor": round(sum(dispara) / len(valores), 4),
        },
        "de_las_revisadas_no_resueltas": {
            "cuantas": sum(1 for r in revisadas if not r),
            "de": len(revisadas),
        },
        "de_las_no_revisadas_no_resueltas": {
            "cuantas": sum(1 for r in sin_revisar if not r),
            "de": len(sin_revisar),
        },
        "donde_cae_el_umbral_anterior": {
            "umbral": UMBRAL_ANTERIOR,
            "percentil": round(100.0 * sum(v < UMBRAL_ANTERIOR for v in valores) / len(valores), 1),
            "lectura": "the share of the bank the old absolute threshold would have sent to review",
        },
    }


def constantes_del_codigo() -> dict[str, float]:
    """The review constants as `cableado.rs` declares them, read from the source (R159)."""
    fuente = CABLEADO.read_text(encoding="utf-8")
    return {
        nombre: float(valor.replace("_", ""))
        for nombre, valor in re.findall(
            r"pub const (UMBRAL_REVISION\w*): f64 = ([0-9._]+);", fuente
        )
    }


def escribe() -> dict[str, Any]:
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    filas = json.loads(VOLCADO.read_text(encoding="utf-8"))["filas"]
    notas, modelo = puntuar_con_el_juez(
        [(f["respuesta"], tareas[f["tarea"]]["referencia"]) for f in filas]
    )
    juez = TaskJudge()
    resueltas = [
        bool(
            juez.puntuar_una(
                tarea=str(f["tarea"]),
                respuesta=str(f["respuesta"]),
                referencia=str(tareas[f["tarea"]]["referencia"]),
                keywords=list(tareas[f["tarea"]]["keywords"]),
            ).nota
            >= juez.umbral
        )
        for f in filas
    ]
    confianzas = [float(f["confianza"]) for f in filas]
    return {
        "generado_por": "scripts/bis102-revision.py",
        "documento": "PROMPT 102-BIS · T19 and T21",
        "generaciones": 0,
        "fuente": "examples/emergence-raw-v2.json x examples/judge-tasks.json, 840 answers",
        "juez_de_la_nota": modelo,
        "resueltas": sum(resueltas),
        "percentil_provisional": {
            "valor": PERCENTIL,
            "por_que_provisional": (
                "the prompt asks for the value round 102 measures on its curve, which did not "
                "exist when this was written. The median is a declared stand-in: it reviews the "
                "worse half of the bank. Replacing it is one constant here and two in cableado.rs"
            ),
        },
        "antes": {
            "regla": "the constant 0.5 compared with the absolute threshold 0.7",
            "tasa_de_disparo": {"disparos": len(filas), "oportunidades": len(filas), "valor": 1.0},
            "peticiones_enviadas": 0,
        },
        "nota": senal("the node's quality_score (embedding judge)", notas, resueltas),
        "confianza": senal("exp(mean token log-probability)", confianzas, resueltas),
        "que_lee_la_revision": (
            "the node's own score when it scored the answer; otherwise the engine's confidence; "
            "with neither, there is no signal and the layer does not fire, and counts it"
        ),
        "constantes_en_cableado_rs": constantes_del_codigo(),
    }


def verifica() -> int:
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    problemas = []
    if datos["nota"]["n"] != 840 or datos["confianza"]["n"] != 840:
        problemas.append("not 840 rows")
    if datos["generaciones"] != 0:
        problemas.append("generations were declared")
    codigo = constantes_del_codigo()
    for constante, clave in (
        ("UMBRAL_REVISION_NOTA", "nota"),
        ("UMBRAL_REVISION_CONFIANZA", "confianza"),
    ):
        if constante not in codigo:
            problemas.append(f"{constante} is not declared in cableado.rs")
        elif abs(codigo[constante] - datos[clave]["umbral"]) > 1e-6:
            problemas.append(
                f"{constante} is {codigo[constante]} in the code and {datos[clave]['umbral']} here"
            )
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        print(
            f"bis102-revision: P{datos['nota']['percentil_del_umbral']} of the score "
            f"{datos['nota']['umbral']} (fires {datos['nota']['tasa_de_disparo']['valor']}), of "
            f"the confidence {datos['confianza']['umbral']} "
            f"(fires {datos['confianza']['tasa_de_disparo']['valor']}); before 1.0"
        )
    return 1 if problemas else 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--escribe", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.escribe:
        datos = escribe()
        SALIDA.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return verifica()


if __name__ == "__main__":
    sys.exit(main())
