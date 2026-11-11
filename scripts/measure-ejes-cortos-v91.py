"""Genera las respuestas cortas del banco ciego y re-mide los ejes con ellas (T55-T58, R144).

# Por que existe

La fase 5 pregunta si los cuatro ejes siguen midiendo lo mismo cuando las respuestas son **cortas**.
Las 420 respuestas cortas de la fase 2 viven en el banco de 140 tareas del juez; los ejes se miden
`ciego-1-v82.json` (80 tareas). Reutilizar el volcado seria **cambiar de banco**, que es lo que el
prompt prohibe: un numero que sube al cambiar de banco no es un numero que sube.
# Que genera, y por que solo dos celulas

R140: el tamano de la consulta lo decide el tejido, y el tejido consulta **dos** celulas desde la
ronda 90. Se generan las dos mejores del pool (`llama-3.2-3b` 0,7270 y `qwen2.5-coder-1.5b` 0,6419),
que son las que el pool pondria primeras. Generar las siete para consultar dos gastaria 5x para
tirar el 71 %.

El **router** no se re-mide: es la primera celula del orden y sus 80 respuestas ya estan dentro de
80 de `llama-3.2-3b`.

# Presupuesto (declarado en `docs/operations/presupuesto-generacion-v91.md` §12)

    80 tareas x 2 celulas                    = 160
    calentamiento 3 x 2 celulas              =   6
    ----------------------------------------------
    total                                    = 166

Uso::

    python scripts/measure-ejes-cortos-v91.py --seco
    python scripts/measure-ejes-cortos-v91.py
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
MODELOS = Path("C:/hecate-engines/models")
SERVIDOR = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")

#: Las dos celulas del tejido, por orden de nota en el pool. La primera es el router.
CELULAS: tuple[tuple[str, str], ...] = (
    ("llama-3.2-3b", "Llama-3.2-3B-Instruct-Q4_K_M.gguf"),
    ("qwen2.5-coder-1.5b", "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"),
)

#: La instruccion del formato corto. Es **la misma** de la fase 2, para que el delta se pueda
#: atribuir al formato y no a la redaccion (R138).
SISTEMA = "Responde solo con la respuesta final. Sin explicaciones, sin pasos intermedios."

MAX_TOKENS = 64
SEMILLA = 7
CALENTAMIENTO = 3


def puerto_libre() -> int:
    """Un puerto que el sistema acaba de darnos, cerrado antes de usarlo (ADR 0152)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def arrancar(puerto: int, modelo: str) -> subprocess.Popen:
    """Arranca `llama-server` con el modelo de la celula."""
    return subprocess.Popen(
        [
            str(SERVIDOR),
            "--model",
            str(MODELOS / modelo),
            "--port",
            str(puerto),
            "--host",
            "127.0.0.1",
            "--ctx-size",
            "2048",
            "--threads",
            str(max(1, (os.cpu_count() or 4) // 2)),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def esperar(puerto: int, plazo_s: float = 180.0) -> bool:
    """Espera a que `/health` conteste."""
    fin = time.monotonic() + plazo_s
    while time.monotonic() < fin:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(1.0)
    return False


def generar(puerto: int, prompt: str) -> dict[str, object]:
    """Una generacion por `/v1/chat/completions`, con texto, tokens, milisegundos y confianza."""
    cuerpo = json.dumps(
        {
            "messages": [
                {"role": "system", "content": SISTEMA},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": MAX_TOKENS,
            "temperature": 0.0,
            "seed": SEMILLA,
            "stream": False,
            "logprobs": True,
            "top_logprobs": 1,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/v1/chat/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    arranque = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=300) as r:
        datos = json.loads(r.read().decode("utf-8"))
    ms = (time.perf_counter() - arranque) * 1000.0
    eleccion = (datos.get("choices") or [{}])[0]
    contenido = eleccion.get("message", {}).get("content", "")
    tokens = int((datos.get("usage") or {}).get("completion_tokens") or 0)
    confianza = _confianza(eleccion.get("logprobs") or {})
    return {
        "respuesta": str(contenido).strip(),
        "tokens": tokens,
        "ms": round(ms, 1),
        "confianza": confianza,
    }


def _confianza(logprobs: dict) -> float:
    """La probabilidad media del token elegido, exponenciada de los logprobs.

    Es la misma magnitud que el volcado de la ronda 82 guardaba como `confianza`: si aqui se usara
    otra, el juez de tres componentes ponderaria distinto y la comparacion no valdria (R123).
    """
    valores: list[float] = []
    for item in logprobs.get("content") or []:
        elegido = item.get("logprob")
        if elegido is not None:
            valores.append(float(elegido))
    if not valores:
        return 0.5
    return round(
        min(1.0, max(0.0, statistics.fmean(valores) and 2.718281828 ** statistics.fmean(valores))),
        6,
    )


def main(argv: list[str] | None = None) -> int:
    """Genera las 166 respuestas y escribe el volcado del banco ciego en formato corto."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seco", action="store_true", help="solo el plan, sin arrancar nada")
    parser.add_argument(
        "--compuestas",
        action="store_true",
        help="T59: banco compuesto con respuestas cortas (244 gen, declarado sin ejecutar)",
    )
    args = parser.parse_args(argv)

    banco = json.loads((EJEMPLOS / "ciego-1-v82.json").read_text(encoding="utf-8"))
    tareas = banco["detalle"]

    if args.seco:
        total = len(tareas) * len(CELULAS) + CALENTAMIENTO * len(CELULAS)
        print(f"presupuesto de la fase 5: {total} generaciones")
        for nombre, modelo in CELULAS:
            print(f"  {nombre:20s} {len(tareas)} tareas · {modelo}")
        print(f"  calentamiento: {CALENTAMIENTO} por celula")
        print("  declarado sin ejecutar (V90-4, T59, banco compuesto): 244 generaciones")
        print("    .venv/Scripts/python.exe scripts/measure-ejes-cortos-v91.py --compuestas")
        return 0

    if args.compuestas:
        print(
            "T59 no se ejecuta en esta ronda: son 244 generaciones sobre el banco compuesto y el\n"
            "presupuesto esta declarado, no ejecutado (R124, `propuesta_con_ADR`).",
            file=sys.stderr,
        )
        return 3

    if not SERVIDOR.is_file():
        print(f"x falta el servidor: {SERVIDOR}", file=sys.stderr)
        return 2

    respuestas: dict[str, dict[str, dict[str, object]]] = {n: {} for n, _ in CELULAS}
    for nombre, modelo in CELULAS:
        puerto = puerto_libre()
        proceso = arrancar(puerto, modelo)
        try:
            if not esperar(puerto):
                print(f"x {nombre} no contesto /health", file=sys.stderr)
                return 1
            primera = str(tareas[0]["prompt"])
            for _ in range(CALENTAMIENTO):
                generar(puerto, primera)
            for indice, tarea in enumerate(tareas, start=1):
                respuestas[nombre][str(tarea["id"])] = generar(puerto, str(tarea["prompt"]))
                if indice % 10 == 0 or indice == len(tareas):
                    media = statistics.fmean(
                        float(f["tokens"]) for f in respuestas[nombre].values()
                    )
                    print(
                        f"  {nombre:20s} [{indice:3d}/{len(tareas)}] tokens={media:6.2f}",
                        flush=True,
                    )
                    _escribir(respuestas, tareas, completo=False)
        finally:
            proceso.terminate()
            try:
                proceso.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proceso.kill()

    destino = _escribir(respuestas, tareas, completo=True)
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


def _escribir(
    respuestas: dict[str, dict[str, dict[str, object]]],
    tareas: list[dict],
    *,
    completo: bool,
) -> Path:
    """Escribe el volcado. Se llama tras cada bloque, no solo al final."""
    artefacto = {
        "generado_por": "scripts/measure-ejes-cortos-v91.py",
        "reglas": "R47, R92, R123, R124, R140, R144",
        "banco": "examples/ciego-1-v82.json",
        "tareas": len(tareas),
        "formato": "corto",
        "mensaje_de_sistema": SISTEMA,
        "max_tokens": MAX_TOKENS,
        "semilla": SEMILLA,
        "calentamiento": CALENTAMIENTO,
        "celulas": [n for n, _ in CELULAS],
        "completo": completo,
        "respuestas": respuestas,
        "metadatos_de_tarea": {
            str(t["id"]): {
                "categoria": t.get("categoria"),
                "referencia": t.get("referencia"),
                "keywords": t.get("keywords") or [],
            }
            for t in tareas
        },
    }
    destino = EJEMPLOS / "ejes-cortos-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destino


if __name__ == "__main__":
    sys.exit(main())
