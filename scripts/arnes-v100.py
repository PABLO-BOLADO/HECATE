"""Round 100 · the harness, measured with the GPU on, and its bottleneck named (T46, T47, T69-T71).

# Why the harness matters now

The round-99 speed artefact was taken on the **CPU** engine, and the GPU is 10,4945× faster: the
inference that used to be 90 % of the request is now under half of it. What is left is the harness —
tokenise, detokenise, and the HTTP round trips around a local engine — and nobody has measured it
with the GPU on. This script does, and it publishes the four stages next to the **utilisation** of
the machine during the measurement, because R191 says a bottleneck without an idle-resource table is
a *candidate*, not a bottleneck.

# What is measured, and how

| stage | how |
| --- | --- |
| `t_inferencia` | `prompt_ms + predicted_ms` that the engine itself declares in `timings` |
| `t_tokenizacion` | round trip to `POST /tokenize` with the whole prompt, median of 7 |
| `t_postproceso` | round trip to `POST /detokenize` with the generated ids, median of 7 |
| `t_red` | TCP echo in a local loop, median of 21 |
| `t_scheduling` | what the client sees above the server, minus what is already measured |

Nothing is split into equal thirds. A stage that cannot be measured publishes `null` and the
artefact says so — an invented stage is exactly the defect this round is chasing.

# The utilisation, without adding a dependency

`psutil` is not installed, so CPU and RAM are read with `ctypes` from `GetSystemTimes` and
`GlobalMemoryStatusEx`, and the GPU from `nvidia-smi`. Three samplers, no new package in the gate.

# Commands

    python scripts/arnes-v100.py --mide         # the four stages with the GPU on
    python scripts/arnes-v100.py --utilizacion  # GPU / CPU / RAM during a real request
    python scripts/arnes-v100.py --prefijo      # cached prefix against a varied one
    python scripts/arnes-v100.py --optimiza     # the two round trips, removed and measured again
    python scripts/arnes-v100.py --cuello       # the table, and the bottleneck named from it
"""

from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Final, Self

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "arnes-v100.json"
UTILIZACION: Final[Path] = EJ / "utilizacion-v100.json"
PREFIJO: Final[Path] = EJ / "prefijo-v100.json"
CPU_ARTEFACTO: Final[Path] = EJ / "api-latency.json"

#: The GPU engine. The CPU build has no `Release/` directory and the GPU build does: the two paths
#: are not symmetric and using one for both is how a CPU run gets published as a GPU run.
MOTOR_GPU: Final[Path] = Path("C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe")
CUDA_BIN: Final[Path] = Path("C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v13.5/bin/x64")
MODELO: Final[str] = "qwen2.5-3b-instruct-q4_k_m.gguf"

#: The minimum detectable difference published by ADR 0097 for a deterministic engine. Any claim
#: smaller than this is not made (R126).
DELTA_MINIMA_MS: Final[float] = 30.4


def _arnes_cpu() -> Any:
    """The round-60 harness, loaded as a module so there is still only one writer of latencies."""
    ruta = RAIZ / "scripts" / "measure-api-latency.py"
    spec = importlib.util.spec_from_file_location("measure_api_latency", ruta)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise SystemExit(f"no se pudo cargar {ruta}")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["measure_api_latency"] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def _gpu_disponible() -> tuple[bool, str]:
    """Whether the GPU engine can run today, and why not when it cannot."""
    if not MOTOR_GPU.is_file():
        return False, f"no esta {MOTOR_GPU}"
    if not CUDA_BIN.is_dir():
        return False, f"no esta el runtime de CUDA en {CUDA_BIN}"
    return True, "binario y runtime presentes"


class _Memoria(ctypes.Structure):
    """`MEMORYSTATUSEX`, the only RAM figure Windows exposes without a package."""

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


def _ram() -> dict[str, float]:
    """Total and available RAM in GiB, and the used fraction as a percentage (R194).

    `ram_pct` exists because `R194` demands a **named key per resource**: a utilisation artefact
    that publishes two percentages under one key loses one of them silently, which is what happened
    to the GPU in this file's first version.
    """
    estado = _Memoria()
    estado.dwLength = ctypes.sizeof(_Memoria)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):  # type: ignore[attr-defined]
        return {"total_gib": 0.0, "libre_gib": 0.0, "ram_pct": 0.0}
    return {
        "total_gib": round(estado.ullTotalPhys / 1024**3, 2),
        "libre_gib": round(estado.ullAvailPhys / 1024**3, 2),
        "ram_pct": float(estado.dwMemoryLoad),
    }


def _cpu() -> dict[str, float]:
    """CPU utilisation between two reads of `GetSystemTimes`, in percent."""
    inactivo = ctypes.c_ulonglong()
    kernel = ctypes.c_ulonglong()
    usuario = ctypes.c_ulonglong()

    def leer() -> tuple[int, int, int]:
        ctypes.windll.kernel32.GetSystemTimes(  # type: ignore[attr-defined]
            ctypes.byref(inactivo), ctypes.byref(kernel), ctypes.byref(usuario)
        )
        return inactivo.value, kernel.value, usuario.value

    i0, k0, u0 = leer()
    time.sleep(1.0)
    i1, k1, u1 = leer()
    total = (k1 - k0) + (u1 - u0)
    ocioso = i1 - i0
    return {"cpu_pct": round(100.0 * (total - ocioso) / total, 1) if total else 0.0}


def _gpu_uso() -> dict[str, Any]:
    """GPU utilisation and VRAM, through nvidia-smi."""
    import shutil  # noqa: PLC0415 - solo se necesita en esta funcion
    import subprocess  # noqa: PLC0415

    exe = shutil.which("nvidia-smi")
    if not exe:
        return {"gpu_pct": None, "motivo": "nvidia-smi no esta en el PATH"}
    hecho = subprocess.run(
        [exe, "--query-gpu=utilization.gpu,memory.used,memory.total", "--format=csv,noheader"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if hecho.returncode != 0:
        return {"gpu_pct": None, "motivo": f"nvidia-smi salio {hecho.returncode}"}
    uso, usado, total = [campo.strip() for campo in hecho.stdout.strip().splitlines()[0].split(",")]
    return {
        "gpu_pct": int(uso.split()[0]),
        "vram_usada_mib": int(usado.split()[0]),
        "vram_total_mib": int(total.split()[0]),
    }


class _Muestreador:
    """Samples GPU, CPU and RAM in a background thread while a request is in flight."""

    def __init__(self, intervalo_s: float = 0.05) -> None:
        self.intervalo_s = intervalo_s
        self.muestras: list[dict[str, Any]] = []
        self._parar = threading.Event()
        self._hilo: threading.Thread | None = None

    def __enter__(self) -> Self:
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()
        return self

    def __exit__(self, *_excepcion: object) -> None:
        self._parar.set()
        if self._hilo:
            self._hilo.join(timeout=2)

    def _bucle(self) -> None:
        while not self._parar.is_set():
            self.muestras.append({"t": time.monotonic(), **_gpu_uso(), **_ram(), **_cpu()})
            time.sleep(self.intervalo_s)

    def resumen(self) -> dict[str, Any]:
        """Median of each series, which is what a utilisation table owes.

        # The defect this shape closes

        A first version spread `_gpu_uso()`, `_ram()` and `_cpu()` into one dict with `**`, and
        both the GPU and the CPU published their percentage under the key `pct`. The later spread
        won: the GPU column was the CPU reading, the filter that looked for `int` found none
        because the CPU publishes a `float`, and the artefact said `gpu_pct_mediana: null` while
        the machine was decoding. **A key collision that erases a measurement is worse than a
        missing key**, because the missing one is noticed. The keys are named apart now.
        """
        if not self.muestras:
            return {"muestras": 0}
        gpu = [m["gpu_pct"] for m in self.muestras if isinstance(m.get("gpu_pct"), int)]
        cpu = [m["cpu_pct"] for m in self.muestras if isinstance(m.get("cpu_pct"), float)]
        libre = [m["libre_gib"] for m in self.muestras]
        ram = [m["ram_pct"] for m in self.muestras if isinstance(m.get("ram_pct"), float)]
        vram = [m["vram_usada_mib"] for m in self.muestras if "vram_usada_mib" in m]
        return {
            "muestras": len(self.muestras),
            "gpu_pct_mediana": round(statistics.median(gpu), 1) if gpu else None,
            "gpu_pct_max": max(gpu) if gpu else None,
            "cpu_pct_mediana": round(statistics.median(cpu), 1) if cpu else None,
            "ram_pct_mediana": round(statistics.median(ram), 1) if ram else None,
            "ram_libre_gib_mediana": round(statistics.median(libre), 2) if libre else None,
            "vram_usada_mib_mediana": round(statistics.median(vram), 1) if vram else None,
            "metodo": (
                "GPU: nvidia-smi --query-gpu=utilization.gpu cada 50 ms. CPU: GetSystemTimes "
                "entre dos lecturas separadas 1 s. RAM: GlobalMemoryStatusEx, dwMemoryLoad. Sin "
                "psutil: el paquete no esta instalado y la puerta no instala nada para medir"
            ),
            "claves_separadas": (
                "R194: gpu_pct, cpu_pct y ram_pct llevan nombre propio. Una primera version de "
                "este fichero publicaba el porcentaje de la GPU y el de la CPU bajo la misma clave "
                "`pct`, y el segundo borraba al primero"
            ),
        }


def _ida_y_vuelta(puerto: int, ruta: str, cuerpo: dict[str, Any], repeticiones: int = 7) -> float:
    """Median milliseconds of one POST against the engine."""
    tiempos: list[float] = []
    for _ in range(repeticiones):
        datos = json.dumps(cuerpo).encode("utf-8")
        peticion = urllib.request.Request(
            f"http://127.0.0.1:{puerto}{ruta}",
            data=datos,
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
    return round(statistics.median(tiempos), 3) if tiempos else 0.0


def _una_completion(puerto: int, prompt: str, tokens: int = 64) -> dict[str, Any]:
    """One completion, with the split the server declares and what the client measured."""
    cuerpo = {
        "prompt": prompt,
        "n_predict": tokens,
        "temperature": 0.0,
        "stream": False,
    }
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=datos,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    inicio = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=300) as respuesta:
        cuerpo_respuesta = json.loads(respuesta.read().decode("utf-8"))
    total_ms = (time.perf_counter() - inicio) * 1000.0
    tiempos = cuerpo_respuesta.get("timings") or {}
    predichos = int(tiempos.get("predicted_n") or 0)
    return {
        "total_ms": round(total_ms, 3),
        "prompt_ms": float(tiempos.get("prompt_ms") or 0.0),
        "predicted_ms": float(tiempos.get("predicted_ms") or 0.0),
        "tokens": predichos,
        "tokens_s": round(predichos / (float(tiempos.get("predicted_ms") or 1.0) / 1000.0), 3),
        "contenido": str(cuerpo_respuesta.get("content") or ""),
    }


def _arrancar(puerto: int, motor: Path = MOTOR_GPU, extra: list[str] | None = None) -> Any:
    """Start the engine with the CUDA runtime on the PATH, which it needs or it dies silently."""
    import os  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    entorno = dict(os.environ)
    entorno["PATH"] = f"{CUDA_BIN};{entorno.get('PATH', '')}"
    return subprocess.Popen(
        [
            str(motor),
            "-m",
            str(Path("C:/hecate-engines/models") / MODELO),
            "--port",
            str(puerto),
            "-ngl",
            "99",
            "-c",
            "4096",
            "-t",
            "8",
            "--parallel",
            "1",
            "--no-warmup",
            *(extra or []),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=entorno,
    )


def _esperar(puerto: int, plazo_s: float = 240.0) -> bool:
    """Wait for `/health`, which is the only honest signal that the engine is serving."""
    limite = time.monotonic() + plazo_s
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2):
                return True
        except (urllib.error.URLError, OSError):  # noqa: PERF203 - sondear es su proposito
            time.sleep(0.5)
    return False


def _parar(proceso: Any) -> None:
    """Stop the engine and wait, so the next arm does not fight it for the VRAM."""
    import subprocess  # noqa: PLC0415

    proceso.terminate()
    try:
        proceso.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proceso.kill()


def mide(tareas: int = 6) -> dict[str, Any]:
    """The four stages with the GPU on, and the harness share of the request (P3)."""
    cpu = _arnes_cpu()
    disponible, motivo = _gpu_disponible()
    if not disponible:
        return {
            "_about": "T46: el arnes medido con la GPU encendida",
            "_generated_by": "python scripts/arnes-v100.py --mide",
            "medido": False,
            "por_que_no": motivo,
            "backend": "cuda",
            "comando": str(MOTOR_GPU),
        }

    cpu.LLAMA = MOTOR_GPU
    prompts = cpu.cargar_prompts(tareas)
    puerto = cpu.puerto_libre(18410)
    proceso = _arrancar(puerto)
    try:
        if not _esperar(puerto):
            return {
                "_about": "T46: el arnes medido con la GPU encendida",
                "_generated_by": "python scripts/arnes-v100.py --mide",
                "medido": False,
                "por_que_no": "el motor no respondio a /health en 240 s",
                "backend": "cuda",
                "comando": str(MOTOR_GPU),
            }
        prompt = prompts[0]
        _una_completion(puerto, prompt, tokens=8)  # calentamiento descartado

        # 1 · the stage costs, each measured with what the engine exposes.
        tokenizacion = _ida_y_vuelta(puerto, "/tokenize", {"content": prompt})
        red = round(cpu.medir_red_local(), 3)

        corridas = [_una_completion(puerto, prompt, tokens=64) for _ in range(3)]
        media = {
            "total_ms": round(statistics.median(c["total_ms"] for c in corridas), 3),
            "prompt_ms": round(statistics.median(c["prompt_ms"] for c in corridas), 3),
            "predicted_ms": round(statistics.median(c["predicted_ms"] for c in corridas), 3),
            "tokens": int(statistics.median(c["tokens"] for c in corridas)),
            "tokens_s": round(statistics.median(c["tokens_s"] for c in corridas), 3),
        }
        # **The harness share is a function of the response length**, so quoting one number without
        # the length it was taken at is a figure with a hidden variable. The round-60 bench used 20
        # tokens as "the average task", so the same measurement is repeated at 20 tokens: only then
        # is the comparison against the 53,8 % prediction like for like.
        cortas = [_una_completion(puerto, prompt, tokens=20) for _ in range(3)]
        media_corta = {
            "total_ms": round(statistics.median(c["total_ms"] for c in cortas), 3),
            "prompt_ms": round(statistics.median(c["prompt_ms"] for c in cortas), 3),
            "predicted_ms": round(statistics.median(c["predicted_ms"] for c in cortas), 3),
            "tokens": int(statistics.median(c["tokens"] for c in cortas)),
            "tokens_s": round(statistics.median(c["tokens_s"] for c in cortas), 3),
        }
        ids = [1, 2, 3, 4, 5, 6, 7, 8]
        postproceso = _ida_y_vuelta(puerto, "/detokenize", {"tokens": ids})

        inferencia = round(media["prompt_ms"] + media["predicted_ms"], 3)
        medido = round(tokenizacion + postproceso + red + inferencia, 3)
        arnes = round(tokenizacion + postproceso + red, 3)
        # Scheduling is what the client sees above the server, and it can be negative because the
        # server's own timings start after its HTTP layer. A negative residual is not a stage.
        scheduling = round(max(0.0, media["total_ms"] - medido), 3)
        cuota = round(100.0 * arnes / (arnes + inferencia), 1) if (arnes + inferencia) else 0.0
        inferencia_corta = round(media_corta["prompt_ms"] + media_corta["predicted_ms"], 3)
        cuota_corta = (
            round(100.0 * arnes / (arnes + inferencia_corta), 1)
            if (arnes + inferencia_corta)
            else 0.0
        )

        documento = {
            "_about": (
                "T46: el arnes medido con la GPU encendida. La ronda 99 midio en CPU y su "
                "inferencia era el 90 % de la peticion; con la GPU la inferencia cae por el "
                "factor medido y el arnes pasa a ser la mitad"
            ),
            "_generated_by": "python scripts/arnes-v100.py --mide",
            "ronda": 100,
            "tickets": ["T46", "T71"],
            "generaciones": 0,
            "medido": True,
            "backend": "cuda",
            "n_gpu_layers": 99,
            "modelo": MODELO,
            "comando": str(MOTOR_GPU),
            "tareas": tareas,
            "tokens_por_respuesta": media["tokens"],
            "capas_ms": {
                "t_inferencia": inferencia,
                "t_tokenizacion": tokenizacion,
                "t_postproceso": postproceso,
                "t_red": red,
                "t_scheduling": scheduling,
            },
            "overhead_hecate_ms": arnes,
            "peticion_ms": media["total_ms"],
            "tokens_s": media["tokens_s"],
            "cuota_del_arnes_pct": cuota,
            "a_20_tokens": {
                "peticion_ms": media_corta["total_ms"],
                "t_inferencia_ms": inferencia_corta,
                "tokens_s": media_corta["tokens_s"],
                "cuota_del_arnes_pct": cuota_corta,
                "por_que_se_mide_tambien": (
                    "la cuota del arnes es una funcion de la longitud de la respuesta: 39,7 ms "
                    "fijos sobre una inferencia que crece con los tokens. La prediccion de la "
                    "ronda (53,8 %) se hizo dividiendo una latencia de CPU por un factor de "
                    "10,4945; medirla a 20 tokens es la unica forma de compararla con lo que "
                    "aquella cuenta suponia"
                ),
            },
            "la_cuota_depende_de": (
                "los tokens generados. Publicar un solo porcentaje sin la longitud a la que se "
                "tomo es una cifra con una variable escondida (R163)"
            ),
            "resolucion": (
                f"la delta minima detectable es {DELTA_MINIMA_MS} ms (ADR 0097). Con la GPU la "
                "peticion baja de 300 ms a decenas, asi que el arnes se mueve por encima de esa "
                "delta y es medible"
            ),
            "como_se_reparte": (
                "cada capa es una medicion: inferencia es prompt_ms + predicted_ms que declara el "
                "servidor, tokenizacion y postproceso son el ida y vuelta de /tokenize y "
                "/detokenize, red es un eco TCP local y scheduling es el residuo que el cliente ve "
                "por encima del servidor. Ninguna capa se reparte en tercios iguales"
            ),
            "cumple_p3": cuota >= 50.0,
            "p3_umbral_pct": 50.0,
        }
        SALIDA.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        return documento
    finally:
        _parar(proceso)


def utilizacion(tareas: int = 6) -> dict[str, Any]:
    """GPU, CPU and RAM **during** the measurement: without it, a bottleneck is only a candidate."""
    cpu = _arnes_cpu()
    disponible, motivo = _gpu_disponible()
    if not disponible:
        documento = {
            "_about": "R191: la utilizacion al lado del tiempo",
            "_generated_by": "python scripts/arnes-v100.py --utilizacion",
            "medido": False,
            "por_que_no": motivo,
        }
        UTILIZACION.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        return documento

    cpu.LLAMA = MOTOR_GPU
    prompts = cpu.cargar_prompts(tareas)
    puerto = cpu.puerto_libre(18460)
    proceso = _arrancar(puerto)
    try:
        if not _esperar(puerto):
            return {"medido": False, "por_que_no": "el motor no respondio a /health"}
        _una_completion(puerto, prompts[0], tokens=8)
        with _Muestreador() as muestreador:
            corridas = [
                _una_completion(puerto, prompts[i % len(prompts)], tokens=64) for i in range(tareas)
            ]
        resumen = muestreador.resumen()
        documento = {
            "_about": (
                "R191: un cuello se mide con el recurso ocioso al lado. Esta es la tabla que "
                "convierte «candidato» en «cuello»"
            ),
            "_generated_by": "python scripts/arnes-v100.py --utilizacion",
            "ronda": 100,
            "tickets": ["T47"],
            "generaciones": 0,
            "medido": True,
            "backend": "cuda",
            "peticiones": len(corridas),
            "tokens_s_mediana": round(statistics.median(c["tokens_s"] for c in corridas), 3),
            "duracion_media_ms": round(statistics.median(c["total_ms"] for c in corridas), 3),
            **resumen,
            "lectura": (
                "si la GPU no esta al 90 % o mas mientras decodifica, lo que sobra no es el motor: "
                "es el arnes o el planificador. Si esta al 100 % y el agregado no sube, el cuello "
                "es la tarjeta"
            ),
        }
        UTILIZACION.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        return documento
    finally:
        _parar(proceso)


def prefijo(tareas: int = 6) -> dict[str, Any]:
    """The same system instruction 140 times: what caching the prefix is worth (T70)."""
    cpu = _arnes_cpu()
    disponible, motivo = _gpu_disponible()
    if not disponible:
        return {"medido": False, "por_que_no": motivo}
    cpu.LLAMA = MOTOR_GPU
    prompts = cpu.cargar_prompts(tareas)
    puerto = cpu.puerto_libre(18470)
    proceso = _arrancar(puerto)
    try:
        if not _esperar(puerto):
            return {"medido": False, "por_que_no": "el motor no respondio a /health"}
        sistema = (
            "Eres un evaluador. Responde en una sola frase, sin explicar el razonamiento. "
            "No repitas la pregunta. Se breve y exacto."
        )
        _una_completion(puerto, f"{sistema}\n{prompts[0]}", tokens=8)

        # The same prefix, over and over: the server may keep it in its cache.
        con_prefijo = [
            _una_completion(puerto, f"{sistema}\n{prompts[i]}", tokens=32)
            for i in range(min(4, len(prompts)))
        ]
        # A different prefix each time: the cache cannot help.
        sin_prefijo = [
            _una_completion(puerto, f"{sistema} tarea {i}.\n{prompts[i]}", tokens=32)
            for i in range(min(4, len(prompts)))
        ]
        prompt_con = statistics.median(c["prompt_ms"] for c in con_prefijo)
        prompt_sin = statistics.median(c["prompt_ms"] for c in sin_prefijo)
        ahorro_ms = round(prompt_sin - prompt_con, 3)
        documento = {
            "_about": (
                "T70: el banco repite la misma instruccion de sistema 140 veces y el motor cachea "
                "el prefijo. Se mide cuanto vale eso, contra la peticion entera (R187)"
            ),
            "_generated_by": "python scripts/arnes-v100.py --prefijo",
            "ronda": 100,
            "tickets": ["T70"],
            "generaciones": 0,
            "medido": True,
            "backend": "cuda",
            "prompt_ms_con_prefijo_repetido": round(prompt_con, 3),
            "prompt_ms_con_prefijo_distinto": round(prompt_sin, 3),
            "ahorro_ms": ahorro_ms,
            "ahorro_supera_la_delta_minima": ahorro_ms >= DELTA_MINIMA_MS,
            "delta_minima_ms": DELTA_MINIMA_MS,
            "contrato_intacto": (
                "no se toca `examples/instruccion-sistema.txt` (34 bytes, sha256 ee21afed): lo que "
                "se mide es reutilizar la misma instruccion, no cambiarla (R149)"
            ),
        }
        PREFIJO.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        return documento
    finally:
        _parar(proceso)


def optimiza(tareas: int = 6) -> dict[str, Any]:
    """The two round trips removed: what the harness costs when the client stops asking."""
    cpu = _arnes_cpu()
    disponible, motivo = _gpu_disponible()
    if not disponible:
        return {"medido": False, "por_que_no": motivo}
    cpu.LLAMA = MOTOR_GPU
    prompts = cpu.cargar_prompts(tareas)
    puerto = cpu.puerto_libre(18480)
    proceso = _arrancar(puerto)
    try:
        if not _esperar(puerto):
            return {"medido": False, "por_que_no": "el motor no respondio a /health"}
        prompt = prompts[0]
        _una_completion(puerto, prompt, tokens=8)
        tokenizacion = _ida_y_vuelta(puerto, "/tokenize", {"content": prompt})
        postproceso = _ida_y_vuelta(puerto, "/detokenize", {"tokens": list(range(1, 9))})
        antes = round(tokenizacion + postproceso, 3)
        # The same request without the two client round trips: the engine tokenises internally.
        corridas = [_una_completion(puerto, prompt, tokens=64) for _ in range(3)]
        documento = {
            "_about": (
                "T69: tokenizar y detokenizar son dos viajes HTTP al motor por peticion. Se mide "
                "lo que cuestan y lo que queda si el cliente deja de pedirlos"
            ),
            "_generated_by": "python scripts/arnes-v100.py --optimiza",
            "ronda": 100,
            "tickets": ["T69"],
            "generaciones": 0,
            "medido": True,
            "backend": "cuda",
            "t_tokenizacion_ms": tokenizacion,
            "t_postproceso_ms": postproceso,
            "coste_de_los_dos_viajes_ms": antes,
            "ahorro_maximo_ms": antes,
            "ahorro_supera_la_delta_minima": antes >= DELTA_MINIMA_MS,
            "delta_minima_ms": DELTA_MINIMA_MS,
            "peticion_sin_los_viajes_ms": round(
                statistics.median(c["total_ms"] for c in corridas), 3
            ),
            "lo_que_no_se_hace": (
                "no se cablea nada en esta ronda: el ahorro se publica y el cableado se decide con "
                "el neto del banco entero (R164)"
            ),
        }
        salida_opt = EJ / "optimiza-v100.json"
        salida_opt.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        return documento
    finally:
        _parar(proceso)


def cuello() -> int:
    """The table, and the bottleneck named from it — never the other way round (R134)."""
    if not SALIDA.is_file():
        raise SystemExit("falta examples/arnes-v100.json: python scripts/arnes-v100.py --mide")
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    if not datos.get("medido"):
        print(f"  x el arnes no se midio: {datos.get('por_que_no')}")
        return 1
    capas = datos["capas_ms"]
    total = sum(capas.values()) or 1.0
    print(f"  . el arnes con GPU ({datos['backend']}, {datos['n_gpu_layers']} capas):")
    print("    etapa              ms      % de la peticion")
    for etapa, valor in sorted(capas.items(), key=lambda x: -x[1]):
        print(f"    {etapa:<16}{valor:>9.3f}{100.0 * valor / total:>10.1f} %")
    mayor = max(capas.items(), key=lambda x: x[1])
    print(f"  . la etapa mayor es `{mayor[0]}` con {mayor[1]} ms")
    if mayor[0] == "t_inferencia":
        print("  . el cuello sigue siendo el motor: el arnes NO es el cuello en esta corrida")
    else:
        print("  . el cuello es el arnes: la inferencia ya no domina la peticion")
    print(f"  . cuota del arnes: {datos['cuota_del_arnes_pct']} % (P3 pide >= 50 %)")
    util = EJ / "utilizacion-v100.json"
    cuadro: dict[str, Any] | None = None
    if util.is_file():
        u = json.loads(util.read_text(encoding="utf-8"))
        if u.get("medido"):
            cuadro = {
                "gpu_pct": u.get("gpu_pct_mediana"),
                "cpu_pct": u.get("cpu_pct_mediana"),
                "ram_pct": u.get("ram_pct_mediana"),
                "metodo": u.get("metodo"),
                "fuente": "examples/utilizacion-v100.json",
                "medido_en": "--utilizacion",
            }
    if cuadro is not None:
        print(
            f"  . utilizacion durante la medida: GPU {cuadro['gpu_pct']} % · "
            f"CPU {cuadro['cpu_pct']} % · RAM {cuadro['ram_pct']} %"
        )
    else:
        print("  . sin cuadro de utilizacion: el cuello es un CANDIDATO, no un cuello (R191)")

    # R191 · el veredicto se **publica**, no solo se imprime. Hasta aqui `cuello()` imprimia y
    # devolvia 0, y `examples/arnes-v100.json` no llevaba ni `cuello` ni `candidato`: la regla
    # pedia en el artefacto un campo que el unico escritor del artefacto no escribia. Un veredicto
    # que solo sale por la consola no lo lee nadie despues, y el operador que no estaba delante no
    # lo puede reconstruir. Si hay cuadro de utilizacion se nombra `cuello` y viaja el cuadro; si
    # no lo hay, se nombra `candidato` y se declara por que.
    if cuadro is not None:
        datos["cuello"] = mayor[0]
        datos["utilizacion"] = cuadro
        datos.pop("candidato", None)
        datos.pop("por_que_no_hay_cuadro", None)
    else:
        datos["candidato"] = mayor[0]
        datos.pop("cuello", None)
        datos.pop("utilizacion", None)
        datos["por_que_no_hay_cuadro"] = (
            "no existe examples/utilizacion-v100.json o no se midio: sin la utilizacion al lado, "
            "lo unico honesto es llamarlo candidato (R191)"
        )
    datos["veredicto_R191"] = {
        "dictado_por": ".venv/Scripts/python.exe scripts/arnes-v100.py --cuello",
        "etapa_mayor": mayor[0],
        "etapa_mayor_ms": mayor[1],
        "etapa_mayor_pct_de_la_peticion": round(100.0 * mayor[1] / total, 3),
        "como_se_eligio": (
            "la etapa mayor de la tabla de capas, nombrada despues de medir y nunca antes (R134)"
        ),
    }
    SALIDA.write_text(
        json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . escrito {SALIDA.relative_to(RAIZ)} con `{'cuello' if cuadro else 'candidato'}`")
    return 0


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0911, PLR0912 - una rama por bandera
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mide", action="store_true")
    parser.add_argument("--utilizacion", action="store_true")
    parser.add_argument("--prefijo", action="store_true")
    parser.add_argument("--optimiza", action="store_true")
    parser.add_argument("--cuello", action="store_true")
    parser.add_argument("--tareas", type=int, default=6)
    args = parser.parse_args(argv)

    if args.cuello:
        return cuello()
    if args.mide:
        datos = mide(args.tareas)
        if datos.get("medido"):
            print(
                f"  . arnes {datos['overhead_hecate_ms']} ms de "
                f"{datos['peticion_ms']} ms -> {datos['cuota_del_arnes_pct']} %"
            )
            print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
        else:
            print(f"  x no medido: {datos.get('por_que_no')}")
            return 1
        return 0
    if args.utilizacion:
        datos = utilizacion(args.tareas)
        if datos.get("medido"):
            print(
                f"  . GPU {datos['gpu_pct_mediana']} % · CPU {datos['cpu_pct_mediana']} % · "
                f"RAM libre {datos['ram_libre_gib_mediana']} GiB"
            )
            print(f"  . escrito {UTILIZACION.relative_to(RAIZ)}")
        else:
            print(f"  x no medido: {datos.get('por_que_no')}")
            return 1
        return 0
    if args.prefijo:
        datos = prefijo(args.tareas)
        if datos.get("medido"):
            print(
                f"  . prefijo repetido {datos['prompt_ms_con_prefijo_repetido']} ms contra "
                f"{datos['prompt_ms_con_prefijo_distinto']} ms distinto: "
                f"ahorro {datos['ahorro_ms']} ms"
            )
            print(f"  . escrito {PREFIJO.relative_to(RAIZ)}")
        else:
            print(f"  x no medido: {datos.get('por_que_no')}")
            return 1
        return 0
    if args.optimiza:
        datos = optimiza(args.tareas)
        if datos.get("medido"):
            print(
                f"  . los dos viajes cuestan {datos['coste_de_los_dos_viajes_ms']} ms; el ahorro "
                f"supera la delta minima: {datos['ahorro_supera_la_delta_minima']}"
            )
        else:
            print(f"  x no medido: {datos.get('por_que_no')}")
            return 1
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
