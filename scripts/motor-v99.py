"""What the engine is, where it lives and with which backend, measured and not quoted (T8, R180).

# Why this is a measurement and not a ficha

`docs/benchmarks/llama-cpp-setup.md` says the backend is **CPU**, and it is right — but a document
is not a probe. This script runs the binary, asks it which devices it sees, asks `nvidia-smi` what
the machine has, and publishes both literal outputs beside the derived conclusion. If the two ever
disagree, the artifact shows the disagreement instead of hiding it behind a summary.

# What R180 asks for and this artifact already carries

Every speed figure must declare `backend`, `n_gpu_layers` and the available VRAM, because two
numbers from two machines are the same number otherwise. Today the answer is `cpu` / `0` /
`6113 MiB`, and it travels in `declaracion_r180` so that phase 3 has a before to compare against.

Usage::

    python scripts/motor-v99.py --estado     # writes examples/motor-v99.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EJEMPLOS = ROOT / "examples"
SALIDA = EJEMPLOS / "motor-v99.json"

#: Where the build lives, as the round's own ficha records it.
BINARIO = Path(r"C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")

#: Where the GGUFs live.
MODELOS = Path(r"C:/hecate-engines/models")

#: The model the ficha pins, and the only one this ticket hashes: T14 hashes the whole pool.
PINNEADO = "qwen2.5-0.5b-instruct-q4_k_m.gguf"


def _ejecuta(argumentos: list[str], timeout: int = 60) -> dict[str, Any]:
    """Run a command and keep its exit code and its literal output."""
    try:
        hecho = subprocess.run(
            argumentos,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"error": str(error), "salida": "", "codigo": None}
    return {
        "salida": (hecho.stdout or hecho.stderr or "").strip(),
        "codigo": hecho.returncode,
    }


def _binario() -> dict[str, Any]:
    """The binary: its size, its version line and the commit baked into it."""
    if not BINARIO.is_file():
        return {"ruta": str(BINARIO), "existe": False}
    version = _ejecuta([str(BINARIO), "--version"])
    commit = re.search(r"commit ([0-9a-f]{7,40})", version["salida"])
    construido = re.search(r"built with (.+?) for (.+)", version["salida"])
    return {
        "ruta": str(BINARIO),
        "existe": True,
        "bytes": BINARIO.stat().st_size,
        "mb": round(BINARIO.stat().st_size / (1024 * 1024), 1),
        "version_literal": version["salida"],
        "commit": commit.group(1) if commit else None,
        "compilado_con": construido.group(1) if construido else None,
        "plataforma": construido.group(2) if construido else None,
    }


def _dispositivos() -> dict[str, Any]:
    """What the binary itself says it can use — the probe that decides `backend`."""
    if not BINARIO.is_file():
        return {"disponibles": [], "backend_declarado": "ausente", "salida_literal": ""}
    salida = _ejecuta([str(BINARIO), "--list-devices"])
    disponibles = [
        linea.strip()
        for linea in salida["salida"].splitlines()
        if linea.strip() and "Available devices" not in linea and linea.strip() != "(none)"
    ]
    return {
        "salida_literal": salida["salida"],
        "disponibles": disponibles,
        "backend_declarado": "cuda" if disponibles else "cpu",
        "n_gpu_layers_que_el_binario_puede_usar": 99 if disponibles else 0,
        "por_que": (
            "`--list-devices` responde `(none)`: el binario se compilo sin CUDA. La GPU existe "
            "y el motor no la ve, que es el hallazgo 1 y el motivo de la fase 1."
            if not disponibles
            else "el binario enumera al menos un dispositivo"
        ),
    }


def _gpu() -> dict[str, Any]:
    """The hardware, as `nvidia-smi` reports it, and whether a CUDA toolkit is installed."""
    consulta = _ejecuta(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,driver_version",
            "--format=csv,noheader",
        ]
    )
    primera = next((linea for linea in consulta["salida"].splitlines() if linea.strip()), "")
    partes = [parte.strip() for parte in primera.split(",")]
    toolkit = Path(r"C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA")
    return {
        "nvidia_smi_literal": consulta["salida"],
        "nombre": partes[0] if partes else None,
        "vram_total_mib": partes[1] if len(partes) > 1 else None,
        "driver": partes[2] if len(partes) > 2 else None,
        "toolkit_cuda_instalado": toolkit.is_dir(),
        "directorio_del_toolkit": str(toolkit) if toolkit.is_dir() else None,
    }


def _modelos() -> dict[str, Any]:
    """The GGUFs on disk, by size, with the pinned one hashed."""
    if not MODELOS.is_dir():
        return {"directorio": str(MODELOS), "existe": False, "modelos": []}
    encontrados = []
    for ruta in sorted(MODELOS.glob("*.gguf")):
        entrada: dict[str, Any] = {
            "nombre": ruta.name,
            "bytes": ruta.stat().st_size,
            "mb": round(ruta.stat().st_size / (1024 * 1024), 1),
        }
        if ruta.name.lower() == PINNEADO:
            entrada["sha256"] = hashlib.sha256(ruta.read_bytes()).hexdigest()
            entrada["por_que_este_se_hashea"] = (
                "es el modelo que la ficha de la ronda fija; T14 hashea el pool entero"
            )
        encontrados.append(entrada)
    return {"directorio": str(MODELOS), "existe": True, "modelos": encontrados}


def estado() -> dict[str, Any]:
    """The artifact: one probe per question, each with its literal output."""
    binario = _binario()
    dispositivos = _dispositivos()
    gpu = _gpu()
    modelos = _modelos()
    return {
        "_about": (
            "Que es el motor, donde esta y con que backend, medido con el binario y con nvidia-smi "
            "(T8). Generado por scripts/motor-v99.py; no editar a mano."
        ),
        "_generated_by": "scripts/motor-v99.py --estado",
        "ronda": 99,
        "fase": 0,
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": "interroga al binario y al driver; no genera ni un token",
        "binario": binario,
        "dispositivos": dispositivos,
        "gpu": gpu,
        "modelos": modelos,
        "declaracion_r180": {
            "backend": dispositivos["backend_declarado"],
            "n_gpu_layers": 0 if dispositivos["backend_declarado"] != "cuda" else 99,
            "vram_disponible_mib": gpu["vram_total_mib"],
            "nota": (
                "toda cifra de velocidad de esta ronda viaja con estos tres campos (R180); hoy el "
                "backend es CPU porque el binario no enumera ningun dispositivo"
            ),
        },
        "premisa_de_la_ronda": {
            "la_gpu_existe": bool(gpu["nombre"]),
            "el_motor_la_ve": dispositivos["backend_declarado"] == "cuda",
            "que_falta": (
                "el CUDA toolkit y una recompilacion con -DGGML_CUDA=ON; no es hardware que falte, "
                "es software que no esta instalado (D99-1)"
            )
            if gpu["nombre"] and dispositivos["backend_declarado"] != "cuda"
            else "nada",
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Write the artifact and print the four facts that matter."""
    parser = argparse.ArgumentParser(description="Estado del motor de la ronda 99 (T8)")
    parser.add_argument("--estado", action="store_true", help="mide y escribe motor-v99.json")
    args = parser.parse_args(argv)
    if not args.estado:
        parser.error("hace falta --estado")

    datos = estado()
    SALIDA.write_text(json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    binario = datos["binario"]
    gpu = datos["gpu"]
    primera_linea = (binario.get("version_literal") or "-").splitlines()[0]
    print(f"  . binario   : {binario.get('mb')} MB, commit {binario.get('commit')}")
    print(f"  . version   : {primera_linea}")
    print(f"  . dispositivos: {datos['dispositivos']['disponibles'] or '(none)'}")
    print(f"  . gpu       : {gpu['nombre']} · {gpu['vram_total_mib']} · driver {gpu['driver']}")
    print(f"  . toolkit   : {'si' if gpu['toolkit_cuda_instalado'] else 'NO instalado'}")
    print(f"  . modelos   : {len(datos['modelos']['modelos'])} GGUFs")
    print(f"  escrito {SALIDA.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
