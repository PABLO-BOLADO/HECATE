"""Mide la nota de cada modelo GGUF contra las 140 tareas del banco (ticket D2).

# Por que esto existe

La via D eligio el secundario por **latencia**: `qwen2.5-0.5b` es 3,8 veces mas rapido que el 3B
y por eso se quedo con el papel. La medicion del failover enseno el precio: **perdida de 11,12 %**
de nota, que no cumple el umbral del 10 %.

Elegir el secundario por latencia cuando lo que se mide es **perdida de calidad** es elegir por el
criterio equivocado. Este script mide lo que faltaba: la nota de cada modelo sobre las mismas 140
tareas, con el mismo juez. Con eso la eleccion deja de ser una suposicion.


# Que publica

Por modelo: nota media (coseno contra la referencia), cuantas tareas resuelve con el umbral 0,7, y
la latencia p50. Con eso se puede elegir el secundario por nota y ver cuanto cuesta en velocidad.

# Lo que NO hace

No elige el secundario: publica los numeros. La eleccion va en
`docs/benchmarks/d2-secondary-v41.md`, con la perdida que implica, medida aparte.

Uso::

    .venv\\Scripts\\python.exe scripts/measure-model-quality.py [--tareas 140]
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TAREAS_JSON = RAIZ / "examples" / "judge-tasks.json"
SALIDA = RAIZ / "examples" / "model-quality.json"

LLAMA = Path(r"C:\hecate-engines\llama.cpp\build\bin\llama-server.exe")
MODELOS = Path(r"C:\hecate-engines\models")

#: Los mismos cinco que entran en el inventario y contestan. `SmolLM2-360M` queda fuera porque ya
#: se midio que no responde a `/completion`: incluirlo solo anadiria una fila vacia.
CANDIDATOS = (
    "qwen2.5-3b-instruct-q4_k_m.gguf",
    "qwen2.5-0.5b-instruct-q4_k_m.gguf",
    "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf",
    "SmolLM2-135M-Instruct-Q4_K_M.gguf",
    "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
)

JUEZ = "sentence-transformers/all-MiniLM-L6-v2"
UMBRAL_RESUELVE = 0.7
TOKENS = 64
PLAZO_ARRANQUE_S = 240.0

#: Plantilla de chat de Qwen2.5. Sin ella el modelo **continua el texto** en vez de contestar, y la
#: nota se hunde por el formato: medido, `- Brainly.com profile...` con 0,2239.
PLANTILLA = (
    "<|im_start|>system\nResponde en una sola frase, sin explicar el razonamiento.<|im_end|>\n"
    "<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
)


def puerto_libre(base: int) -> int:
    """Un puerto que nadie este usando."""
    import socket  # noqa: PLC0415 - solo se necesita aqui

    for puerto in range(base, base + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", puerto)) != 0:
                return puerto
    raise SystemExit(f"no hay puerto libre desde {base}")


def esperar_salud(puerto: int, plazo_s: float) -> None:
    """Espera a que `/health` diga `ok`.

    `/health` en llama.cpp significa «modelo cargado», no «grafo caliente»: la primera
    completion puede devolver cero tokens. Eso se resuelve en `sonda`, no aqui.
    """
    limite = time.monotonic() + plazo_s
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2) as r:
                if r.status == 200:
                    return
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(0.3)
    raise SystemExit(f"el modelo no arranco en {plazo_s:.0f} s en el puerto {puerto}")


def sonda(puerto: int, prompt: str, intentos: int = 3) -> tuple[float, str]:
    """Una completion. Devuelve (ms, texto) del ultimo intento que genero."""
    ultimo = 0.0
    for intento in range(intentos):
        cuerpo = json.dumps(
            {"prompt": PLANTILLA.format(prompt=prompt), "n_predict": TOKENS, "temperature": 0.0}
        ).encode("utf-8")
        peticion = urllib.request.Request(
            f"http://127.0.0.1:{puerto}/completion",
            data=cuerpo,
            headers={"Content-Type": "application/json"},
        )
        inicio = time.perf_counter()
        with urllib.request.urlopen(peticion, timeout=180) as respuesta:
            datos = json.loads(respuesta.read())
        ultimo = (time.perf_counter() - inicio) * 1000.0
        texto = str(datos.get("content", ""))
        if texto:
            return ultimo, texto
        if intento + 1 < intentos:
            time.sleep(1.0)
    return ultimo, ""


def cargar_tareas(cuantas: int) -> list[dict]:
    """Las primeras `cuantas` tareas del banco, con su referencia."""
    tareas = json.loads(TAREAS_JSON.read_text(encoding="utf-8"))["tareas"]
    return list(tareas[:cuantas])


def notas(respuestas: list[str], referencias: list[str]) -> list[float]:
    """Coseno entre respuesta y referencia con el juez oficial (ADR 0034)."""
    import numpy as np  # noqa: PLC0415 - solo se necesita cuando hay respuestas
    from sentence_transformers import SentenceTransformer  # noqa: PLC0415

    juez = SentenceTransformer(JUEZ)
    a = juez.encode(respuestas, normalize_embeddings=True)
    b = juez.encode(referencias, normalize_embeddings=True)
    return [float(v) for v in np.sum(a * b, axis=1)]


def medir_modelo(modelo: str, tareas: list[dict]) -> dict:
    """Arranca un modelo, contesta las tareas y devuelve su nota."""
    puerto = puerto_libre(18200)
    proceso = subprocess.Popen(
        [
            str(LLAMA),
            "-m",
            str(MODELOS / modelo),
            "--port",
            str(puerto),
            "-c",
            "2048",
            "-t",
            "8",
            "--no-warmup",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        esperar_salud(puerto, PLAZO_ARRANQUE_S)
        textos, latencias = [], []
        for tarea in tareas:
            ms, texto = sonda(puerto, tarea["prompt"])
            latencias.append(ms)
            textos.append(texto)
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proceso.kill()

    vacias = sum(1 for t in textos if not t)
    pares = notas(textos, [t["referencia"] for t in tareas])
    resueltas = sum(1 for n in pares if n >= UMBRAL_RESUELVE)
    return {
        "modelo": modelo,
        "tareas": len(tareas),
        "respuestas_vacias": vacias,
        "nota": round(statistics.fmean(pares), 4) if pares else 0.0,
        "resueltas": resueltas,
        "resueltas_pct": round(100.0 * resueltas / len(tareas), 2) if tareas else 0.0,
        "p50_ms": round(statistics.median(latencias), 1) if latencias else None,
    }


def main() -> int:
    """Mide cada candidato y publica la tabla."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tareas", type=int, default=140)
    args = parser.parse_args()

    if shutil.which(str(LLAMA)) is None and not LLAMA.is_file():
        sys.exit(f"no esta {LLAMA}: sin motor no hay nota que medir")

    tareas = cargar_tareas(args.tareas)
    filas = []
    for modelo in CANDIDATOS:
        if not (MODELOS / modelo).is_file():
            print(f"  {modelo}: no esta en disco, se omite", file=sys.stderr)
            continue
        print(f"midiendo {modelo} sobre {len(tareas)} tareas...")
        fila = medir_modelo(modelo, tareas)
        filas.append(fila)
        print(
            f"  nota {fila['nota']:.4f} · resueltas {fila['resueltas']}/{fila['tareas']} · "
            f"p50 {fila['p50_ms']} ms · vacias {fila['respuestas_vacias']}"
        )

    filas.sort(key=lambda f: f["nota"], reverse=True)
    registro = {
        "generado_por": "scripts/measure-model-quality.py",
        "juez": JUEZ,
        "umbral_resuelve": UMBRAL_RESUELVE,
        "tokens": TOKENS,
        "modelos": filas,
        "mejor_por_nota": filas[0]["modelo"] if filas else None,
        "nota": (
            "la nota es coseno contra la referencia del banco; un modelo que contesta mal pero con "
            "palabras de la referencia puntua mas alto que uno que contesta bien y corto"
        ),
    }
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nregistro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
