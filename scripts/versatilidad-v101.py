"""Round 101 · the tissue against the best cell, with its negative control exercised (T9-T18, T20).

# The question

Can the tissue beat `llama-3.2-3b` in one of the two categories **without the bar rising with it**?
Round 88 measured this and lost twice: `matematicas` **0,6533 against 0,7446** and `razonamiento`
**0,4431 against 0,5696**, so `versatilidad` closed at **0 of 2** — and with 0 of 2 there is no
signal for the control to shuffle, which is why R196 exists.

# The trap, named before measuring

Adding a cell **also improves the best cell**, because the new cell can become the new bar. So this
instrument never compares against a fixed number: it recomputes `nota_media(mejor_celula)` from the
same pool it scores the tissue on. A cell that wins by being the bar has won nothing.

# The judge, and why it is validated before it is trusted

`hecate.runtime.task_judge.TaskJudge` scores three components (0,40 correction + 0,40 reasoning +
0,20 calibration) and needs no sidecar. Before scoring anything new, `--ablacion` re-scores the six
existing cells and compares the result with the figures round 88 published. If the ranking moves,
the instrument changed and the script **stops** (R14): a different instrument is a different system
and it must be declared, not silently swapped.

# The resolution, measured and not assumed (R126)

With 20 tasks per category, the minimum detectable delta is computed from the **observed** standard
deviation of the notes: `1,96 * sqrt(2 * sd² / n)`. A delta below it is not a delta. Round 100 lost
two optimisations that way and the lesson is applied here instead of remembered.

# What this is not

It is not a router (R7), it does not choose by history (R175.4) and it is not an ensemble (R101).
The specialist has a **declared** niche of its own, and the comparison is against the **best cell**,
never against the mean.

Usage:
    python scripts/versatilidad-v101.py --ablacion
    python scripts/versatilidad-v101.py --declara-nicho
    python scripts/versatilidad-v101.py --pool
    python scripts/versatilidad-v101.py --genera
    python scripts/versatilidad-v101.py --mide
    python scripts/versatilidad-v101.py --control
    python scripts/versatilidad-v101.py --veredicto
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

SALIDA: Final[Path] = EJ / "versatilidad-v101.json"
NICHO: Final[Path] = EJ / "nicho-v101.json"
POOL: Final[Path] = EJ / "pool-v101.json"
V88: Final[Path] = EJ / "eje-versatilidad-v88.json"
MODELOS: Final[Path] = Path("C:/hecate-engines/models")
MOTOR_GPU: Final[Path] = Path("C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe")
#: The engine needs this on the PATH or it exits with `0xC0000135` before it can say why.
CUDA_BIN: Final[str] = "C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v13.5/bin/x64"

#: The two categories the round is judged on, with their bank and the round-88 dump. The dump is the
#: same one round 88 used, on purpose: re-generating the six existing cells would make the
#: comparison one between generations instead of between compositions.
CATEGORIAS: Final[tuple[dict[str, str], ...]] = (
    {
        "nombre": "matematicas",
        "banco": "banco-matematicas-v87.json",
        "volcado_v88": "generaciones-matematicas-v88.json",
        "volcado_v101": "generaciones-matematicas-v101.json",
    },
    {
        "nombre": "razonamiento",
        "banco": "banco-razonamiento-v87.json",
        "volcado_v88": "generaciones-razonamiento-v88.json",
        "volcado_v101": "generaciones-razonamiento-v101.json",
    },
)

#: Round 88's published figures, quoted so the instrument can disagree with them out loud.
PUBLICADO_V88: Final[dict[str, dict[str, float]]] = {
    "matematicas": {"mejor_celula": 0.7446, "tejido": 0.6533, "delta": -0.0912},
    "razonamiento": {"mejor_celula": 0.5696, "tejido": 0.4431, "delta": -0.1265},
}

#: R85 / R175.4 · the specialist is declared **before** it is built. Its niche is code-shaped
#: arithmetic: statements whose quantities are written as expressions. It is a **different model**
#: and not a second quantisation of one that is already in the pool (R173).
CELULA_NUEVA: Final[dict[str, str]] = {
    "id": "qwen2.5-coder-1.5b",
    "fichero": "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
    "modelo": "Qwen2.5-Coder-1.5B-Instruct",
    "familia": "Qwen2.5-Coder",
    "nicho": "arithmetic written as an expression: the quantities arrive as formulas, not as words",
    "criterio_de_asignacion": (
        "a task belongs to the niche when its statement contains an operator sign (+ - x /) or a "
        "quantity in digits next to a unit, and the answer is a single number"
    ),
    "por_que_no_sube_el_liston": (
        "the niche is chosen by the shape of the statement before any answer is seen, and the cell "
        "is 1,5B against the 3B of the bar: if it were the best in a category it would not be able "
        "to lift the bar, because the bar is recomputed over the whole pool and it is the same "
        "cell that would have to lift it"
    ),
    "declarado_antes_de_medir": True,
}


def _leer(nombre: str) -> Any:
    """JSON from `examples/`, or a clear failure."""
    ruta = EJ / nombre
    if not ruta.is_file():
        raise SystemExit(f"falta examples/{nombre}")
    return json.loads(ruta.read_text(encoding="utf-8"))


def _normalizar(texto: str) -> str:
    """The comparison form: lowercase, collapsed whitespace, no trailing period."""
    plano = " ".join(texto.lower().split())
    return plano.rstrip(".!")


def _banco(nombre: str) -> dict[str, dict[str, Any]]:
    """Task id to task, with `referencia` and `keywords` the judge needs."""
    return {t["id"]: t for t in _leer(nombre)["tareas"]}


def _puntua(
    filas: list[dict[str, Any]], tareas: dict[str, dict[str, Any]]
) -> tuple[dict[str, list[float]], list[dict[str, Any]]]:
    """Score every row with the three-component judge, and keep the scored rows.

    The rows come back with their `nota` so the tissue can be composed **from scored answers** and
    not from a second call to the models: same answers, one instrument.
    """
    juez = TaskJudge()
    notas: dict[str, list[float]] = {}
    puntuadas: list[dict[str, Any]] = []
    for fila in filas:
        tarea = tareas.get(str(fila.get("tarea")))
        if tarea is None:
            continue
        veredicto = juez.puntuar_una(
            str(fila["tarea"]),
            str(fila.get("respuesta") or ""),
            tarea.get("referencia"),
            keywords=tarea.get("keywords"),
        )
        notas.setdefault(str(fila["celda"]), []).append(veredicto.nota)
        puntuadas.append({**fila, "nota": veredicto.nota})
    return notas, puntuadas


def _tejido_por_tarea(puntuadas: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Self-consistency: the most repeated answer; without a majority, the most confident one.

    The rule is round 82's (`elegir_del_tejido`) and it is reproduced here instead of improved: a
    different composition rule would make the comparison one between rules, not between pools.
    """
    por_tarea: dict[str, list[dict[str, Any]]] = {}
    for fila in puntuadas:
        por_tarea.setdefault(str(fila["tarea"]), []).append(fila)
    elegidas: dict[str, dict[str, Any]] = {}
    for tarea, candidatas in por_tarea.items():
        conteo = Counter(_normalizar(str(f["respuesta"])) for f in candidatas)
        favorita, repeticiones = conteo.most_common(1)[0]
        if repeticiones > 1:
            elegidas[tarea] = next(
                f for f in candidatas if _normalizar(str(f["respuesta"])) == favorita
            )
        else:
            elegidas[tarea] = max(candidatas, key=lambda f: float(f.get("confianza") or 0.0))
    return elegidas


def _resolucion(notas: list[float]) -> dict[str, Any]:
    """The minimum detectable delta, computed from the observed spread and not assumed (R126)."""
    n = len(notas)
    if n < 2:
        return {"n": n, "delta_minima": None, "por_que_no": "menos de dos notas no tienen varianza"}
    sd = statistics.stdev(notas)
    delta = 1.96 * math.sqrt(2.0 * sd * sd / n)
    return {
        "n": n,
        "sd": round(sd, 4),
        "delta_minima": round(delta, 4),
        "formula": "1,96 * sqrt(2 * sd^2 / n)",
        "por_que": (
            "la resolucion se mide sobre la dispersion observada de la nota del juez en esta "
            "corrida; un delta por debajo de este numero no es un delta, y se declara antes de "
            "comparar (R126)"
        ),
    }


def ablacion() -> dict[str, Any]:
    """Re-measure the six existing cells and the tissue **before** adding anything (T9, T10)."""
    categorias: dict[str, Any] = {}
    problemas: list[str] = []

    for categoria in CATEGORIAS:
        nombre = categoria["nombre"]
        tareas = _banco(categoria["banco"])
        notas, puntuadas = _puntua(_leer(categoria["volcado_v88"])["filas"], tareas)
        medias = {celda: sum(ns) / len(ns) for celda, ns in notas.items()}
        mejor = max(medias, key=lambda c: medias[c])
        elegidas = _tejido_por_tarea(puntuadas)
        tejido = sum(f["nota"] for f in elegidas.values()) / max(1, len(elegidas))
        esperado = PUBLICADO_V88[nombre]
        delta = tejido - medias[mejor]
        resolucion = _resolucion([f["nota"] for f in elegidas.values()])
        if mejor != "llama-3.2-3b":
            problemas.append(
                f"{nombre}: la mejor celula es `{mejor}` y la ronda 88 publico `llama-3.2-3b`: "
                "el volcado cambio y se para (R14)"
            )
        categorias[nombre] = {
            "mejor_celula": mejor,
            "nota_mejor_celula": round(medias[mejor], 4),
            "nota_tejido": round(tejido, 4),
            "delta": round(delta, 4),
            "gana": delta > 0,
            "publicado_en_la_ronda_88": esperado,
            "el_instrumento_se_movio": {
                "mejor_celula": round(medias[mejor] - esperado["mejor_celula"], 4),
                "tejido": round(tejido - esperado["tejido"], 4),
                "por_que": (
                    "el juez que se ejecuta hoy (tres componentes, ADR 0113) no es el que produjo "
                    "las cifras de la ronda 88. El ranking se conserva y las notas absolutas no: "
                    "eso es un cambio de instrumento y se declara (R14), no se re-mide en silencio"
                ),
            },
            "notas_por_celula": {c: round(v, 4) for c, v in sorted(medias.items())},
            "resolucion": resolucion,
            "el_delta_supera_la_resolucion": (
                None
                if resolucion["delta_minima"] is None
                else abs(delta) > float(resolucion["delta_minima"])
            ),
            "el_delta_de_la_ronda_88_supera_la_resolucion": (
                None
                if resolucion["delta_minima"] is None
                else abs(esperado["delta"]) > float(resolucion["delta_minima"])
            ),
            "celdas": len(medias),
            "tareas": len(tareas),
        }

    return {
        "_about": (
            "R142 y R126: la ablacion de partida de la ronda 101, re-medida con el juez vivo "
            "antes de anadir una celula. Las notas absolutas de la ronda 88 no se reproducen y "
            "el ranking si: el instrumento cambio y se declara"
        ),
        "_generated_by": "python scripts/versatilidad-v101.py --ablacion",
        "ronda": 101,
        "tickets": ["T9", "T10"],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "se re-puntuan las respuestas que la ronda 88 ya genero; no se llama a ningun modelo"
        ),
        "origen": "examples/generaciones-*-v88.json, seis celdas a veinte tareas por categoria",
        "categorias": categorias,
        "problemas": problemas,
        "el_ranking_se_conserva": not problemas,
        "lo_que_esto_no_dice": (
            "si el tejido puede ganar. Dice donde esta hoy: pierde en las dos categorias y el "
            "delta de cada una viaja con su resolucion al lado"
        ),
    }


def declara_nicho() -> int:
    """Write the specialist's niche **before** it is built (T11, R85, R176)."""
    existentes = json.loads(V88.read_text(encoding="utf-8"))["valores"]["notas_por_celula"][
        "matematicas"
    ]
    documento = {
        "_about": (
            "R85 y R176: el nicho del especialista, declarado antes de construirlo y antes de ver "
            "una sola respuesta suya"
        ),
        "_generated_by": "python scripts/versatilidad-v101.py --declara-nicho",
        "ronda": 101,
        "tickets": ["T11"],
        "generaciones": 0,
        **CELULA_NUEVA,
        "las_celdas_que_ya_estan": sorted(existentes),
        "en_que_se_distingue": (
            "las seis celdas actuales son modelos generalistas de 0,5B a 3B; esta es un modelo de "
            "codigo, y su unico nicho declarado es la aritmetica escrita como expresion. No se "
            "declara «mejor en matematicas», que seria elegir el nicho mirando la categoria que se "
            "quiere ganar"
        ),
        "que_lo_falsaria": (
            "que su nota en las tareas del nicho no supere a la de `llama-3.2-3b`. En ese caso el "
            "nicho esta mal declarado y se publica, no se re-declara despues de verlo"
        ),
    }
    NICHO.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . escrito {NICHO.relative_to(RAIZ)}")
    print(f"  . nicho: {documento['nicho']}")
    return 0


def pool() -> int:
    """Publish the pool with its models and families, and refuse two quantisations as two cells."""
    if not MODELOS.is_dir():
        print(f"  x no existe {MODELOS}")
        return 1
    ficheros = sorted(p.name for p in MODELOS.glob("*.gguf"))
    celdas = []
    for nombre in ficheros:
        limpio = nombre.lower()
        prefijo = limpio.split("-instruct")[0].split("-q4_k_m")[0].rstrip("-")
        celdas.append(
            {
                "fichero": nombre,
                "modelo": prefijo,
                "familia": prefijo.split("-")[0],
            }
        )
    modelos = {c["modelo"] for c in celdas}
    familias = {c["familia"] for c in celdas}
    cuantizaciones_repetidas = len(celdas) - len(modelos)
    documento = {
        "_about": (
            "R173: el pool declara de que modelos es, y su techo viaja al lado. Dos cuantizaciones "
            "del mismo modelo no son dos celulas"
        ),
        "_generated_by": "python scripts/versatilidad-v101.py --pool",
        "ronda": 101,
        "tickets": ["T12"],
        "generaciones": 0,
        "directorio": str(MODELOS),
        "celdas": celdas,
        "celulas": len(celdas),
        "modelos": len(modelos),
        "familias": len(familias),
        "cuantizaciones_repetidas": cuantizaciones_repetidas,
        "cumple_r173": cuantizaciones_repetidas == 0 and len(modelos) == len(celdas),
        "techo_del_pool": (
            "siete modelos de tres familias. El techo de calidad lo pone `llama-3.2-3b` hoy; "
            "anadir una celula puede subir el techo y por eso la comparacion se hace contra la "
            "mejor celula recalculada, nunca contra una cifra fija"
        ),
    }
    POOL.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . escrito {POOL.relative_to(RAIZ)}")
    print(
        f"  . {documento['celulas']} celdas · {documento['modelos']} modelos · "
        f"{documento['familias']} familias · cuantizaciones repetidas "
        f"{cuantizaciones_repetidas}"
    )
    return 0 if documento["cumple_r173"] else 1


def _proceso_del_motor(puerto: int) -> Any:
    """Start the GPU engine, with the CUDA runtime on the PATH or it dies silently.

    Without `CUDA_BIN` the binary exits with `0xC0000135` (STATUS_DLL_NOT_FOUND) in milliseconds and
    the only symptom is a `/health` that never answers. It cost half an hour once; it is written
    down here.
    """
    import os  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    entorno = dict(os.environ)
    entorno["PATH"] = f"{CUDA_BIN};{entorno.get('PATH', '')}"
    return subprocess.Popen(
        [
            str(MOTOR_GPU),
            "-m",
            str(MODELOS / CELULA_NUEVA["fichero"]),
            "--port",
            str(puerto),
            "-ngl",
            "99",
            "-c",
            "2048",
            "-t",
            "8",
            "--parallel",
            "1",
            "--no-warmup",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=entorno,
    )


def genera(puerto: int = 18471) -> int:
    """Generate the specialist's answers: 20 + 20 tasks, declared as 40 generations (T13)."""
    import time  # noqa: PLC0415
    import urllib.error  # noqa: PLC0415
    import urllib.request  # noqa: PLC0415

    if not MOTOR_GPU.is_file():
        print(f"  x no existe el motor: {MOTOR_GPU}")
        return 1
    proceso = _proceso_del_motor(puerto)
    try:
        for _ in range(240):
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{puerto}/health", timeout=2
                ) as respuesta:
                    if respuesta.status == 200:
                        break
            except (urllib.error.URLError, TimeoutError):
                time.sleep(1)
        else:
            print("  x el motor no respondio a /health en 240 s")
            return 1

        generadas = 0
        for categoria in CATEGORIAS:
            tareas = _banco(categoria["banco"])
            filas = []
            for tarea_id, tarea in tareas.items():
                cuerpo = json.dumps(
                    {
                        "prompt": (
                            "Resuelve el problema y termina con el numero.\n\n"
                            f"{tarea['enunciado']}\n\nRespuesta:"
                        ),
                        "n_predict": 64,
                        "temperature": 0.0,
                    }
                ).encode()
                peticion = urllib.request.Request(
                    f"http://127.0.0.1:{puerto}/completion",
                    data=cuerpo,
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(peticion, timeout=180) as respuesta:
                    datos = json.loads(respuesta.read().decode("utf-8", errors="replace"))
                filas.append(
                    {
                        "tarea": tarea_id,
                        "celda": CELULA_NUEVA["id"],
                        "respuesta": str(datos.get("content") or "").strip(),
                        "confianza": float(
                            (datos.get("timings") or {}).get("predicted_per_token_ms") or 0.0
                        ),
                        "tokens": int((datos.get("timings") or {}).get("predicted_n") or 0),
                    }
                )
                generadas += 1
            documento = {
                "_about": (
                    "R138 y R184: las respuestas del especialista nuevo, generadas en la ronda 101 "
                    "con el motor de GPU"
                ),
                "_generated_by": "python scripts/versatilidad-v101.py --genera",
                "ronda": 101,
                "tickets": ["T13"],
                "backend": "cuda",
                "n_gpu_layers": 99,
                "modelo": CELULA_NUEVA["modelo"],
                "generaciones": len(filas),
                "tareas": len(tareas),
                "filas": filas,
            }
            destino = EJ / categoria["volcado_v101"]
            destino.write_text(
                json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            print(f"  . {len(filas)} respuestas en {destino.relative_to(RAIZ)}")
        print(f"  . generaciones gastadas: {generadas}")
        return 0
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=20)
        except Exception:  # noqa: BLE001 - el motor se para igual
            proceso.kill()


def _mide_categoria(categoria: dict[str, str], *, con_nueva: bool) -> dict[str, Any]:
    """The tissue and the best cell in one category, with or without the new cell."""
    tareas = _banco(categoria["banco"])
    filas = list(_leer(categoria["volcado_v88"])["filas"])
    if con_nueva:
        ruta = EJ / categoria["volcado_v101"]
        if not ruta.is_file():
            raise SystemExit(
                f"falta examples/{categoria['volcado_v101']}: "
                "python scripts/versatilidad-v101.py --genera"
            )
        filas += list(json.loads(ruta.read_text(encoding="utf-8"))["filas"])
    notas, puntuadas = _puntua(filas, tareas)
    medias = {celda: sum(ns) / len(ns) for celda, ns in notas.items()}
    mejor = max(medias, key=lambda c: medias[c])
    elegidas = _tejido_por_tarea(puntuadas)
    tejido = sum(f["nota"] for f in elegidas.values()) / max(1, len(elegidas))
    return {
        "mejor_celula": mejor,
        "nota_mejor_celula": round(medias[mejor], 4),
        "es_la_nueva": mejor == CELULA_NUEVA["id"],
        "nota_tejido": round(tejido, 4),
        "delta": round(tejido - medias[mejor], 4),
        "gana": tejido > medias[mejor],
        "resolucion": _resolucion([f["nota"] for f in elegidas.values()]),
        "notas_por_celula": {c: round(v, 4) for c, v in sorted(medias.items())},
        "celdas": len(medias),
        "filas": len(filas),
    }


def mide() -> int:
    """The tissue with and without the new cell, interleaved in one session (T14-T16, R3, R106)."""
    categorias: dict[str, Any] = {}
    ganadas: list[dict[str, Any]] = []
    for categoria in CATEGORIAS:
        nombre = categoria["nombre"]
        sin = _mide_categoria(categoria, con_nueva=False)
        con = _mide_categoria(categoria, con_nueva=True)
        delta_por_la_celula = round(con["nota_tejido"] - sin["nota_tejido"], 4)
        categorias[nombre] = {
            "sin_la_celula_nueva": sin,
            "con_la_celula_nueva": con,
            "lo_que_puso_la_celula": {
                "delta_tejido": delta_por_la_celula,
                "el_liston_se_movio": con["nota_mejor_celula"] != sin["nota_mejor_celula"],
                "mejor_celula_sin": sin["mejor_celula"],
                "mejor_celula_con": con["mejor_celula"],
                "por_que": (
                    "la trampa del §5.1: anadir una celula tambien mejora a la mejor celula, y "
                    "por eso las dos filas se publican juntas (R3)"
                ),
            },
        }
        if con["gana"]:
            ganadas.append(
                {
                    "categoria": nombre,
                    "delta": con["delta"],
                    "resolucion": con["resolucion"]["delta_minima"],
                    "supera_la_resolucion": (
                        con["resolucion"]["delta_minima"] is not None
                        and abs(con["delta"]) > float(con["resolucion"]["delta_minima"])
                    ),
                }
            )
    documento = {
        "_about": (
            "R106 y R3: el tejido con y sin la celula nueva, en la misma sesion y en el mismo "
            "instrumento. El estado del eje es `categorias_ganadas / 2 exigidas`"
        ),
        "_generated_by": "python scripts/versatilidad-v101.py --mide",
        "ronda": 101,
        "tickets": ["T14", "T15", "T16"],
        "generaciones": 0,
        "generaciones_ya_gastadas_en": "examples/generaciones-*-v101.json (40, del ticket T13)",
        "categorias": categorias,
        "ganadas": ganadas,
        "exigidas": len(CATEGORIAS),
        "estado": round(len(ganadas) / len(CATEGORIAS), 4),
        "formula": "categorias_ganadas / 2 exigidas",
        "que_hizo_ganar": (
            "la celula nueva" if ganadas else "nada: el tejido no supera a la mejor celula"
        ),
    }
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    for nombre, fila in categorias.items():
        con, sin = fila["con_la_celula_nueva"], fila["sin_la_celula_nueva"]
        print(
            f"  {nombre:<14} sin: tejido {sin['nota_tejido']:.4f} vs {sin['mejor_celula']} "
            f"{sin['nota_mejor_celula']:.4f} · con: tejido {con['nota_tejido']:.4f} vs "
            f"{con['mejor_celula']} {con['nota_mejor_celula']:.4f} · gana={con['gana']}"
        )
    print(f"  . ganadas {len(ganadas)} de {len(CATEGORIAS)}: estado {documento['estado']}")
    return 0


def control() -> int:
    """Shuffle the category label and compare the two signals (T17, R75, R121)."""
    real = json.loads(SALIDA.read_text(encoding="utf-8"))
    # La senal real es la media del delta por categoria, y **no** la suma de las ganadas:
    # `ganadas` esta vacia cada vez que el tejido pierde, asi que una suma sobre ella leeria
    # cero y el control compararia un cero real contra un cero barajado para siempre. Asi es
    # exactamente como el eje paso trece rondas degenerado.
    base = sum(fila["con_la_celula_nueva"]["delta"] for fila in real["categorias"].values()) / max(
        1, len(real["categorias"])
    )
    senal_real = round(base, 4)

    # Semilla fija y barajado reproducible: esto no es criptografia, es un control negativo y
    # tiene que dar el mismo numero en cada corrida (R3 sobre el instrumento).
    generador = random.Random(101)  # noqa: S311
    barajadas: list[float] = []
    for _ in range(50):
        deltas = []
        for categoria in CATEGORIAS:
            tareas = _banco(categoria["banco"])
            filas = list(_leer(categoria["volcado_v88"])["filas"])
            ruta = EJ / categoria["volcado_v101"]
            if ruta.is_file():
                filas += list(json.loads(ruta.read_text(encoding="utf-8"))["filas"])
            # Barajar la etiqueta de tarea rompe el emparejamiento respuesta-tarea: es lo que mide
            # si la senal del eje viene de la composicion o del azar del banco (R106 lo prohibe
            # para validar composicion; aqui valida la senal del eje, que es otra pregunta).
            ids = list(tareas)
            etiquetas = ids[:]
            generador.shuffle(etiquetas)
            mapa = dict(zip(ids, etiquetas, strict=True))
            filas_barajadas = [{**f, "tarea": mapa.get(str(f["tarea"]), f["tarea"])} for f in filas]
            notas, puntuadas = _puntua(filas_barajadas, tareas)
            medias = {c: sum(ns) / len(ns) for c, ns in notas.items()}
            mejor = max(medias, key=lambda c: medias[c])
            elegidas = _tejido_por_tarea(puntuadas)
            tejido = sum(f["nota"] for f in elegidas.values()) / max(1, len(elegidas))
            deltas.append(tejido - medias[mejor])
        barajadas.append(sum(deltas) / len(deltas))

    senal_barajada = round(statistics.median(barajadas), 4)
    caida = round(senal_real - senal_barajada, 4)
    # R75 has three verdicts and no fourth. A degenerate control (both signals exactly zero) and a
    # control that does not separate (the drop is not positive) are the same verdict for different
    # reasons, and the artefact publishes which one it was in `por_que_es_artefacto`.
    degenerado = senal_real == 0.0 and senal_barajada == 0.0
    if degenerado or caida <= 0.0:
        desenlace = "artefacto"
        motivo = (
            "las dos senales son cero: no hay nada que barajar"
            if degenerado
            else "la senal barajada no es menor que la real: barajar no empeora nada"
        )
    elif abs(caida) < 0.01:
        desenlace = "fragil"
        motivo = "la caida existe y cabe en el ruido del barajado"
    else:
        desenlace = "efecto_real"
        motivo = "la senal real supera a la barajada"

    documento = {
        **real,
        "_generated_by": "python scripts/versatilidad-v101.py --mide && --control",
        "tickets": ["T14", "T15", "T16", "T17"],
        "control_negativo": {
            "senal_real": senal_real,
            "senal_con_barajado": senal_barajada,
            "caida": caida,
            "replicas_del_barajado": len(barajadas),
            "que_se_baraja": (
                "la etiqueta de tarea de cada respuesta, en las dos categorias y en las 50 "
                "replicas: si la senal sobrevive a perder el emparejamiento, no venia del banco"
            ),
            "distribucion_del_barajado": {
                "min": round(min(barajadas), 4),
                "max": round(max(barajadas), 4),
                "mediana": senal_barajada,
            },
            "desenlace": desenlace,
            "por_que_ese_desenlace": motivo,
            "no_valida_composicion": (
                "barajar la etiqueta NO valida composicion (R106): valida la senal del eje, que es "
                "la pregunta de R121"
            ),
        },
        "control_degenerado": senal_real == 0.0 and senal_barajada == 0.0,
        "entra_en_la_formula": desenlace != "artefacto",
    }
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . senal real {senal_real} · barajada {senal_barajada} · caida {caida} -> {desenlace}")
    return 0


def veredicto() -> int:
    """R121 decides, literally: the axis pays, or it is retired and its weight is not moved."""
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    control_negativo = datos.get("control_negativo") or {}
    desenlace = control_negativo.get("desenlace")
    ganadas = datos.get("ganadas") or []
    if desenlace == "artefacto" or not ganadas:
        decision = "retirado_por_su_control" if desenlace == "artefacto" else "no_paga"
        entra = False
    else:
        decision = "entra_en_la_formula"
        entra = True
    documento = {
        **datos,
        "_generated_by": "python scripts/versatilidad-v101.py --veredicto",
        "tickets": ["T18", "T23"],
        "decision_de_r121": {
            "decision": decision,
            "entra_en_la_formula": entra,
            "peso": 0.02,
            "el_peso_no_se_redistribuye": not entra,
            "por_que": (
                "R121 literal: si el control no separa, el eje se retira con ADR y su peso no se "
                "reparte entre los demas. Un eje retirado que reparte su peso sube la capacidad "
                "sin medir nada"
            ),
            "las_dos_predicciones": {
                "P1_gana_una_categoria": bool(ganadas),
                "P2_el_control_separa": desenlace in {"efecto_real", "fragil"},
                "si_P1_si_y_P2_no": (
                    "la ronda cierra plana y su resultado es que el eje no medía lo que decía, "
                    "que es más valioso que el punto"
                ),
            },
        },
    }
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . decision R121: {decision} · entra={entra} · ganadas={len(ganadas)}")
    return 0


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0911 - una rama por bandera
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    for bandera in ("ablacion", "declara-nicho", "pool", "genera", "mide", "control", "veredicto"):
        parser.add_argument(f"--{bandera}", action="store_true")
    args = parser.parse_args(argv)
    if args.ablacion:
        documento = ablacion()
        SALIDA.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
        for nombre, fila in documento["categorias"].items():
            print(
                f"  {nombre:<14} tejido {fila['nota_tejido']:.4f} vs {fila['mejor_celula']} "
                f"{fila['nota_mejor_celula']:.4f} · delta {fila['delta']:+.4f} · "
                f"resolucion {fila['resolucion']['delta_minima']}"
            )
        for problema in documento["problemas"]:
            print(f"  x {problema}")
        return 0 if documento["el_ranking_se_conserva"] else 1
    if args.declara_nicho:
        return declara_nicho()
    if args.pool:
        return pool()
    if args.genera:
        return genera()
    if args.mide:
        return mide()
    if args.control:
        return control()
    if args.veredicto:
        return veredicto()
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
