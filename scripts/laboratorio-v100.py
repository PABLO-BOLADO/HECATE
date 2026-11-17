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
import subprocess
import sys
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
    """Whether the pair fits: two GPU cells against the VRAM the engine reports."""
    gpu = _nvidia()
    if not gpu.get("presente"):
        return {"cabe": None, "motivo": "no hay GPU que consultar", "gpu": gpu}
    libre = int(gpu["vram_total_mib"]) - int(gpu["vram_usada_mib"])
    # The model of the reference run: the 1.5B checkpoint on disk. The figure is a **lower bound**:
    # it is the file size, and a loaded model needs more than its weights.
    modelo = RAIZ / "data" / "ncm-transformer-v1.pt"
    pesos_mib = (modelo.stat().st_size // (1024 * 1024)) if modelo.is_file() else None
    return {
        "vram_libre_mib": libre,
        "vram_total_mib": int(gpu["vram_total_mib"]),
        "vram_usada_mib": int(gpu["vram_usada_mib"]),
        "aviso_de_la_vram_usada": (
            "la VRAM usada lee 0 porque en el momento de la sonda no hay ningun modelo "
            "cargado. `cabe_dos_celulas` se calcula contra el total y por eso es optimista: "
            "el brazo D lo mide"
        ),
        "modelo": str(modelo.relative_to(RAIZ)),
        "pesos_del_modelo_mib": pesos_mib,
        "cabe_una_celula": None if pesos_mib is None else libre > pesos_mib,
        "cabe_dos_celulas": None if pesos_mib is None else libre > 2 * pesos_mib,
        "por_que_es_un_limite_inferior": (
            "el tamaño del fichero no es lo que ocupa el modelo cargado: falta el contexto, el "
            "grafo de computo y la cache. Si el fichero ya no cabe dos veces, dos celulas no caben"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--declara", action="store_true")
    parser.add_argument("--inventario", action="store_true")
    parser.add_argument("--caben", action="store_true")
    args = parser.parse_args(argv)
    if args.declara:
        return declara()
    if args.caben:
        datos = caben()
        print(json.dumps(datos, indent=1, ensure_ascii=False))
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
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
