"""The three MoE of the pool on the sealed bank, with the protocol of every earlier cell (T32, T33).

# The protocol is copied, not reinvented (R3)

The same request `scripts/measure-celula-1.5b-v89.py` sends, which is the one that produced the
840 rows of `examples/emergence-raw-v2.json`: the same system text, temperature 0, seed 7,
`max_tokens` 96, context 2048, confidence `exp(mean logprob)`. A row measured here can be put
beside the rows of the dense cells because nothing but the model changed. Correctness is decided
by the same function too: `acierta` of `scripts/measure-pool-v89.py`.

# One engine at a time, one request at a time

Each cell runs in its own `llama-server`, started and stopped by this script, and never two at
once: round 100 measured that two inference processes on this machine give 0,341x of one. The
requests are sequential so that a row's milliseconds mean what they mean in the earlier rows. That
gives up the throughput of requests in flight inside one engine, and it is said here instead of
being left to be discovered.

What differs from the earlier rows and is published with them: the binary is the GPU build, and a
cell declared `gpu` in the pool is offloaded whole (`-ngl 999`). So **accuracy and tokens are
comparable with the dense cells; milliseconds are not**.

# What it writes

`examples/moe-v103-raw.json`: one row per task and cell, the schema of the raw dump plus the
server's own timings. `--analiza` then writes `examples/moe-v103.json`: accuracy in total and by
category, tokens per task, latency with its p95, for the three MoE and for the dense cells of
pool v103 read from the dumps that already exist.

Usage:
    python scripts/moe-v103.py --mide granite-3.0-3b-a800m
    python scripts/moe-v103.py --analiza
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
BINARIO: Final[Path] = Path("C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe")
MODELOS: Final[Path] = Path("C:/hecate-engines/models")
#: The CUDA runtime. Without it in the PATH the GPU build dies silently with
#: `STATUS_DLL_NOT_FOUND` (3221225781): CUDA 13 leaves it in `bin\x64`, outside the system PATH.
#: The same path and the same fix as `scripts/backend-v99.py`.
CUDA_RUNTIME: Final[Path] = Path("C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v13.5/bin/x64")
TAREAS: Final[Path] = RAIZ / "examples" / "judge-tasks.json"
POOL: Final[Path] = RAIZ / "examples" / "pool-v103.json"
CRUDO: Final[Path] = RAIZ / "examples" / "moe-v103-raw.json"
SALIDA: Final[Path] = RAIZ / "examples" / "moe-v103.json"
VOLCADO: Final[Path] = RAIZ / "examples" / "emergence-raw-v2.json"
VOLCADO_15B: Final[Path] = RAIZ / "examples" / "pool-celula-1.5b-v89.json"

PUERTO: Final[int] = 8193
ARRANQUE_S: Final[float] = 600.0
PETICION_S: Final[float] = 600.0
MAX_TOKENS: Final[int] = 96
SISTEMA: Final[str] = "Responde de forma breve y directa."
PROTOCOLO: Final[dict[str, object]] = {
    "system": SISTEMA,
    "temperature": 0.0,
    "seed": 7,
    "max_tokens": MAX_TOKENS,
    "ctx_size": 2048,
    "confianza": "exp(mean logprob)",
    "peticiones": "sequential, one engine at a time",
}

_spec = importlib.util.spec_from_file_location("_pool", RAIZ / "scripts" / "measure-pool-v89.py")
assert _spec is not None
assert _spec.loader is not None
_pool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pool)


def _json(ruta: Path) -> dict[str, object]:
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert isinstance(datos, dict)
    return datos


def _moe() -> dict[str, dict[str, object]]:
    celdas = _json(POOL)["celdas"]
    assert isinstance(celdas, list)
    return {str(c["id"]): c for c in celdas if c["tipo_de_modelo"] == "MoE"}


def _entorno() -> dict[str, str]:
    """The engine's environment, with the CUDA runtime in the `PATH`."""
    entorno = dict(os.environ)
    if CUDA_RUNTIME.exists():
        entorno["PATH"] = f"{CUDA_RUNTIME};{CUDA_RUNTIME.parent};{entorno.get('PATH', '')}"
    return entorno


def arrancar(celula: dict[str, object]) -> subprocess.Popen[bytes]:
    """Starts the server for one cell and waits for `/health`."""
    capas = "999" if celula.get("dispositivo") == "gpu" else "0"
    proceso = subprocess.Popen(
        [
            str(BINARIO),
            "--model",
            str(MODELOS / str(celula["fichero"])),
            "--port",
            str(PUERTO),
            "--ctx-size",
            "2048",
            "--n-predict",
            str(MAX_TOKENS),
            "--parallel",
            "1",
            "-ngl",
            capas,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=_entorno(),
    )
    limite = time.time() + ARRANQUE_S
    while time.time() < limite:
        if proceso.poll() is not None:
            raise SystemExit(f"{celula['id']}: the engine exited with code {proceso.returncode}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/health", timeout=2) as r:
                if r.status == 200:
                    return proceso
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(1.0)
    proceso.kill()
    raise SystemExit(f"{celula['id']} did not start in {ARRANQUE_S:.0f} s")


def preguntar(prompt: str) -> dict[str, object]:
    """The request of `measure-celula-1.5b-v89.py`, parameter by parameter."""
    cuerpo = json.dumps(
        {
            "messages": [
                {"role": "system", "content": SISTEMA},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": MAX_TOKENS,
            "temperature": 0.0,
            "seed": 7,
            "stream": False,
            "logprobs": True,
            "top_logprobs": 1,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{PUERTO}/v1/chat/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(peticion, timeout=PETICION_S) as respuesta:
        datos = json.loads(respuesta.read().decode("utf-8"))
    eleccion = datos["choices"][0]
    tokens = (eleccion.get("logprobs") or {}).get("content") or []
    if not tokens:
        raise RuntimeError("no logprobs: there is no confidence signal")
    media = sum(float(t["logprob"]) for t in tokens) / len(tokens)
    tiempos = datos.get("timings") or {}
    return {
        "respuesta": str(eleccion["message"]["content"]),
        "confianza": round(math.exp(media), 6),
        "tokens": int(datos.get("usage", {}).get("completion_tokens", len(tokens))),
        "prompt_ms": tiempos.get("prompt_ms"),
        "tokens_por_segundo": tiempos.get("predicted_per_second"),
    }


def mide(identificador: str) -> int:
    celula = _moe().get(identificador)
    if celula is None:
        raise SystemExit(f"`{identificador}` is not a MoE of the pool: {', '.join(_moe())}")
    tareas = _json(TAREAS)["tareas"]
    assert isinstance(tareas, list)
    crudo = _json(CRUDO) if CRUDO.exists() else {"filas": [], "celdas": {}}
    previas = crudo["filas"]
    assert isinstance(previas, list)
    if any(fila["celda"] == identificador for fila in previas):
        raise SystemExit(f"`{identificador}` is already measured: a cell is not measured twice")
    proceso = arrancar(celula)
    filas: list[dict[str, object]] = []
    errores: list[str] = []
    inicio_total = time.perf_counter()
    try:
        for i, tarea in enumerate(tareas, 1):
            inicio = time.perf_counter()
            try:
                medida = preguntar(str(tarea["prompt"]))
            except (urllib.error.URLError, TimeoutError, RuntimeError, ValueError) as error:
                errores.append(f"{tarea['id']}: {type(error).__name__}: {error}")
                continue
            medida["ms"] = round((time.perf_counter() - inicio) * 1000.0, 1)
            filas.append({"tarea": tarea["id"], "celda": identificador, **medida})
            if i % 20 == 0:
                print(f"  {identificador} {i}/{len(tareas)}", flush=True)
    finally:
        if proceso.poll() is None:
            proceso.terminate()
            try:
                proceso.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proceso.kill()
    celdas = crudo["celdas"]
    assert isinstance(celdas, dict)
    celdas[identificador] = {
        "fichero": celula["fichero"],
        "dispositivo": celula.get("dispositivo"),
        "capas_en_gpu": "999" if celula.get("dispositivo") == "gpu" else "0",
        "generaciones": len(filas),
        "errores": errores,
        "segundos": round(time.perf_counter() - inicio_total, 1),
    }
    crudo.update(
        {
            "_about": "T32: one row per task and MoE cell, with the protocol of the earlier "
            "cells. Accuracy and tokens are comparable with them; milliseconds are not "
            "(GPU build, offload declared per cell)",
            "_generated_by": "python scripts/moe-v103.py --mide <cell>",
            "binario": BINARIO.as_posix(),
            "protocolo": PROTOCOLO,
            "filas": [*previas, *filas],
        }
    )
    CRUDO.write_text(
        json.dumps(crudo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"{identificador}: {len(filas)} rows, {len(errores)} errors")
    return 0 if not errores else 1


def _percentil(valores: list[float], q: float) -> float:
    ordenados = sorted(valores)
    posicion = max(0, math.ceil(q * len(ordenados)) - 1)
    return ordenados[posicion]


def _resumen(filas: list[dict[str, object]], tareas: dict[str, dict[str, object]]) -> dict:
    por_categoria: dict[str, list[bool]] = {}
    for fila in filas:
        tarea = tareas[str(fila["tarea"])]
        acierto = bool(_pool.acierta(str(fila["respuesta"]), str(tarea.get("referencia") or "")))
        por_categoria.setdefault(str(tarea["categoria"]), []).append(acierto)
    aciertos = sum(sum(v) for v in por_categoria.values())
    ms = [float(str(fila["ms"])) for fila in filas]
    tokens = [int(str(fila["tokens"])) for fila in filas]
    return {
        "n": len(filas),
        "aciertos": aciertos,
        "acierto": round(aciertos / len(filas), 4),
        "por_categoria": {
            categoria: {"n": len(v), "aciertos": sum(v), "acierto": round(sum(v) / len(v), 4)}
            for categoria, v in sorted(por_categoria.items())
        },
        "tokens_por_tarea": round(sum(tokens) / len(tokens), 2),
        "ms_p50": round(_percentil(ms, 0.5), 1),
        "ms_p95": round(_percentil(ms, 0.95), 1),
    }


def analiza() -> int:
    lista = _json(TAREAS)["tareas"]
    assert isinstance(lista, list)
    tareas = {str(t["id"]): t for t in lista}
    crudo = _json(CRUDO)
    filas = crudo["filas"]
    assert isinstance(filas, list)
    volcado = _json(VOLCADO)["filas"]
    assert isinstance(volcado, list)
    quince = _json(VOLCADO_15B)["filas"]
    assert isinstance(quince, list)
    densas = {
        "llama-3.2-3b": ("examples/emergence-raw-v2.json", volcado),
        "smollm2-135m": ("examples/emergence-raw-v2.json", volcado),
        "qwen2.5-coder-1.5b": ("examples/pool-celula-1.5b-v89.json", quince),
    }
    celulas: dict[str, dict[str, object]] = {}
    for identificador, (fuente, origen) in densas.items():
        propias = [fila for fila in origen if fila["celda"] == identificador]
        celulas[identificador] = {
            **_resumen(propias, tareas),
            "tipo": "densa",
            "fuente": fuente,
            "medida_en": "an earlier round, CPU build: its milliseconds are not comparable",
        }
    for identificador in _moe():
        propias = [fila for fila in filas if fila["celda"] == identificador]
        if not propias:
            continue
        ttft = [float(f["prompt_ms"]) for f in propias if f.get("prompt_ms") is not None]
        celulas[identificador] = {
            **_resumen(propias, tareas),
            "tipo": "MoE",
            "fuente": "examples/moe-v103-raw.json",
            "prompt_ms_p50": round(_percentil(ttft, 0.5), 1) if ttft else None,
            "prompt_ms_p95": round(_percentil(ttft, 0.95), 1) if ttft else None,
            "que_es_prompt_ms": "the server's own time to process the prompt, before the "
            "first generated token; the protocol does not stream, so no client-side time to "
            "first token exists",
        }
    medidas = [i for i in _moe() if i in celulas]
    mejor = max(celulas, key=lambda i: (float(str(celulas[i]["acierto"])), i))
    suelo = float(str(celulas["smollm2-135m"]["acierto"]))
    techo = float(str(celulas["llama-3.2-3b"]["acierto"]))
    superan = [i for i in medidas if float(str(celulas[i]["acierto"])) > suelo]
    cerca = [i for i in medidas if techo - float(str(celulas[i]["acierto"])) < 0.03]
    datos = {
        "_about": "T32/T33: the MoE of pool v103 on the sealed bank, beside the dense cells. "
        "The best cell is recomputed with the pool as it is, never read from a fixed figure",
        "_generated_by": "python scripts/moe-v103.py --analiza",
        "ronda": "103-bis",
        "generaciones": sum(1 for fila in filas if fila["celda"] in medidas),
        "banco": {"tareas": len(tareas), "fuente": "examples/judge-tasks.json"},
        "instrumento": "`acierta` of scripts/measure-pool-v89.py, the same for every cell",
        "protocolo": crudo.get("protocolo"),
        "celulas": celulas,
        "moe_medidas": medidas,
        "mejor_celula": mejor,
        "por_que_es_la_mejor": f"highest accuracy on the {len(tareas)} tasks among the cells "
        "of pool v103 that generate text and have been measured",
        "celulas_sin_medir": "the VLM, the remote cell, SAM, LAM and LCM have not answered "
        "the bank: they are not in this comparison and are not counted as worse",
        "p5": {
            "superan_a_smollm2_135m": superan,
            "a_menos_de_3_puntos_de_llama_3_2_3b": cerca,
            "se_cumple": len(superan) >= 2 and len(cerca) >= 1,
            "completa": len(medidas) == len(_moe()),
        },
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    for identificador, celula in celulas.items():
        print(f"  {identificador:24s} {celula['aciertos']}/{celula['n']}  {celula['acierto']}")
    print(f"best cell: {mejor}; P5 holds: {datos['p5']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--mide", metavar="CELL", help="measure one MoE on the 140 tasks")
    modo.add_argument("--analiza", action="store_true", help="write examples/moe-v103.json")
    args = parser.parse_args()
    return mide(args.mide) if args.mide else analiza()


if __name__ == "__main__":
    sys.exit(main())
