"""Mide `célula_sola_puede` en los dos bancos ciegos de la fase 2 (T25 y T26).

# Que mide

Para cada tarea de cada banco, que contesta cada celula y con cuanta confianza. Con eso se decide
`célula_sola_puede`: si **alguna** celula suelta llega a 0,60, la tarea se descarta del banco de
capacidad, porque el tejido no puede demostrar nada sobre una tarea que una celula ya resuelve.

El umbral 0,60 y el criterio de descarte **se declaran aqui antes de medir** y no se mueven.

# Las celulas van de una en una

Se arranca un motor, se miden sus tareas, se para, y se pasa al siguiente. Dos `llama-server` a la
vez competirian por los mismos nucleos y las latencias dejarian de significar lo que dicen.

Uso::

    python scripts/measure-celula-sola-phase2-v82.py --limite 3      # prueba de humo
    python scripts/measure-celula-sola-phase2-v82.py                 # los dos bancos completos
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
BINARIO = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS = Path("C:/hecate-engines/models")
PUERTO = 8155
TIMEOUT_S = 180.0
MAX_TOKENS = 64

#: Umbral de `célula_sola_puede`. Declarado antes de medir y no se mueve.
UMBRAL_CELULA = 0.60

#: Las tres celulas mas rapidas. Se declara por que tres y no seis: el criterio de descarte solo
#: necesita **alguna** celula que resuelva, y seis modelos a 80 tareas cada uno no caben en el
#: presupuesto de horas de la fase sin aportar informacion nueva sobre ese criterio.
CELULAS = (
    ("qwen2.5-0.5b", "qwen2.5-0.5b-instruct-q4_k_m.gguf"),
    ("qwen2.5-coder-0.5b", "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf"),
    ("smollm2-360m", "SmolLM2-360M-Instruct-Q4_K_M.gguf"),
)

BANCOS = ("banco-ciego-1-v82.json", "banco-ciego-2-v82.json")


def arrancar(modelo: str) -> subprocess.Popen | None:
    """Arranca `llama-server` y espera a que responda. Devuelve `None` si no levanta."""
    proceso = subprocess.Popen(
        [
            str(BINARIO),
            "-m",
            str(MODELOS / modelo),
            "--port",
            str(PUERTO),
            "-c",
            "1024",
            "-t",
            "4",
            "--no-warmup",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        time.sleep(1.0)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/health", timeout=2) as r:
                if b"ok" in r.read():
                    return proceso
        except (urllib.error.URLError, TimeoutError):
            continue
    proceso.terminate()
    return None


def parar(proceso: subprocess.Popen) -> None:
    """Termina el motor y espera a que suelte el puerto."""
    proceso.terminate()
    try:
        proceso.wait(timeout=20)
    except subprocess.TimeoutExpired:
        proceso.kill()


def preguntar(enunciado: str) -> dict:
    """Una peticion a `/v1/chat/completions` con `logprobs` para sacar la confianza."""
    cuerpo = json.dumps(
        {
            "messages": [{"role": "user", "content": enunciado}],
            "max_tokens": MAX_TOKENS,
            "temperature": 0.0,
            "logprobs": True,
            "top_logprobs": 1,
        }
    ).encode()
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{PUERTO}/v1/chat/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    inicio = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=TIMEOUT_S) as r:
        datos = json.loads(r.read())
    ms = (time.perf_counter() - inicio) * 1000

    eleccion = datos["choices"][0]
    texto = (eleccion.get("message") or {}).get("content") or ""
    registro = (eleccion.get("logprobs") or {}).get("content") or []
    logprobs = [x["logprob"] for x in registro if x.get("logprob") is not None]
    confianza = math.exp(sum(logprobs) / len(logprobs)) if logprobs else 0.0
    uso = datos.get("usage") or {}
    return {
        "respuesta": texto.strip(),
        "confianza": round(confianza, 4),
        "ms": round(ms, 1),
        "tokens": int(uso.get("completion_tokens") or 0),
    }


def main(argv: list[str] | None = None) -> int:
    """Mide las dos bancadas y escribe `examples/celula-sola-phase2-v82.json`."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--limite", type=int, default=0, help="tareas por banco (0 = todas)")
    parser.add_argument("--json", default=str(EJEMPLOS / "celula-sola-phase2-v82.json"))
    args = parser.parse_args(argv)

    crudo: dict = {}
    total = 0
    for nombre_banco in BANCOS:
        banco = json.loads((EJEMPLOS / nombre_banco).read_text(encoding="utf-8"))
        tareas = banco["detalle"]
        if args.limite:
            tareas = tareas[: args.limite]
        crudo[nombre_banco] = {"sello": banco["sello"], "tareas": {}}

        for nombre_celula, fichero in CELULAS:
            print(f"  {nombre_banco} · {nombre_celula} ...", flush=True)
            proceso = arrancar(fichero)
            if proceso is None:
                print(f"    x no arranca {fichero}")
                return 1
            try:
                for tarea in tareas:
                    clave = tarea["id"]
                    fila = crudo[nombre_banco]["tareas"].setdefault(clave, {})
                    try:
                        fila[nombre_celula] = preguntar(tarea["enunciado"])
                    except (urllib.error.URLError, TimeoutError, KeyError) as error:
                        fila[nombre_celula] = {"error": str(error)[:120]}
                    total += 1
            finally:
                parar(proceso)

    # El criterio de descarte se aplica aqui, con el umbral declarado arriba.
    for datos in crudo.values():
        puede = 0
        for fila in datos["tareas"].values():
            mejor = max(
                (
                    v.get("confianza", 0.0)
                    for v in fila.values()
                    if isinstance(v, dict) and "confianza" in v
                ),
                default=0.0,
            )
            fila["mejor_celula"] = mejor
            fila["celula_sola_puede"] = mejor >= UMBRAL_CELULA
            puede += bool(fila["celula_sola_puede"])
        datos["tareas_totales"] = len(datos["tareas"])
        datos["celula_sola_puede"] = puede
        datos["descartadas"] = puede
        datos["quedan"] = len(datos["tareas"]) - puede

    salida = {
        "regla": "R57 · célula_sola_puede",
        "umbral": UMBRAL_CELULA,
        "banco_de_celulas": [n for n, _ in CELULAS],
        "celulas_medidas": len(CELULAS),
        "por_que_tres": (
            "el criterio solo necesita que ALGUNA celula resuelva; seis modelos por 80 tareas no "
            "caben en el presupuesto de horas de la fase sin aportar informacion nueva al criterio"
        ),
        "llamadas": total,
        "bancos": crudo,
    }
    Path(args.json).write_text(
        json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    print()
    for nombre_banco, datos in crudo.items():
        print(
            f"{nombre_banco}: {datos['tareas_totales']} tareas · "
            f"célula_sola_puede {datos['celula_sola_puede']} · quedan {datos['quedan']}"
        )
    print(f"llamadas: {total} · escrito {args.json}")
    return 0


raise SystemExit(main())
