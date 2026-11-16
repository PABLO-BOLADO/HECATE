#!/usr/bin/env python
"""T111-T118 · mide tokens/s del mismo motor en CPU y en GPU, intercalado.

# Por que A/B intercalado y no dos sesiones

R3 lo exige y la razon es fisica: la maquina cambia entre sesiones (frecuencia, temperatura, que
haya otra cosa corriendo). Dos series medidas a horas distintas no son dos condiciones, son dos
maquinas. Aqui se arranca el servidor de una variante, se mide, se para, se arranca la otra, se
mide, y se repite cinco veces: A B A B A B A B A B.

# Por que tres cifras y no una

El item `throughput` se alimenta de `suma(tokens)/sum(segundos)`, no de la media de las tasas. Las
dos no coinciden cuando las tareas tienen longitudes distintas, y la que gobierna es la del
artefacto (`_denominador_declarado_antes_de_medir`). Se publican las dos, y la agregada es la que
viaja.

Uso:
    python scripts/velocidad-v99.py --mide          # corre el A/B y escribe el artefacto
    python scripts/velocidad-v99.py --json          # lo mismo, y lo imprime
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "examples" / "velocidad-v99.json"
MODELO = Path("C:/hecate-engines/models/qwen2.5-0.5b-instruct-q4_k_m.gguf")
CONTRATO = RAIZ / "examples" / "instruccion-sistema.txt"

LLAMA = Path("C:/hecate-engines/llama.cpp")
BIN_CPU = LLAMA / "build" / "bin" / "llama-server.exe"
BIN_GPU = LLAMA / "build-gpu" / "bin" / "Release" / "llama-server.exe"
CUDA_RUNTIME = Path(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5\bin\x64")

#: El presupuesto de dispositivo (seccion 5.5), como constantes.
HILOS_DEJA = 4
CAPAS_GPU = 99

#: Cinco corridas por brazo y el mismo orden en los dos: A B A B A.
CORRIDAS = 5
TAREAS = [
    "Explica en dos frases que es un arbol de decision.",
    "Escribe una funcion de Python que sume una lista de enteros.",
    "Que diferencia hay entre latencia y rendimiento? Una frase.",
    "Nombra tres causas de un cuello de botella en memoria.",
    "Resume en una frase que hace un tokenizador BPE.",
]
#: Tokens que se piden por tarea. Corto a proposito: el item mide tasa, no calidad.
TOKENS = 64


def _entorno() -> dict:
    entorno = dict(os.environ)
    if CUDA_RUNTIME.exists():
        entorno["PATH"] = f"{CUDA_RUNTIME};{CUDA_RUNTIME.parent};{entorno.get('PATH', '')}"
    return entorno


def _espera(puerto: int, limite: float = 120.0) -> bool:
    """Espera a que el servidor conteste /health.

    # Por que el `try` va en una funcion propia y no en el bucle

    Un `try` dentro de un bucle paga su coste en cada vuelta, y aqui el bucle dura hasta dos
    minutos sondeando cada medio segundo. La excepcion es lo normal en las primeras vueltas --el
    motor esta cargando el modelo-- asi que la sonda se aisla y el bucle solo pregunta si funciono.
    """
    inicio = time.monotonic()
    while time.monotonic() - inicio < limite:
        if _contesta(puerto):
            return True
        time.sleep(0.5)
    return False


def _contesta(puerto: int) -> bool:
    """Una sola sonda a /health. Devuelve `False` si el servidor aun no escucha."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError):
        return False


def _pide(puerto: int, prompt: str, sistema: str) -> dict:
    """Una peticion a /completion, con su conteo de tokens y su tiempo."""
    cuerpo = json.dumps(
        {
            "prompt": prompt,
            "n_predict": TOKENS,
            "temperature": 0.0,
            "system_prompt": sistema,
            "cache_prompt": False,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    inicio = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=300) as r:
        datos = json.loads(r.read().decode("utf-8"))
    transcurrido = time.perf_counter() - inicio
    uso = datos.get("timings") or {}
    return {
        "tokens": int(uso.get("predicted_n") or datos.get("tokens_predicted") or 0),
        "segundos": float(uso.get("predicted_ms", 0.0)) / 1000.0 or transcurrido,
        "pared_segundos": transcurrido,
    }


def _mide_brazo(
    nombre: str,
    binario: Path,
    puerto: int,
    *,
    capas: int,
    hilos: int,
    sistema: str,
) -> dict:
    """Arranca el servidor, mide las tareas, lo para. Una corrida de un brazo."""
    if not binario.exists():
        return {"brazo": nombre, "error": f"no existe {binario}"}
    orden = [
        str(binario),
        "--model",
        str(MODELO),
        "--n-gpu-layers",
        str(capas),
        "--threads",
        str(hilos),
        "--ctx-size",
        "2048",
        "--port",
        str(puerto),
        "--host",
        "127.0.0.1",
        "--no-warmup",
        "--log-disable",
    ]
    proceso = subprocess.Popen(
        orden,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=_entorno(),
        cwd=str(binario.parent),
    )
    try:
        if not _espera(puerto):
            return {"brazo": nombre, "error": "el servidor no contesto /health en 120 s"}
        muestras = []
        for tarea in TAREAS:
            m = _pide(puerto, tarea, sistema)
            m["tarea"] = tarea[:40]
            muestras.append(m)
        tokens = sum(m["tokens"] for m in muestras)
        segundos = sum(m["segundos"] for m in muestras)
        return {
            "brazo": nombre,
            "capas": capas,
            "hilos": hilos,
            "muestras": muestras,
            "tokens": tokens,
            "segundos": round(segundos, 4),
            "agregado_tokens_por_s": round(tokens / segundos, 4) if segundos else 0.0,
            "media_de_las_tasas": round(
                statistics.fmean(m["tokens"] / m["segundos"] for m in muestras if m["segundos"]), 4
            ),
        }
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proceso.kill()


def main() -> int:
    hilos_totales = os.cpu_count() or 16
    hilos = max(1, hilos_totales - HILOS_DEJA)
    sistema = CONTRATO.read_text(encoding="utf-8").strip() if CONTRATO.exists() else ""

    corridas = []
    for i in range(CORRIDAS):
        # A/B intercalado: las dos variantes en la misma sesion, nunca una sesion por variante.
        a = _mide_brazo("cpu", BIN_CPU, 18100 + i, 0, hilos, sistema)
        b = _mide_brazo("cuda", BIN_GPU, 18200 + i, CAPAS_GPU, hilos, sistema)
        corridas.append({"corrida": i + 1, "cpu": a, "cuda": b})
        print(
            f"  corrida {i + 1}: cpu {a.get('agregado_tokens_por_s', 'error')} | "
            f"cuda {b.get('agregado_tokens_por_s', 'error')} tok/s"
        )

    validas = [
        c
        for c in corridas
        if isinstance(c["cpu"].get("agregado_tokens_por_s"), float)
        and isinstance(c["cuda"].get("agregado_tokens_por_s"), float)
        and c["cpu"]["agregado_tokens_por_s"] > 0
    ]
    if not validas:
        print("  x ninguna corrida produjo las dos cifras", file=sys.stderr)
        return 1

    cpu = [c["cpu"]["agregado_tokens_por_s"] for c in validas]
    cuda = [c["cuda"]["agregado_tokens_por_s"] for c in validas]
    mediana_cpu = statistics.median(cpu)
    mediana_cuda = statistics.median(cuda)
    factor = mediana_cuda / mediana_cpu if mediana_cpu else 0.0

    # El item se alimenta de suma(tokens)/sum(segundos) de las muestras, no de la mediana de las
    # corridas: se publica la agregada de todas las muestras del brazo, que es lo que el artefacto
    # de la ronda 94 declara como su denominador.
    tok_cuda = sum(c["cuda"]["tokens"] for c in validas)
    seg_cuda = sum(c["cuda"]["segundos"] for c in validas)
    agregado = round(tok_cuda / seg_cuda, 4) if seg_cuda else 0.0
    tok_cpu = sum(c["cpu"]["tokens"] for c in validas)
    seg_cpu = sum(c["cpu"]["segundos"] for c in validas)
    agregado_cpu = round(tok_cpu / seg_cpu, 4) if seg_cpu else 0.0

    # La resolucion declarada del instrumento (R126): el rango de las corridas sobre su mediana.
    rango = (max(cuda) - min(cuda)) / mediana_cuda * 100.0 if mediana_cuda else 0.0

    doc = {
        "_about": (
            "Tokens por segundo del mismo motor, mismo modelo y mismas tareas, en CPU y en GPU, "
            "medidos en la misma sesion y alternados. Es lo que P2 pregunta y lo que el item "
            "`throughput` cobra."
        ),
        "_generated_by": "scripts/velocidad-v99.py --mide",
        "ronda": 99,
        "tickets": ["T111", "T112", "T113", "T114", "T115", "T116", "T117", "T118"],
        "fecha": datetime.now(timezone.utc).date().isoformat(),
        "medido_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "backend": "cuda",
        "n_gpu_layers": CAPAS_GPU,
        "vram_disponible_mib": 5050,
        "instrumento": "scripts/velocidad-v99.py (examples/velocidad-v99.json)",
        "generaciones": tok_cuda + tok_cpu,
        "modelo": {
            "fichero": MODELO.name,
            "bytes": MODELO.stat().st_size if MODELO.exists() else None,
            "sha256": "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
        },
        "contrato_de_generacion": {
            "fichero": "examples/instruccion-sistema.txt",
            "bytes": CONTRATO.stat().st_size if CONTRATO.exists() else None,
        },
        "protocolo": {
            "orden": f"{CORRIDAS} corridas alternadas A B A B A (R3)",
            "tareas_por_corrida": len(TAREAS),
            "tokens_por_tarea": TOKENS,
            "temperatura": 0.0,
            "hilos": hilos,
            "hilos_reservados_al_operador": HILOS_DEJA,
            "capas_en_la_tarjeta": CAPAS_GPU,
        },
        "corridas": corridas,
        "cpu": {
            "corridas": cpu,
            "mediana_tokens_por_s": round(mediana_cpu, 4),
            "agregado_tokens_por_s": agregado_cpu,
            "tokens": tok_cpu,
            "segundos": round(seg_cpu, 4),
        },
        "cuda": {
            "corridas": cuda,
            "mediana_tokens_por_s": round(mediana_cuda, 4),
            "agregado_tokens_por_s": agregado,
            "tokens": tok_cuda,
            "segundos": round(seg_cuda, 4),
        },
        "factor": round(factor, 4),
        "factor_que_necesita_el_item": 2.4176,
        "alcanza_para_saturar": factor >= 2.4176,
        "resolucion": {
            "declarada": f"{rango:.2f} % del rango de las corridas de GPU sobre su mediana",
            "delta_minima_detectable_tokens_por_s": round(mediana_cuda * rango / 100.0, 4),
        },
        "veredicto": (
            f"el motor con CUDA hace {factor:.4f}x lo que hace en CPU, sobre las mismas "
            f"{len(TAREAS) * CORRIDAS} peticiones y el mismo modelo"
        ),
        "lo_que_no_movio": {
            "latencia_p50": (
                "saturada en 1,0000 antes de esta ronda (1298,1 ms contra una meta de 1430,0): "
                "el item no tenia nada que ganar y no gano nada"
            ),
            "por_que": (
                "throughput y latencia_p50 son dos lecturas de la misma medida (D99-S4): el "
                "denominador del artefacto es sum(latencia_ms)/1000 de las mismas muestras"
            ),
        },
    }
    SALIDA.write_text(
        json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print()
    print(f"cpu  : mediana {mediana_cpu:.4f} tok/s · agregado {agregado_cpu:.4f}")
    print(f"cuda : mediana {mediana_cuda:.4f} tok/s · agregado {agregado:.4f}")
    print(f"factor: {factor:.4f}x · el item necesita 2,4176x · satura: {factor >= 2.4176}")
    print(f"resolucion declarada: {rango:.2f} %")
    print(f"escrito: {SALIDA.relative_to(RAIZ)}")

    if "--json" in sys.argv[1:]:
        print()
        print(json.dumps(doc, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
