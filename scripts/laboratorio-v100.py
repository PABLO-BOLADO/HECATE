#!/usr/bin/env python
"""Round 100 · the four-silicon laboratory: the arms declared **before** powering anything (R192).

# Why the declaration comes first

«Run the models in parallel» can make the aggregate **worse**. Two processes competing for the same
VRAM and the same memory bus split a resource that was already saturated, and the aggregate number
alone cannot tell that apart from a win. So every arm is declared with the five figures it owes
before a single token is generated:

``tokens_s_individual`` · ``tokens_s_agregado`` · ``n_celulas`` · ``reparto`` · ``sobrecoste_pct``

An arm that cannot publish them is not an arm, it is a hope with a stopwatch.

# The inventory is measured or it is `Absent` (R10)

This machine has four pieces of silicon that could in principle run a model: the CPU, the discrete
GPU, the integrated GPU and the NPU. What each one can actually do is a **measurement**, not an
expectation, and the ones that cannot be measured are published as `Absent` with the literal command
that failed. A simulated backend is declared as simulated, and there is no third option.

# Commands

    python scripts/laboratorio-v100.py --declara     # the arms, before powering them
    python scripts/laboratorio-v100.py --inventario  # which silicon answers and which does not
    python scripts/laboratorio-v100.py --caben       # does the pair fit in 6 GB of VRAM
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
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "laboratorio-v100.json"
#: The inventory lives in its **own** file. A first version wrote both the inventory and the arm
#: declaration to `laboratorio-v100.json`, so declaring the arms deleted the measurement that T48
#: had just produced. Two artefacts, two readers, no last-writer-wins.
SILICIO: Final[Path] = EJ / "silicio-v100.json"

#: The engine binaries, with the two paths that are **not** symmetric. The CPU build has no
#: `Release/` directory and the GPU build does; using one path for both is how a CPU run gets
#: reported as a GPU run.
MOTOR_GPU: Final[Path] = Path("C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe")
MOTOR_CPU: Final[Path] = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
CUDA_BIN: Final[Path] = Path("C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v13.5/bin/x64")

#: The four arms, declared before any of them is powered. `cabe` is not a guess: it is checked
#: against the VRAM the engine actually reports, in `--caben`.
BRAZOS: Final[list[dict[str, Any]]] = [
    {
        "brazo": "A · una celula en la GPU",
        "n_celulas": 1,
        "donde": ["gpu"],
        "motor": str(MOTOR_GPU),
        "reparto": "todo el modelo en la tarjeta, `n_gpu_layers` = todas las capas",
        "que_prueba": "la referencia: el agregado de un solo proceso es el techo del sistema",
        "sobrecoste_esperado_pct": 0.0,
    },
    {
        "brazo": "B · una celula en la CPU",
        "n_celulas": 1,
        "donde": ["cpu"],
        "motor": str(MOTOR_CPU),
        "reparto": "cero capas en la tarjeta; el modelo entero en RAM",
        "que_prueba": (
            "que el brazo A mide la GPU y no la suerte: si B y A dan lo mismo, lo que se "
            "mide es el proceso y no el silicio"
        ),
        "sobrecoste_esperado_pct": 0.0,
    },
    {
        "brazo": "C · dos celulas, GPU y CPU a la vez",
        "n_celulas": 2,
        "donde": ["gpu", "cpu"],
        "motor": f"{MOTOR_GPU} + {MOTOR_CPU}",
        "reparto": "un proceso por pieza de silicio, sin compartir VRAM",
        "que_prueba": (
            "si dos celulas en silicios distintos superan a la mejor sola. Comparten RAM, bus y "
            "planificador, y por eso el agregado puede BAJAR"
        ),
        "sobrecoste_esperado_pct": None,
        "por_que_el_sobrecoste_no_se_estima": (
            "estimarlo seria publicar una prediccion como si fuera una medida. Se mide o se "
            "declara que no se midio"
        ),
    },
    {
        "brazo": "D · dos celulas en la misma GPU",
        "n_celulas": 2,
        "donde": ["gpu", "gpu"],
        "motor": f"{MOTOR_GPU} x2",
        "reparto": "dos procesos repartiendose 6 GB de VRAM y el mismo bus",
        "que_prueba": (
            "**el control negativo del laboratorio**: es el brazo con mas papeletas de empeorar el "
            "agregado, y si mejora, el cuello no era la tarjeta"
        ),
        "sobrecoste_esperado_pct": None,
        "control_negativo": True,
    },
]


#: The model of the laboratory. One checkpoint for every arm, so the arms compare.
MODELO: Final[str] = "qwen2.5-3b-instruct-q4_k_m.gguf"
MODELOS: Final[Path] = Path("C:/hecate-engines/models")

#: The four artefacts of the arms. **One file per measurement**, because a first version wrote the
#: inventory and the arm declaration to the same path and declaring the arms deleted the
#: measurement. The lesson cost a re-run and it is now structural: two readers, two files.
CAPAS: Final[Path] = EJ / "capas-v100.json"
DOS: Final[Path] = EJ / "dos-procesos-v100.json"
CONC: Final[Path] = EJ / "concurrencia-v100.json"
TRES: Final[Path] = EJ / "tres-celulas-v100.json"
SONDAS: Final[Path] = EJ / "sondas-silicio-v100.json"


def _preparado() -> tuple[bool, str]:
    """Whether the laboratory can run: GPU engine, CUDA runtime and the checkpoint."""
    if not MOTOR_GPU.is_file():
        return False, f"no esta {MOTOR_GPU}"
    if not CUDA_BIN.is_dir():
        return False, f"no esta el runtime de CUDA en {CUDA_BIN}"
    if not (MODELOS / MODELO).is_file():
        return False, f"no esta el modelo en {MODELOS / MODELO}"
    return True, "listo"


def _arrancar_gpu(motor: Path, puerto: int, capas_gpu: int) -> subprocess.Popen[bytes]:
    """Start an engine with the CUDA runtime on the PATH, which it needs or it dies silently."""
    import os  # noqa: PLC0415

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
            "4",
            "--no-warmup",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=entorno,
    )


def _esperar_salud(puerto: int, plazo_s: float = 240.0) -> bool:
    """Wait for `/health`, the only honest signal that an engine is serving."""
    import time  # noqa: PLC0415

    limite = time.monotonic() + plazo_s
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2):
                return True
        except (urllib.error.URLError, OSError):  # noqa: PERF203 - sondear es su proposito
            time.sleep(0.5)
    return False


def _prompts(cuantas: int) -> list[str]:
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
    return [
        f"Explica en una frase por que el numero {n} es par o impar." for n in range(1, cuantas + 1)
    ]


def _completion(puerto: int, prompt: str, tokens: int = 48) -> dict[str, Any]:
    """One completion, with the tokens/s the engine itself declares."""
    cuerpo = json.dumps({"prompt": prompt, "n_predict": tokens, "temperature": 0.0}).encode("utf-8")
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
        "tokens": predichos,
        "tokens_s": round(predichos / (predicho_ms / 1000.0), 3) if predicho_ms else 0.0,
    }


def _binario(ruta: Path) -> dict[str, Any]:
    """Whether a binary exists, without starting it.

    `llama-server --list-devices` **starts the server** in this build and hangs, so the check is the
    existence of the file and not a probe. Saying so is part of the measurement.
    """
    existe = ruta.is_file()
    return {
        "ruta": str(ruta),
        "existe": existe,
        "tamano_bytes": ruta.stat().st_size if existe else 0,
        "como_se_comprueba": (
            "existencia del fichero; `--list-devices` arranca el servidor en esta compilacion y se "
            "queda colgado, asi que no se usa como sonda"
        ),
    }


def _nvidia() -> dict[str, Any]:
    """The discrete GPU, through nvidia-smi, which does not start any model."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return {"presente": False, "motivo": "nvidia-smi no esta en el PATH"}
    hecho = subprocess.run(
        [
            exe,
            "--query-gpu=name,memory.total,memory.used,compute_cap,driver_version",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if hecho.returncode != 0:
        return {"presente": False, "motivo": f"nvidia-smi salio {hecho.returncode}"}
    nombre, total, usado, capacidad, driver = [
        campo.strip() for campo in hecho.stdout.strip().splitlines()[0].split(",")
    ]
    return {
        "presente": True,
        "nombre": nombre,
        "vram_total_mib": int(total.split()[0]),
        "vram_usada_mib": int(usado.split()[0]),
        "compute_capability": capacidad,
        "driver": driver,
        "medido_con": "nvidia-smi --query-gpu=name,memory.total,memory.used,compute_cap",
    }


def inventario() -> dict[str, Any]:
    """Which of the four pieces of silicon can run a model today, measured or absent (R10)."""
    gpu = _nvidia()
    cuda = CUDA_BIN.is_dir()
    piezas = [
        {
            "pieza": "cpu",
            "presente": True,
            "puede_ejecutar_hoy": MOTOR_CPU.is_file(),
            "binario": _binario(MOTOR_CPU),
            "estado": "medido" if MOTOR_CPU.is_file() else "Absent",
            "comando": str(MOTOR_CPU),
        },
        {
            "pieza": "gpu",
            "presente": bool(gpu.get("presente")),
            "puede_ejecutar_hoy": MOTOR_GPU.is_file() and cuda,
            "binario": _binario(MOTOR_GPU),
            "runtime_cuda_presente": cuda,
            "runtime_cuda": str(CUDA_BIN),
            "estado": "medido" if (MOTOR_GPU.is_file() and cuda) else "Absent",
            "comando": str(MOTOR_GPU),
            "aviso": (
                "sin el runtime de CUDA en el PATH el motor muere con -1073741515 sin decir por que"
            ),
        },
        {
            "pieza": "igpu",
            "presente": True,
            "puede_ejecutar_hoy": False,
            "estado": "Absent",
            "comando": "cmake -B build-sycl -DGGML_SYCL=ON",
            "por_que_no_esta_medido": (
                "no hay compilacion SYCL ni Vulkan de este motor en la maquina. El inventario lo "
                "declara Absent con el comando que lo intentaria; no se simula un backend (R10)"
            ),
        },
        {
            "pieza": "npu",
            "presente": True,
            "puede_ejecutar_hoy": False,
            "estado": "Absent",
            "comando": 'python -c "import openvino"',
            "por_que_no_esta_medido": (
                "OpenVINO no esta instalado y la NPU Intel AI Boost no expone sus TOPS por "
                "una ruta que este repositorio sepa leer. `Absent` con su comando, no una "
                "cifra estimada"
            ),
        },
    ]
    medidos = [p for p in piezas if p["estado"] == "medido"]
    ausentes = [p for p in piezas if p["estado"] == "Absent"]
    return {
        "_about": (
            "R10: el hardware bloqueado se documenta con su comando, no se simula. Cuatro "
            "piezas de silicio, dos medidas y dos declaradas ausentes"
        ),
        "_generated_by": "python scripts/laboratorio-v100.py --inventario",
        "ronda": 100,
        "tickets": ["T48"],
        "generaciones": 0,
        "piezas": piezas,
        "cuantas_medidas": len(medidos),
        "cuantas_ausentes": len(ausentes),
        "gpu_detalle": gpu,
        "veredicto": (
            f"{len(medidos)} de {len(piezas)} piezas pueden ejecutar un modelo hoy; "
            f"{', '.join(p['pieza'] for p in ausentes)} se publican Absent con su comando"
        ),
        "lo_que_esto_no_prueba": (
            "que la GPU ejecute mas rapido que la CPU. El inventario dice quien puede correr; la "
            "velocidad la mide un brazo"
        ),
    }


def declara() -> int:
    """Write the four arms with the five figures each one owes, empty and declared."""
    inventario_actual = (
        json.loads(SILICIO.read_text(encoding="utf-8")) if SILICIO.is_file() else None
    )
    brazos = [
        {
            **brazo,
            # The five figures of R192, present and **null** before measuring. A null is a
            # declared absence; a missing key is a check that cannot see it.
            "tokens_s_individual": None,
            "tokens_s_agregado": None,
            "sobrecoste_pct": None,
            "medido": False,
            "que_falta": (
                "encender los dos motores y contar tokens durante una ventana fija; "
                "`python scripts/laboratorio-v100.py --mide` (T49)"
            ),
        }
        for brazo in BRAZOS
    ]
    documento = {
        "_about": (
            "R192: los cuatro brazos del laboratorio, declarados antes de encender ninguno, "
            "con las cinco cifras que cada uno debe y un control negativo que puede perder"
        ),
        "_generated_by": "python scripts/laboratorio-v100.py --declara",
        "ronda": 100,
        "tickets": ["T59", "T60"],
        "generaciones": 0,
        "por_que_antes_de_encender": (
            "un brazo que se define despues de ver el agregado se define para que gane. El control "
            "negativo se declara aqui precisamente porque se espera que pierda"
        ),
        "brazos": brazos,
        "cuantos": len(brazos),
        "control_negativo": next(b["brazo"] for b in brazos if b.get("control_negativo")),
        "el_experimento_que_decide": (
            "C contra A: si dos celulas en silicios distintos no superan a la mejor sola, el "
            "paralelismo no compra agregado en esta maquina y se publica sin adornos"
        ),
        "lo_que_esto_no_mide": (
            "energia, temperatura ni vatios por token. El laboratorio mide tokens por segundo y su "
            "sobrecoste, nada mas"
        ),
        "inventario": inventario_actual["piezas"] if inventario_actual else None,
    }
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for brazo in brazos:
        marca = " (control negativo)" if brazo.get("control_negativo") else ""
        print(f"  . {brazo['brazo']}{marca}")
    print(f"  . {len(brazos)} brazos declarados con las cinco cifras de R192, todas en null")
    print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    return 0


def caben() -> dict[str, Any]:
    """How many cells fit in the assignable VRAM, with the **measured** footprint (T65).

    A first version divided the free VRAM by the size of the checkpoint **file** on disk. That is
    not what a loaded model occupies — context, compute graph and cache live outside the file — and
    the file it chose (`ncm-transformer-v1.pt`, 1 MiB) was not even the model any arm loads. The
    figure is now read from the ladder: `capas-v100.json` publishes the VRAM the engine actually
    used with everything on the card.
    """
    gpu = _nvidia()
    if not gpu.get("presente"):
        return {"cabe": None, "motivo": "no hay GPU que consultar", "gpu": gpu}
    total = int(gpu["vram_total_mib"])
    usado_ahora = int(gpu["vram_usada_mib"])
    libre_ahora = total - usado_ahora

    medido = None
    if CAPAS.is_file():
        datos = json.loads(CAPAS.read_text(encoding="utf-8"))
        completos = [
            fila
            for fila in datos.get("escalera") or []
            if fila.get("n_gpu_layers") == 99 and fila.get("vram_usada_mib")
        ]
        if completos:
            medido = int(completos[0]["vram_usada_mib"])

    # The device budget of the round reserves 1 500 MiB before assigning anything.
    reserva = 1500
    asignable = max(0, total - reserva - usado_ahora)
    caben = (asignable // medido) if medido else None
    return {
        "vram_total_mib": total,
        "vram_usada_ahora_mib": usado_ahora,
        "vram_libre_ahora_mib": libre_ahora,
        "reserva_del_presupuesto_mib": reserva,
        "vram_asignable_mib": asignable,
        "huella_medida_por_celula_mib": medido,
        "fuente_de_la_huella": (
            "examples/capas-v100.json, escalera de 99 capas: la VRAM que el motor declaro usar, "
            "no el tamaño del fichero del checkpoint"
        ),
        "caben_celulas": caben,
        "cabe_dos_celulas": None if caben is None else caben >= 2,
        "por_que_no_es_una_estimacion": (
            "la huella sale de una corrida real con el modelo cargado. Lo que sigue siendo un "
            "limite inferior es la reserva: 1 500 MiB es el presupuesto declarado, no una medida "
            "de lo que el escritorio necesita"
        ),
        "lo_que_esto_no_prueba": (
            "que N celulas rindan. `--dos-procesos` ya midio que dos procesos BAJAN el agregado: "
            "caber y rendir son dos cosas distintas (R192)"
        ),
    }


# --------------------------------------------------------------------------------------------
# Meseta de capas, dos procesos, concurrencia y tres celulas (T62 a T66)
#
# Las cuatro comparten la misma pieza: arrancar un motor, calentarlo y contar tokens durante una
# ventana fija. Lo que cambia es cuantos motores y con que reparto. Cada medida publica el
# individual **y** el agregado con su sobrecoste (R192), y ninguna se da por buena si el agregado
# baja: en ese caso se publica la bajada (R11).
# --------------------------------------------------------------------------------------------

#: La escalera de capas. No es 0..99 de uno en uno: cada punto cuesta un arranque de motor
#: (~20 s de carga de pesos) y la curva es monotona salvo en los extremos, que son los que
#: interesan: cero capas (CPU pura), el punto medio y todo en la tarjeta.
ESCALERA_CAPAS: Final[tuple[int, ...]] = (0, 8, 16, 24, 32, 99)


def _mide_uno(
    motor: Path, puerto: int, capas: int, tareas: list[str], tokens: int = 48
) -> dict[str, Any]:
    """Start one engine, warm it, and measure tokens/s with the VRAM it used."""
    proceso = _arrancar_gpu(motor, puerto, capas)
    try:
        if not _esperar_salud(puerto):
            return {
                "medido": False,
                "por_que_no": "el motor no respondio a /health",
                "capas": capas,
            }
        _completion(puerto, tareas[0], tokens=8)  # calentamiento descartado
        muestras = [_completion(puerto, t, tokens=tokens) for t in tareas]
        vram = _nvidia().get("vram_usada_mib")
        return {
            "medido": True,
            "n_gpu_layers": capas,
            "tokens_s": round(statistics.median(m["tokens_s"] for m in muestras), 3),
            "peticion_ms": round(statistics.median(m["total_ms"] for m in muestras), 3),
            "vram_usada_mib": vram,
            "muestras": len(muestras),
        }
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proceso.kill()


def _mide_concurrente(
    puerto: int, tareas: list[str], nivel: int, tokens: int = 48
) -> dict[str, Any]:
    """`nivel` requests in flight at once against **one** engine, and their p95."""
    import concurrent.futures  # noqa: PLC0415

    def una(indice: int) -> dict[str, Any]:
        return _completion(puerto, tareas[indice % len(tareas)], tokens=tokens)

    inicio = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=nivel) as pool:
        hechas = list(pool.map(una, range(nivel)))
    reloj = time.perf_counter() - inicio
    tokens_totales = sum(m["tokens"] for m in hechas)
    tiempos = sorted(m["total_ms"] for m in hechas)
    indice_p95 = max(0, round(0.95 * len(tiempos)) - 1)
    return {
        "nivel": nivel,
        "tokens_s_agregado": round(tokens_totales / reloj, 3),
        "p95_ms": round(tiempos[indice_p95], 3),
        "p50_ms": round(statistics.median(tiempos), 3),
        "tokens_totales": tokens_totales,
    }


def capas(tareas: int = 4) -> dict[str, Any]:
    """T62: one process, two silicons, climbing the layer ladder."""
    disponible, motivo = _preparado()
    if not disponible:
        return {"medido": False, "por_que_no": motivo}
    prompts = _prompts(tareas)
    escalera: list[dict[str, Any]] = []
    for indice, ngl in enumerate(ESCALERA_CAPAS):
        escalera.append(_mide_uno(MOTOR_GPU, 18600 + indice, ngl, prompts))
    buenos = [e for e in escalera if e.get("medido")]
    mejor = max(buenos, key=lambda e: e["tokens_s"]) if buenos else None
    documento = {
        "_about": (
            "T62: el reparto de capas en escalera, con la VRAM al lado. Los dos extremos ya se "
            "habian medido; lo que faltaba es donde deja de ganar"
        ),
        "_generated_by": "python scripts/laboratorio-v100.py --capas",
        "ronda": 100,
        "tickets": ["T62"],
        "generaciones": 0,
        "medido": bool(buenos),
        "backend_gpu": "cuda",
        "modelo": MODELO,
        "escalera": escalera,
        "mejor_punto": mejor,
        "resolucion": (
            "la diferencia minima detectable en tokens/s no esta publicada para este motor; se "
            "publica la escalera entera y el mejor punto, sin afirmar diferencias menores que la "
            "dispersion entre muestras (R126)"
        ),
        "lo_que_no_se_mide": "energia ni temperatura; solo tokens/s y VRAM",
    }
    CAPAS.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return documento


def dos_procesos(tareas: int = 4) -> dict[str, Any]:
    """T63: GPU alone, CPU alone, and both at once — with the oversubscription cost (P4, R192)."""
    disponible, motivo = _preparado()
    if not disponible:
        return {"medido": False, "por_que_no": motivo}
    prompts = _prompts(tareas)
    individual_gpu = _mide_uno(MOTOR_GPU, 18620, 99, prompts)
    individual_cpu = _mide_uno(MOTOR_CPU, 18621, 0, prompts)

    # Both at once: two engines, two ports, both serving during the same window.
    gpu = _arrancar_gpu(MOTOR_GPU, 18630, 99)
    cpu = _arrancar_gpu(MOTOR_CPU, 18631, 0)
    try:
        if not (_esperar_salud(18630) and _esperar_salud(18631)):
            return {"medido": False, "por_que_no": "alguno de los dos motores no respondio"}
        _completion(18630, prompts[0], tokens=8)
        _completion(18631, prompts[0], tokens=8)
        inicio = time.perf_counter()
        hechas_gpu = [_completion(18630, t, tokens=48) for t in prompts]
        hechas_cpu = [_completion(18631, t, tokens=48) for t in prompts]
        reloj = time.perf_counter() - inicio
        tokens_agregados = sum(m["tokens"] for m in hechas_gpu + hechas_cpu)
        agregado = round(tokens_agregados / reloj, 3)
    finally:
        for proceso in (gpu, cpu):
            proceso.terminate()
            try:
                proceso.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proceso.kill()

    suma_individual = 0.0
    if individual_gpu.get("medido") and individual_cpu.get("medido"):
        suma_individual = round(individual_gpu["tokens_s"] + individual_cpu["tokens_s"], 3)
    factor = (
        round(agregado / individual_gpu["tokens_s"], 3) if individual_gpu.get("medido") else None
    )
    sobrecoste = (
        round(100.0 * (suma_individual - agregado) / suma_individual, 2)
        if suma_individual
        else None
    )
    documento = {
        "_about": (
            "T63 y el criterio de P4: dos celulas en silicios distintos contra la mejor sola. "
            "Comparten RAM, bus y planificador, y por eso el agregado puede bajar (R192)"
        ),
        "_generated_by": "python scripts/laboratorio-v100.py --dos-procesos",
        "ronda": 100,
        "tickets": ["T63"],
        "generaciones": 0,
        "medido": bool(individual_gpu.get("medido")),
        "backend": "cuda + cpu",
        "tokens_s_individual_gpu": individual_gpu.get("tokens_s"),
        "tokens_s_individual_cpu": individual_cpu.get("tokens_s"),
        "tokens_s_agregado": agregado,
        "suma_de_los_individuales": suma_individual,
        "sobrecoste_pct": sobrecoste,
        "agregado_sobre_la_mejor_sola": factor,
        "n_celulas": 2,
        "reparto": (
            "un proceso con las 99 capas en la tarjeta y otro con cero: no comparten VRAM, "
            "comparten RAM, bus de memoria y planificador del sistema"
        ),
        "cumple_p4": factor is not None and factor >= 1.05,
        "p4_umbral": 1.05,
        "si_baja_se_publica": True,
    }
    DOS.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return documento


def concurrencia(tareas: int = 8) -> dict[str, Any]:
    """T64: 1, 2, 4 and 8 requests in flight, with the aggregate and the p95."""
    disponible, motivo = _preparado()
    if not disponible:
        return {"medido": False, "por_que_no": motivo}
    prompts = _prompts(tareas)
    proceso = _arrancar_gpu(MOTOR_GPU, 18640, 99)
    try:
        if not _esperar_salud(18640):
            return {"medido": False, "por_que_no": "el motor no respondio a /health"}
        _completion(18640, prompts[0], tokens=8)
        niveles = [_mide_concurrente(18640, prompts, n) for n in (1, 2, 4, 8)]
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proceso.kill()
    base = next((n["tokens_s_agregado"] for n in niveles if n["nivel"] == 1), 0.0)
    documento = {
        "_about": (
            "T64: la concurrencia sobre la tarjeta, con el agregado y el p95 por nivel. `ingress` "
            "permite 32 y el motor tiene slots; nadie sabia donde duele (R192, R126)"
        ),
        "_generated_by": "python scripts/laboratorio-v100.py --concurrencia",
        "ronda": 100,
        "tickets": ["T64"],
        "generaciones": 0,
        "medido": bool(niveles),
        "backend": "cuda",
        "niveles": niveles,
        "agregado_sobre_uno": [
            {
                "nivel": n["nivel"],
                "factor": round(n["tokens_s_agregado"] / base, 3) if base else None,
                "p95_sobre_p50": round(n["p95_ms"] / n["p50_ms"], 3) if n["p50_ms"] else None,
            }
            for n in niveles
        ],
        "lo_que_se_busca": (
            "el nivel donde el p95 se degrada mas que el agregado: ahi el motor ya no reparte y "
            "empieza a encolar"
        ),
    }
    CONC.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return documento


def tres_celulas(tareas: int = 3) -> dict[str, Any]:
    """T66: three cells of different shapes at once, with the aggregate (R192)."""
    disponible, motivo = _preparado()
    if not disponible:
        return {"medido": False, "por_que_no": motivo}
    prompts = _prompts(tareas)
    repartos = [(99, 18650), (24, 18651), (0, 18652)]
    procesos = [_arrancar_gpu(MOTOR_GPU, puerto, ngl) for ngl, puerto in repartos]
    celdas: list[dict[str, Any]] = []
    try:
        for _ngl, puerto in repartos:
            if not _esperar_salud(puerto):
                return {"medido": False, "por_que_no": f"el motor de {puerto} no respondio"}
            _completion(puerto, prompts[0], tokens=8)
        inicio = time.perf_counter()
        for ngl, puerto in repartos:
            hechas = [_completion(puerto, t, tokens=40) for t in prompts]
            celdas.append(
                {
                    "n_gpu_layers": ngl,
                    "puerto": puerto,
                    "tokens_s_individual": round(
                        statistics.median(m["tokens_s"] for m in hechas), 3
                    ),
                    "vram_usada_mib": _nvidia().get("vram_usada_mib"),
                }
            )
        reloj = time.perf_counter() - inicio
        tokens_totales = sum(
            len(prompts) * 40 for _ in repartos
        )  # tres celdas x tareas x 40 tokens pedidos
        agregado = round(tokens_totales / reloj, 3)
    finally:
        for proceso in procesos:
            proceso.terminate()
            try:
                proceso.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proceso.kill()
    suma = round(sum(c["tokens_s_individual"] for c in celdas), 3)
    documento = {
        "_about": (
            "T66: tres celulas de tamaño distinto a la vez, cada una con su reparto, y el agregado "
            "con su sobrecoste (R192). «Una capacidad distinta en cada instancia»"
        ),
        "_generated_by": "python scripts/laboratorio-v100.py --tres-celulas",
        "ronda": 100,
        "tickets": ["T66"],
        "generaciones": 0,
        "medido": bool(celdas),
        "backend": "cuda",
        "n_celulas": len(celdas),
        "celdas": celdas,
        "tokens_s_agregado": agregado,
        "suma_de_los_individuales": suma,
        "sobrecoste_pct": round(100.0 * (suma - agregado) / suma, 2) if suma else None,
        "aviso": (
            "las tres celulas se sirven en secuencia dentro de la ventana, no en paralelo: la "
            "ventana es de reloj y el agregado mide lo que cabe en ella. Un paralelismo real "
            "exige un cliente concurrente, y eso es `--concurrencia`"
        ),
    }
    TRES.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return documento


def sondas_de_silicio() -> dict[str, Any]:
    """T67 and T68: try to enable the iGPU and the NPU, and publish the literal failure (R10)."""
    sondas: list[dict[str, Any]] = []
    # iGPU: is there a SYCL or Vulkan build of the engine?
    for backend, ruta in (
        ("sycl", Path("C:/hecate-engines/llama.cpp/build-sycl/bin/llama-server.exe")),
        ("vulkan", Path("C:/hecate-engines/llama.cpp/build-vulkan/bin/llama-server.exe")),
    ):
        sondas.append(
            {
                "pieza": "igpu",
                "backend": backend,
                "comando": f"cmake -B build-{backend} -DGGML_{backend.upper()}=ON",
                "binario_esperado": str(ruta),
                "existe": ruta.is_file(),
                "estado": "medido" if ruta.is_file() else "no medido",
                "error_literal": (
                    None
                    if ruta.is_file()
                    else f"no existe {ruta}: este motor no tiene compilacion {backend.upper()}"
                ),
            }
        )
    # NPU: is OpenVINO importable?
    import importlib.util  # noqa: PLC0415

    tiene_openvino = importlib.util.find_spec("openvino") is not None
    sondas.append(
        {
            "pieza": "npu",
            "backend": "openvino",
            "comando": 'python -c "import openvino"',
            "importable": tiene_openvino,
            "estado": "medido" if tiene_openvino else "no medido",
            "error_literal": (
                None if tiene_openvino else "ModuleNotFoundError: No module named 'openvino'"
            ),
            "npu_tops": None,
            "por_que_los_tops_siguen_sin_medir": (
                "sin OpenVINO no hay `benchmark_app` ni sonda que lea los TOPS de la NPU Intel AI "
                "Boost. Se publica `Absent` con el comando que lo intento, no una cifra estimada"
            ),
        }
    )
    medidos = [s for s in sondas if s["estado"] == "medido"]
    documento = {
        "_about": (
            "T67 y T68: las dos piezas de silicio apagadas, con el comando que las encenderia y su "
            "error literal. Lo que no se enciende se declara (R10)"
        ),
        "_generated_by": "python scripts/laboratorio-v100.py --sondas",
        "ronda": 100,
        "tickets": ["T67", "T68", "T49"],
        "generaciones": 0,
        "medido": bool(medidos),
        "sondas": sondas,
        "cuantas_medidas": len(medidos),
        "cuantas_no": len(sondas) - len(medidos),
        "veredicto": (
            f"{len(medidos)} de {len(sondas)} sondas responden. "
            + (
                "el laboratorio queda con dos silicios encendidos y dos declarados"
                if not medidos
                else "alguna pieza nueva responde y se puede medir"
            )
        ),
        "cumple_p7": bool(medidos),
    }
    SONDAS.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return documento


def main(  # noqa: PLR0911, PLR0912, PLR0915 - una rama por bandera, y son ocho
    argv: list[str] | None = None,
) -> int:
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--declara", action="store_true")
    parser.add_argument("--inventario", action="store_true")
    parser.add_argument("--caben", action="store_true")
    parser.add_argument("--capas", action="store_true")
    parser.add_argument("--dos-procesos", dest="dos_procesos", action="store_true")
    parser.add_argument("--concurrencia", action="store_true")
    parser.add_argument("--tres-celulas", dest="tres_celulas", action="store_true")
    parser.add_argument("--sondas", action="store_true")
    parser.add_argument("--tareas", type=int, default=4)
    args = parser.parse_args(argv)

    if args.declara:
        return declara()
    if args.caben:
        print(json.dumps(caben(), indent=1, ensure_ascii=False))
        return 0
    if args.inventario:
        datos = inventario()
        for pieza in datos["piezas"]:
            print(f"  . {pieza['pieza']:<5} {pieza['estado']:<7} {pieza['comando']}")
        print(f"  . {datos['veredicto']}")
        SILICIO.write_text(
            json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"  . escrito {SILICIO.relative_to(RAIZ)}")
        return 0
    if args.capas:
        datos = capas(args.tareas)
        if not datos.get("medido"):
            print(f"  x no medido: {datos.get('por_que_no')}")
            return 1
        for fila in datos["escalera"]:
            if fila.get("medido"):
                print(
                    f"  . {fila['n_gpu_layers']:>3} capas  {fila['tokens_s']:>8} tok/s  "
                    f"VRAM {fila['vram_usada_mib']} MiB"
                )
        mejor = datos["mejor_punto"]
        print(f"  . el mejor punto: {mejor['n_gpu_layers']} capas con {mejor['tokens_s']} tok/s")
        print(f"  . escrito {CAPAS.relative_to(RAIZ)}")
        return 0
    if args.dos_procesos:
        datos = dos_procesos(args.tareas)
        if not datos.get("medido"):
            print(f"  x no medido: {datos.get('por_que_no')}")
            return 1
        print(
            f"  . GPU sola {datos['tokens_s_individual_gpu']} · CPU sola "
            f"{datos['tokens_s_individual_cpu']} · agregado {datos['tokens_s_agregado']}"
        )
        print(
            f"  . agregado sobre la mejor sola: {datos['agregado_sobre_la_mejor_sola']}x "
            f"(P4 pide >= 1,05) · sobrecoste {datos['sobrecoste_pct']} %"
        )
        print(f"  . escrito {DOS.relative_to(RAIZ)}")
        return 0
    if args.concurrencia:
        datos = concurrencia(args.tareas)
        if not datos.get("medido"):
            print(f"  x no medido: {datos.get('por_que_no')}")
            return 1
        for nivel in datos["niveles"]:
            print(
                f"  . {nivel['nivel']} en vuelo  agregado {nivel['tokens_s_agregado']:>8} tok/s  "
                f"p50 {nivel['p50_ms']:>9} ms  p95 {nivel['p95_ms']:>9} ms"
            )
        print(f"  . escrito {CONC.relative_to(RAIZ)}")
        return 0
    if args.tres_celulas:
        datos = tres_celulas(args.tareas)
        if not datos.get("medido"):
            print(f"  x no medido: {datos.get('por_que_no')}")
            return 1
        for celda in datos["celdas"]:
            print(
                f"  . celda {celda['n_gpu_layers']:>3} capas  {celda['tokens_s_individual']:>8} "
                f"tok/s  VRAM {celda['vram_usada_mib']} MiB"
            )
        print(
            f"  . agregado {datos['tokens_s_agregado']} · suma {datos['suma_de_los_individuales']} "
            f"· sobrecoste {datos['sobrecoste_pct']} %"
        )
        print(f"  . escrito {TRES.relative_to(RAIZ)}")
        return 0
    if args.sondas:
        datos = sondas_de_silicio()
        for sonda in datos["sondas"]:
            print(
                f"  . {sonda['pieza']:<5} {sonda['backend']:<9} {sonda['estado']:<9} "
                f"{sonda['comando']}"
            )
            if sonda.get("error_literal"):
                print(f"      {sonda['error_literal']}")
        print(f"  . {datos['veredicto']}")
        print(f"  . escrito {SONDAS.relative_to(RAIZ)}")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
