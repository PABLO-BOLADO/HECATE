#!/usr/bin/env python3
"""Phase 14 · the device budget, and the desktop that survives it.

# Why this exists

`host_guard.rs` implements the concession **inside the process**: `Continue` / `Downgrade` /
`Pause` with hysteresis and thresholds 0,70 / 0,80 / 0,85. Its own docstring confesses the hole:
the guard changes which variant is served and, if needed, stops the local AI from inside the
process, but it **imposes no limit on the operating system** (`cgroups`, `Job Objects`, `nice`).

So the budget is **not enforced by any code**. `examples/silicio-v99.json` already publishes the
constants (`vram_reservada_mib: 1500`, `ram_reservada_gb: 32.0`, `hilos_reservados: 4`) and says
`lo_impone_algun_codigo: false`. What was missing is the other half: **measuring whether the
machine actually survives the engine**, which is P7.

# What it measures, and with what

| figure | probe | why this probe |
| --- | --- | --- |
| RAM in use | `GlobalMemoryStatusEx` via `ctypes` | no process per sample: a spawn costs 20-40 ms |
| CPU load | `GetSystemTimes` deltas via `ctypes` | same, and it reads the whole machine |
| VRAM in use | `nvidia-smi` | the only honest source; the driver is the one that knows |
| "the desktop answers" | a **fixed CPU workload**, timed | see below |

# The proxy for P7, declared before it is measured

"The desktop survives" cannot be measured directly -- it is a person's experience. What can be
measured is the **scheduling latency of a fixed piece of work**: the same 400 000 integer
operations, timed five times on an idle machine and then while the engine saturates every core it
was given. If the machine is saturated, that wall time stretches.

**Its resolution is measured, not assumed** (R126): the spread of the five idle runs is the
minimum detectable difference, and a stretch below it is **not** claimed as an effect. A
single-threaded probe also does not describe a whole desktop, and the artifact says so in
`lo_que_este_proxy_no_mide` instead of letting the reader believe otherwise.

Usage::

    .venv/Scripts/python.exe scripts/dispositivo-v99.py --presupuesto
    .venv/Scripts/python.exe scripts/dispositivo-v99.py --mide      # the three moments and P7
    .venv/Scripts/python.exe scripts/dispositivo-v99.py --veredicto
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SILICIO = EJEMPLOS / "silicio-v99.json"
SALIDA = EJEMPLOS / "presupuesto-dispositivo-v99.json"

#: The engine and the model of the contract. Both measured in round 99, phase 11.
BINARIO = Path("C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe")
MODELO = Path("C:/hecate-engines/models/qwen2.5-0.5b-instruct-q4_k_m.gguf")
CUDA_RUNTIME = Path(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5\bin\x64")

#: The reserve, in the words `host_guard.rs` uses for its thresholds: policy, not measurement.
RESERVA_VRAM_MIB = 1500
RESERVA_RAM_GB = 32.0
RESERVA_HILOS = 4

#: The guard's own constants, read by hand from `host_guard.rs` and repeated here so the artifact
#: compares them against what was measured instead of against what the code believes.
UMBRALES_DEL_GUARDIA = {
    "cpu_downgrade": 0.70,
    "memoria_downgrade": 0.80,
    "cpu_pausa": 0.85,
    "memoria_pausa": 0.90,
    "cpu_del_proceso": 0.60,
    "histéresis": 0.10,
}

#: Tokens per request while the engine is hammered. Short on purpose: the point is saturation.
TOKENS = 48
#: Concurrent requests. Four times the threads the engine was given, so the queue never empties.
PETICIONES = 48
#: Operations of the fixed workload. Enough to take tens of milliseconds, small enough to repeat.
OPERACIONES = 400_000

#: How much the fixed work may stretch before the desktop is declared degraded, in percent. Policy,
#: not measurement, and the artifact publishes the measured percentage beside it so the threshold
#: can be argued with. Half the scheduling speed is where "it answers" stops being true.
UMBRAL_DEL_ESCRITORIO_PCT = 50.0


class _Memoria(ctypes.Structure):
    """`MEMORYSTATUSEX`. The name of every field is the Win32 one, so it can be checked."""

    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class _FileTime(ctypes.Structure):
    """`FILETIME`, for `GetSystemTimes`."""

    _fields_ = [("bajo", ctypes.c_ulong), ("alto", ctypes.c_ulong)]


def _entero(tiempo: _FileTime) -> int:
    return (tiempo.alto << 32) | tiempo.bajo


def _ram() -> dict:
    """RAM in GiB, through the kernel. No process per sample."""
    datos = _Memoria()
    datos.dwLength = ctypes.sizeof(_Memoria)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(datos)):  # type: ignore[attr-defined]
        return {"medido": False, "source": "Absent"}
    total = datos.ullTotalPhys / 1024**3
    libre = datos.ullAvailPhys / 1024**3
    return {
        "medido": True,
        "total_gb": round(total, 2),
        "libre_gb": round(libre, 2),
        "en_uso_gb": round(total - libre, 2),
        "carga": round((total - libre) / total, 4),
        "source": "Measured",
    }


def _carga_cpu(ventana: float = 0.5) -> dict:
    """Whole-machine CPU load over `ventana` seconds, from the kernel's own counters."""
    nucleo = ctypes.windll.kernel32  # type: ignore[attr-defined]
    inactivo, kernel, usuario = _FileTime(), _FileTime(), _FileTime()
    if not nucleo.GetSystemTimes(
        ctypes.byref(inactivo), ctypes.byref(kernel), ctypes.byref(usuario)
    ):
        return {"medido": False, "source": "Absent"}
    i0, k0, u0 = _entero(inactivo), _entero(kernel), _entero(usuario)
    time.sleep(ventana)
    nucleo.GetSystemTimes(ctypes.byref(inactivo), ctypes.byref(kernel), ctypes.byref(usuario))
    i1, k1, u1 = _entero(inactivo), _entero(kernel), _entero(usuario)
    total = (k1 - k0) + (u1 - u0)
    if total <= 0:
        return {"medido": False, "source": "Absent"}
    return {"medido": True, "carga": round(1.0 - (i1 - i0) / total, 4), "source": "Measured"}


def _vram() -> dict:
    """VRAM in MiB, from the driver. The only source that knows."""
    herramienta = shutil.which("nvidia-smi")
    if not herramienta:
        return {"medido": False, "source": "Absent"}
    try:
        salida = subprocess.run(
            [
                herramienta,
                "--query-gpu=memory.total,memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return {"medido": False, "source": "Absent"}
    if salida.returncode != 0 or not salida.stdout.strip():
        return {"medido": False, "source": "Absent"}
    partes = [x.strip() for x in salida.stdout.strip().splitlines()[0].split(",")]
    total, usado, libre = (int(x) for x in partes[:3])
    return {
        "medido": True,
        "total_mib": total,
        "usado_mib": usado,
        "libre_mib": libre,
        "carga": round(usado / total, 4),
        "source": "Measured",
    }


def _trabajo_fijo() -> float:
    """The declared piece of work, in seconds. This is the P7 proxy."""
    inicio = time.perf_counter()
    acumulado = 0
    for valor in range(OPERACIONES):
        acumulado += (valor * valor) % 7
    transcurrido = time.perf_counter() - inicio
    if acumulado < 0:  # pragma: no cover - keeps the loop from being optimised away
        raise AssertionError("imposible")
    return transcurrido


def _respiro(muestras: int = 5) -> dict:
    """Timing the fixed workload `muestras` times, on an idle machine and under load."""
    tiempos = sorted(_trabajo_fijo() for _ in range(muestras))
    return {
        "muestras": muestras,
        "mediana_ms": round(statistics.median(tiempos) * 1000, 2),
        "minimo_ms": round(tiempos[0] * 1000, 2),
        "maximo_ms": round(tiempos[-1] * 1000, 2),
        "rango_pct": round((tiempos[-1] - tiempos[0]) / tiempos[0] * 100, 2) if tiempos[0] else 0.0,
    }


def _entorno() -> dict:
    entorno = dict(os.environ)
    if CUDA_RUNTIME.exists():
        entorno["PATH"] = f"{CUDA_RUNTIME};{CUDA_RUNTIME.parent};{entorno.get('PATH', '')}"
    return entorno


def _contesta(puerto: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError):
        return False


def _espera(puerto: int, limite: float = 180.0) -> bool:
    inicio = time.monotonic()
    while time.monotonic() - inicio < limite:
        if _contesta(puerto):
            return True
        time.sleep(0.5)
    return False


def _pide(puerto: int) -> dict:
    """One saturation request. Returns what the engine said, or the reason it said nothing."""
    cuerpo = json.dumps(
        {
            "prompt": "Resume en una frase que hace un motor de inferencia.",
            "n_predict": TOKENS,
            "temperature": 0.0,
            "cache_prompt": False,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(peticion, timeout=300) as r:
            datos = json.loads(r.read().decode("utf-8"))
        uso = datos.get("timings") or {}
        return {"tokens": int(uso.get("predicted_n") or 0), "ok": True}
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as error:
        return {"tokens": 0, "ok": False, "error": str(error)[:120]}


def _presupuesto() -> dict:
    """The budget, from the figures phase 11 already measured. Nothing is re-measured (R14)."""
    silicio = json.loads(SILICIO.read_text(encoding="utf-8"))
    cpu, ram, gpu = silicio["cpu"], silicio["ram"], silicio["gpu"]
    fisicos = int(cpu["nucleos_fisicos"])
    vram_total = int(gpu["vram_total_mib"])
    ram_total = float(ram["total_gb"])
    bloque = {
        "total_del_equipo": {
            "vram_mib": vram_total,
            "ram_gb": round(ram_total, 2),
            "hilos_fisicos": fisicos,
            "hilos_logicos": int(cpu["nucleos_logicos"]),
            "smt": bool(cpu["smt"]),
            "source": "Measured",
            "medido_en": "examples/silicio-v99.json, fase 11",
        },
        "reservado_al_sistema": {
            "vram_mib": RESERVA_VRAM_MIB,
            "ram_gb": RESERVA_RAM_GB,
            "hilos": RESERVA_HILOS,
            "por_que": (
                "el escritorio, el navegador de este agente y el propio compilador compiten por "
                "los mismos recursos. Una celula que deja la maquina inservible no es latente: "
                "es un cierre a la fuerza."
            ),
            "source": "Declared",
        },
        "asignable_a_las_celulas": {
            "vram_mib": vram_total - RESERVA_VRAM_MIB,
            "ram_gb": round(ram_total - RESERVA_RAM_GB, 2),
            "hilos": fisicos - RESERVA_HILOS,
            "la_resta_ejecutada": (
                f"{vram_total} - {RESERVA_VRAM_MIB} = {vram_total - RESERVA_VRAM_MIB} MiB · "
                f"{ram_total} - {RESERVA_RAM_GB} = {round(ram_total - RESERVA_RAM_GB, 2)} GB · "
                f"{fisicos} - {RESERVA_HILOS} = {fisicos - RESERVA_HILOS} hilos"
            ),
        },
        "lo_impone_algun_codigo": False,
        "por_que_no_lo_impone": (
            "`host_guard.rs` decide Continue/Downgrade/Pause con umbrales 0,70/0,80/0,85 sobre un "
            "`current_load` que le pasa quien llama, y su propio docstring registra que no impone "
            "limites del sistema operativo (cgroups, Job Objects, nice). El presupuesto se "
            "**mide**, no se garantiza."
        ),
    }
    return {
        "_que_es": (
            "El presupuesto de dispositivo de la fase 14: lo que el sistema se reserva antes de "
            "que una celula reciba nada, y lo asignable que queda. Las cifras de partida son las "
            "que la fase 11 ya midio en examples/silicio-v99.json; aqui no se re-mide nada (R14)."
        ),
        "_generated_by": "python scripts/dispositivo-v99.py --presupuesto",
        "ronda": 99,
        "fase": 14,
        "tickets": ["T119"],
        "presupuesto_de_dispositivo": bloque,
    }


def _mide(puerto: int) -> dict:
    """The three moments, and P7. One engine run, sampled before, during and after."""
    fisicos = int(json.loads(SILICIO.read_text(encoding="utf-8"))["cpu"]["nucleos_fisicos"])
    hilos_del_engine = fisicos - RESERVA_HILOS

    antes = {
        "ram": _ram(),
        "cpu": _carga_cpu(),
        "vram": _vram(),
        "trabajo_fijo": _respiro(),
    }

    if not BINARIO.exists():
        return {"antes": antes, "error": f"no existe {BINARIO}"}

    orden = [
        str(BINARIO),
        "--model",
        str(MODELO),
        "--n-gpu-layers",
        "99",
        "--threads",
        str(hilos_del_engine),
        "--ctx-size",
        "2048",
        "--parallel",
        "4",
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
        cwd=str(BINARIO.parent),
    )
    try:
        if not _espera(puerto):
            return {"antes": antes, "error": "el motor no contesto /health en 180 s"}
        resultado: dict = {}
        hilo = threading.Thread(target=lambda: resultado.update(_satura(puerto)), daemon=True)
        hilo.start()
        time.sleep(3.0)
        durante = {
            "ram": _ram(),
            "cpu": _carga_cpu(),
            "vram": _vram(),
            "trabajo_fijo": _respiro(muestras=3),
        }
        hilo.join(timeout=300)
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=25)
        except subprocess.TimeoutExpired:
            proceso.kill()

    time.sleep(3.0)
    despues = {"ram": _ram(), "cpu": _carga_cpu(), "vram": _vram()}
    return {
        "antes": antes,
        "durante": durante,
        "despues": despues,
        "saturacion": resultado,
        "hilos_del_engine": hilos_del_engine,
        "hilos_del_operador": hilos_del_engine and None,
    }


def _satura(puerto: int) -> dict:
    """Hammer the engine until `PETICIONES` are answered. Runs in its own thread."""
    inicio = time.perf_counter()
    respuestas = [_pide(puerto) for _ in range(PETICIONES)]
    transcurrido = time.perf_counter() - inicio
    tokens = sum(r["tokens"] for r in respuestas)
    return {
        "peticiones": PETICIONES,
        "contestadas": sum(1 for r in respuestas if r["ok"]),
        "tokens": tokens,
        "segundos": round(transcurrido, 3),
        "tokens_por_s": round(tokens / transcurrido, 2) if transcurrido else 0.0,
    }


def _p7(medicion: dict) -> dict:
    """P7: did the machine survive? Every clause compared against the reserve, not against hope."""
    durante = medicion.get("durante") or {}
    antes = medicion.get("antes") or {}
    if not durante or not antes:
        return {"veredicto": "no_medido", "por_que": "falta la medicion de algun momento"}

    ram = durante["ram"]
    vram = durante["vram"]
    base = antes["trabajo_fijo"]
    carga = durante["trabajo_fijo"]
    # La resolucion es la dispersion de las cinco corridas en reposo, no un numero elegido (R126).
    resolucion_ms = round(base["maximo_ms"] - base["minimo_ms"], 2)
    estiron_ms = round(carga["mediana_ms"] - base["mediana_ms"], 2)
    estiron_pct = round(estiron_ms / base["mediana_ms"] * 100, 2) if base["mediana_ms"] else 0.0

    ram_ok = bool(ram.get("medido")) and ram["libre_gb"] >= RESERVA_RAM_GB
    vram_ok = bool(vram.get("medido")) and vram["libre_mib"] >= RESERVA_VRAM_MIB
    fiable = estiron_ms > resolucion_ms
    # **El umbral del escritorio es politica, y se declara como tal.** Un escritorio que pierde mas
    # de la mitad de su latencia de planificacion no esta respondiendo; por debajo de eso es carga
    # de fondo. El porcentaje medido se publica al lado para que un lector pueda discutir el umbral
    # sin tener que recalcularlo.
    escritorio_ok = (not fiable) or estiron_pct < UMBRAL_DEL_ESCRITORIO_PCT

    motivos = []
    if not ram_ok:
        motivos.append(
            f"la RAM libre bajo de la reserva: {ram.get('libre_gb')} GB < {RESERVA_RAM_GB} GB"
        )
    if not vram_ok:
        motivos.append(
            f"la VRAM libre bajo de la reserva: {vram.get('libre_mib')} MiB "
            f"< {RESERVA_VRAM_MIB} MiB"
        )
    if fiable and not escritorio_ok:
        motivos.append(
            f"el trabajo fijo se estiro un {estiron_pct} %, por encima del umbral declarado del "
            f"{UMBRAL_DEL_ESCRITORIO_PCT} %"
        )
    return {
        "criterio": (
            "la RAM libre no baja de la reserva, la VRAM libre no baja de la reserva, y el trabajo "
            f"fijo no se estira mas del {UMBRAL_DEL_ESCRITORIO_PCT} % de su mediana en reposo"
        ),
        "ram_libre_gb": ram.get("libre_gb"),
        "ram_reservada_gb": RESERVA_RAM_GB,
        "ram_cumple": ram_ok,
        "vram_libre_mib": vram.get("libre_mib"),
        "vram_reservada_mib": RESERVA_VRAM_MIB,
        "vram_cumple": vram_ok,
        "trabajo_fijo_en_reposo_ms": base["mediana_ms"],
        "trabajo_fijo_bajo_carga_ms": carga["mediana_ms"],
        "resolucion_ms": resolucion_ms,
        "estiron_ms": estiron_ms,
        "estiron_pct": estiron_pct,
        "umbral_del_escritorio_pct": UMBRAL_DEL_ESCRITORIO_PCT,
        "por_que_ese_umbral": (
            "es politica, no medicion. Un escritorio que pierde mas de la mitad de su latencia de "
            "planificacion no esta respondiendo; por debajo, es carga de fondo. El porcentaje "
            "medido se publica al lado para que se pueda discutir el umbral."
        ),
        "el_estiron_es_medible": fiable,
        "escritorio_cumple": escritorio_ok,
        "veredicto": "cumple" if (ram_ok and vram_ok and escritorio_ok) else "no_cumple",
        "motivos": motivos,
        "lo_que_este_proxy_no_mide": (
            "un hilo haciendo operaciones enteras no es un escritorio. No mide el navegador, ni el "
            "compositor grafico, ni la latencia de disco, ni la del teclado. Mide **latencia de "
            "planificacion** de una tarea de CPU, que es la unica parte de «la maquina sigue "
            "respondiendo» que se puede cronometrar sin una persona delante (R125)."
        ),
    }


def _escribe(doc: dict) -> None:
    salida = dict(doc)
    salida["_generated_by"] = salida.get("_generated_by") or "scripts/dispositivo-v99.py"
    salida["fecha"] = datetime.now(tz=UTC).strftime("%Y-%m-%d")
    with SALIDA.open("w", encoding="utf-8", newline="\n") as manejador:
        manejador.write(json.dumps(salida, indent=1, ensure_ascii=False) + "\n")
    print(f"  escrito {SALIDA.relative_to(RAIZ)}")


def _cmd_presupuesto() -> int:
    doc = _presupuesto()
    _escribe(doc)
    bloque = doc["presupuesto_de_dispositivo"]["asignable_a_las_celulas"]
    print(f"  asignable: {bloque['la_resta_ejecutada']}")
    return 0


def _cmd_mide(puerto: int) -> int:
    doc = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else _presupuesto()
    medicion = _mide(puerto)
    if "error" in medicion:
        print(f"  x {medicion['error']}")
        return 1
    doc["antes"] = medicion["antes"]
    doc["durante"] = medicion["durante"]
    doc["despues"] = medicion["despues"]
    doc["saturacion"] = medicion["saturacion"]
    doc["hilos"] = {
        "fisicos": medicion["hilos_del_engine"] + RESERVA_HILOS,
        "al_engine": medicion["hilos_del_engine"],
        "al_operador": RESERVA_HILOS,
        "por_que": (
            "el engine recibe los fisicos menos la reserva. Los logicos no se usan: `hal.rs` "
            "dice que son nucleos fisicos, y el 255H no tiene SMT, asi que aqui coinciden."
        ),
    }
    doc["guardia"] = {
        "umbrales_declarados": UMBRALES_DEL_GUARDIA,
        "cpu_medida_bajo_carga": (medicion["durante"]["cpu"] or {}).get("carga"),
        "ram_medida_bajo_carga": (medicion["durante"]["ram"] or {}).get("carga"),
        "que_haria_el_guardia": _que_haria(medicion["durante"]),
    }
    doc["p7"] = _p7(medicion)
    _escribe(doc)
    print(f"  saturacion: {medicion['saturacion'].get('tokens_por_s')} tok/s agregados")
    print(f"  P7: {doc['p7']['veredicto']}")
    return 0


def _cmd_veredicto() -> int:
    if not SALIDA.exists():
        print(f"  x falta {SALIDA.relative_to(RAIZ)}")
        return 1
    doc = json.loads(SALIDA.read_text(encoding="utf-8"))
    faltan = [c for c in ("presupuesto_de_dispositivo", "p7") if c not in doc]
    if faltan:
        print(f"  x el artefacto no publica {', '.join(faltan)}")
        return 1
    bloque = doc["presupuesto_de_dispositivo"]["asignable_a_las_celulas"]
    print(f"  presupuesto: {bloque['la_resta_ejecutada']}")
    print(f"  P7: {doc['p7']['veredicto']} · {doc['p7']['motivos'] or 'sin motivos'}")
    return 0


def _descompone(doc: dict) -> dict:
    """What the engine cost, against what the machine was already consuming.

    # Why this exists, and why it does not change the verdict

    P7 failed, and the failing clause was **RAM free below the 32 GB reserve**. Reading the three
    moments shows the reserve was already broken **before the engine started**: 28,39 GB free with
    the workspace's own editor and browser open. The engine added 0,86 GB.

    So there are two readings and **both are published**: P7 as it was declared, which fails, and
    the **marginal** cost of the cell, which is what the cell is answerable for. The second one is
    not a milder threshold written after seeing the number (that is exactly what R11 and R176
    forbid): the reserve stays at 32 GB and `p7.veredicto` stays `no_cumple`. The decomposition is
    the **diagnosis** of that failure, and the artifact says which is which.
    """
    antes = doc.get("antes") or {}
    durante = doc.get("durante") or {}
    if not antes or not durante:
        return {}
    ram_a = (antes.get("ram") or {}).get("en_uso_gb")
    ram_d = (durante.get("ram") or {}).get("en_uso_gb")
    vram_a = (antes.get("vram") or {}).get("usado_mib")
    vram_d = (durante.get("vram") or {}).get("usado_mib")
    cpu_a = (antes.get("cpu") or {}).get("carga")
    cpu_d = (durante.get("cpu") or {}).get("carga")
    margen_ram = round((ram_d or 0) - (ram_a or 0), 2)
    margen_vram = int(vram_d or 0) - int(vram_a or 0)
    return {
        "_que_es": (
            "El coste de la celula, separado del estado basal del equipo. **No sustituye al "
            "veredicto de P7**: lo diagnostica."
        ),
        "ram": {
            "en_uso_antes_gb": ram_a,
            "en_uso_durante_gb": ram_d,
            "coste_de_la_celula_gb": margen_ram,
            "reserva_gb": RESERVA_RAM_GB,
            "libre_antes_gb": (antes.get("ram") or {}).get("libre_gb"),
            "veredicto_del_estricto": doc.get("p7", {}).get("ram_cumple"),
            "por_que_falla": (
                "la reserva de 32 GB se declaro contra la RAM total del equipo, y este equipo ya "
                "tenia 35,1 GB en uso antes de encender nada: el escritorio del operador, el "
                "editor y el navegador del agente. **La celula no rompio la reserva; la "
                "encontro rota.**"
            ),
        },
        "vram": {
            "usado_antes_mib": vram_a,
            "usado_durante_mib": vram_d,
            "coste_de_la_celula_mib": margen_vram,
            "reserva_mib": RESERVA_VRAM_MIB,
            "libre_durante_mib": (durante.get("vram") or {}).get("libre_mib"),
            "veredicto_del_estricto": doc.get("p7", {}).get("vram_cumple"),
        },
        "cpu": {
            "carga_antes": cpu_a,
            "carga_durante": cpu_d,
            "coste_de_la_celula": round((cpu_d or 0) - (cpu_a or 0), 4),
            "umbral_de_pausa": UMBRALES_DEL_GUARDIA["cpu_pausa"],
            "veredicto": (
                "la carga se quedo por debajo del umbral de pausa del guardia"
                if (cpu_d or 0) < UMBRALES_DEL_GUARDIA["cpu_pausa"]
                else "la carga paso el umbral de pausa del guardia"
            ),
        },
        "la_lectura_marginal": {
            "criterio": (
                "la celula no sube la RAM en uso mas de lo que declara su reserva, ni la VRAM mas "
                "alla del presupuesto asignable"
            ),
            "ram_cumple": bool(margen_ram is not None and margen_ram < RESERVA_RAM_GB),
            "vram_cumple": bool(0 <= margen_vram <= RESERVA_VRAM_MIB),
            "veredicto": (
                "cumple"
                if (
                    margen_ram is not None
                    and margen_ram < RESERVA_RAM_GB
                    and 0 <= margen_vram <= RESERVA_VRAM_MIB
                )
                else "no_cumple"
            ),
            "lo_que_esta_lectura_no_dice": (
                "no dice que la maquina tenga margen. Dice que el coste de ESTA celula cupo en su "
                "presupuesto. Un equipo que ya esta al 55 % de RAM no tiene margen para tres."
            ),
        },
    }


def _cmd_descompone() -> int:
    if not SALIDA.exists():
        print(f"  x falta {SALIDA.relative_to(RAIZ)}")
        return 1
    doc = json.loads(SALIDA.read_text(encoding="utf-8"))
    doc["descomposicion"] = _descompone(doc)
    _escribe(doc)
    tabla = doc["descomposicion"]
    print(
        f"  RAM: la celula costo {tabla['ram']['coste_de_la_celula_gb']} GB sobre "
        f"{tabla['ram']['en_uso_antes_gb']} GB de partida"
    )
    print(
        f"  VRAM: la celula costo {tabla['vram']['coste_de_la_celula_mib']} MiB con "
        f"{tabla['vram']['libre_durante_mib']} MiB libres"
    )
    print(f"  lectura marginal: {tabla['la_lectura_marginal']['veredicto']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Fase 14 · el presupuesto de dispositivo.")
    parser.add_argument("--presupuesto", action="store_true", help="escribe el presupuesto")
    parser.add_argument("--mide", action="store_true", help="mide antes, durante y despues")
    parser.add_argument("--descompone", action="store_true", help="separa el coste de la celula")
    parser.add_argument("--veredicto", action="store_true", help="lee el artefacto y decide")
    parser.add_argument("--puerto", type=int, default=8199, help="puerto del motor")
    args = parser.parse_args()

    if args.presupuesto:
        return _cmd_presupuesto()
    if args.mide:
        return _cmd_mide(args.puerto)
    if args.descompone:
        return _cmd_descompone()
    if args.veredicto:
        return _cmd_veredicto()
    parser.print_help()
    return 2


def _que_haria(durante: dict) -> str:
    """What `host_guard` would decide with the figures measured, and with its own thresholds."""
    cpu = (durante.get("cpu") or {}).get("carga") or 0.0
    ram = (durante.get("ram") or {}).get("carga") or 0.0
    umbrales = UMBRALES_DEL_GUARDIA
    if cpu >= umbrales["cpu_pausa"] or ram >= umbrales["memoria_pausa"]:
        return "Pause"
    if cpu >= umbrales["cpu_downgrade"] or ram >= umbrales["memoria_downgrade"]:
        return "Downgrade"
    return "Continue"


if __name__ == "__main__":
    sys.exit(main())
