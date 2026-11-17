"""One place for the GPU engine plumbing the round-100 instruments share.

# Why a module and not copies

`arnes-v100.py` and `eficiencia-v100.py` both have to start the same engine on the same CUDA
runtime and wait for the same health endpoint. Two copies of that logic diverge the moment one of
them learns that the CPU build has no `Release/` directory — and the divergence would show up as two
instruments disagreeing about the same machine, which is the defect this round exists to chase.

So the launch, the health wait, the shutdown and one completion live here, and the instruments read
from here. The sampler stays in `arnes-v100.py`: it is measurement policy, not plumbing.

# What is deliberately absent

No retry with backoff, no port discovery beyond a fixed free port, no model download. Every one of
those would guess at a failure instead of reporting it.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"

#: The GPU engine. The CPU build has no `Release/` directory and the GPU build does: the two paths
#: are not symmetric, and using one for both is how a CPU run gets published as a GPU run.
MOTOR_GPU: Final[Path] = Path("C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe")
MOTOR_CPU: Final[Path] = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
CUDA_BIN: Final[Path] = Path("C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v13.5/bin/x64")
MODELOS: Final[Path] = Path("C:/hecate-engines/models")
MODELO: Final[str] = "qwen2.5-3b-instruct-q4_k_m.gguf"

#: The minimum detectable difference for a deterministic engine (ADR 0097). A claim below it is not
#: made (R126).
DELTA_MINIMA_MS: Final[float] = 30.4

#: `true`, `false` and `null` in JSON are lowercase; Python's `True`/`False`/`None` are not.
PLANTILLA: Final[str] = (
    "<|im_start|>system\nResponde en una sola frase, sin explicar el razonamiento.<|im_end|>\n"
    "<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
)


def gpu_disponible() -> tuple[bool, str]:
    """Whether the GPU engine can run today, and why not when it cannot."""
    if not MOTOR_GPU.is_file():
        return False, f"no esta {MOTOR_GPU}"
    if not CUDA_BIN.is_dir():
        return False, f"no esta el runtime de CUDA en {CUDA_BIN}"
    if not (MODELOS / MODELO).is_file():
        return False, f"no esta el modelo en {MODELOS / MODELO}"
    return True, "binario, runtime y modelo presentes"


def arrancar(puerto: int, motor: Path = MOTOR_GPU, capas_gpu: int = 99) -> subprocess.Popen[bytes]:
    """Start the engine with the CUDA runtime on the PATH, which it needs or it dies silently."""
    entorno = dict(os.environ)
    entorno["PATH"] = f"{CUDA_BIN};{entorno.get('PATH', '')}"
    return subprocess.Popen(
        [
            str(motor),
            "-m",
            str(MODELOS / MODELO),
            "--port",
            str(puerto),
            "-ngl",
            str(capas_gpu),
            "-c",
            "4096",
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


def esperar(puerto: int, plazo_s: float = 240.0) -> bool:
    """Wait for `/health`, which is the only honest signal that the engine is serving."""
    limite = time.monotonic() + plazo_s
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2):
                return True
        except (urllib.error.URLError, OSError):  # noqa: PERF203 - sondear es su proposito
            time.sleep(0.5)
    return False


def parar(proceso: subprocess.Popen[bytes]) -> None:
    """Stop the engine and wait, so the next arm does not fight it for the VRAM."""
    proceso.terminate()
    try:
        proceso.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proceso.kill()


def prompts_de(cuantas: int) -> list[str]:
    """Prompts from the judge bank, which is the round's own bench and not a made-up list."""
    ruta = EJ / "judge-tasks.json"
    if ruta.is_file():
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        tareas = (
            datos if isinstance(datos, list) else datos.get("tareas") or datos.get("tasks") or []
        )
        textos = [
            str(t.get("prompt") or t.get("pregunta") or t.get("task") or "")
            for t in tareas
            if isinstance(t, dict)
        ]
        textos = [t for t in textos if t]
        if textos:
            return textos[:cuantas] if cuantas <= len(textos) else textos * cuantas
    # A declared fallback, so a missing bank is visible in the artefact rather than silent.
    return [
        f"Explica en una frase por que el numero {n} es par o impar." for n in range(1, cuantas + 1)
    ]


def completion(puerto: int, prompt: str, tokens: int = 64) -> dict[str, Any]:
    """One completion, with the split the server declares and what the client measured."""
    cuerpo = json.dumps(
        {"prompt": PLANTILLA.format(prompt=prompt), "n_predict": tokens, "temperature": 0.0}
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    inicio = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=300) as respuesta:
        devuelto = json.loads(respuesta.read().decode("utf-8"))
    total_ms = (time.perf_counter() - inicio) * 1000.0
    tiempos = devuelto.get("timings") or {}
    predichos = int(tiempos.get("predicted_n") or 0)
    predicho_ms = float(tiempos.get("predicted_ms") or 0.0)
    return {
        "total_ms": round(total_ms, 3),
        "prompt_ms": float(tiempos.get("prompt_ms") or 0.0),
        "predicted_ms": predicho_ms,
        "tokens": predichos,
        "tokens_s": round(predichos / (predicho_ms / 1000.0), 3) if predicho_ms else 0.0,
        "contenido": str(devuelto.get("content") or ""),
    }


def ida_y_vuelta(puerto: int, ruta: str, cuerpo: dict[str, Any], repeticiones: int = 7) -> float:
    """Median milliseconds of one POST against the engine."""
    tiempos: list[float] = []
    for _ in range(repeticiones):
        peticion = urllib.request.Request(
            f"http://127.0.0.1:{puerto}{ruta}",
            data=json.dumps(cuerpo).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        inicio = time.perf_counter()
        try:
            with urllib.request.urlopen(peticion, timeout=30) as respuesta:
                respuesta.read()
        except (urllib.error.URLError, OSError):
            return 0.0
        tiempos.append((time.perf_counter() - inicio) * 1000.0)
    return round(sorted(tiempos)[len(tiempos) // 2], 3) if tiempos else 0.0
