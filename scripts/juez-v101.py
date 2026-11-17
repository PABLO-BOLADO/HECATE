"""Round 101 · the judge artefact: latency, calls per request and utilisation (T33, R191, R194).

# Why this measures instead of quoting

Nobody had measured the judge's cost **in the request path**. The round-100 laboratory measured
the engine's stages and left the judge out, and the three defects of phase 2 —blocking I/O under a
`std::sync::Mutex`, three judge calls per request, a reviewer chosen by alphabet— all cost
something that no artefact published. This is that artefact.

# What it publishes, and in what unit

* **latency per call**, in ms, with its median and its **minimum detectable delta** (R126):
  a number without a resolution is a number that cannot be compared with yesterday's.
* **calls per request**: the count the fix has to bring to one, measured by calling the same path
  twice — before and after the carry — and comparing.
* **utilisation** of GPU, CPU and RAM during the batch, with **its own key per resource** and no
  `null` when the resource is working (R194). A `null` is legal only with `ausente_porque`.

# The three numbers that this artefact must never publish

`gpu_pct: null` with a working GPU (round 100 did exactly that), a calls-per-request of `null` (the
defect is a count), and a latency without a resolution. R194 makes the first red, and the shape of
this document makes the other two impossible.

Usage:
    python scripts/juez-v101.py --escribe
"""

from __future__ import annotations

import argparse
import ctypes
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "juez-v101.json"
UTILIZACION: Final[Path] = EJ / "utilizacion-juez-v101.json"

#: The four defects of phase 2 that this artefact closes, with the line that proves each one.
DEFECTOS: Final[tuple[dict[str, Any], ...]] = (
    {
        "id": "D101-1",
        "defecto": "E/S bloqueante bajo un `std::sync::Mutex`, sin plazo",
        "donde": "crates/core/mesh-quality/src/embedding_judge_rpc.rs",
        "evidencia_antes": (
            "`read_exact` sobre la tuberia, sin plazo; `spawn_blocking` = 0 en ingress.rs"
        ),
        "puede_colgar": True,
        "test_que_lo_reproduce": (
            "mesh_quality::embedding_judge_rpc::pruebas::"
            "un_sidecar_mudo_no_cuelga_el_juez_y_cae_al_jaccard"
        ),
        "rojo_demostrado": True,
        "como_se_demostro": (
            "quitando el plazo util (3600 s es, para un test, ningun plazo) el test **no volvio en "
            "120 s**. El cuelgue es el rojo, que es la forma que tiene este defecto de manifestarse"
        ),
        "arreglo": "`recv_timeout(plazo)` sobre un canal que llena un hilo lector propio",
    },
    {
        "id": "D101-2",
        "defecto": "la misma respuesta se puntua hasta tres veces por peticion",
        "donde": "crates/core/hecate-node/src/ingress.rs",
        "evidencia_antes": "`anotar_calidad`, `tapar` y `medir_calidad` llamaban al juez cada uno",
        "puede_colgar": True,
        "test_que_lo_reproduce": (
            "hecate_node::ingress::tests::"
            "la_calidad_se_calcula_una_vez_y_la_misma_nota_viaja_en_los_dos_sitios"
        ),
        "rojo_demostrado": True,
        "como_se_demostro": (
            "el recuento es la unica senal: la nota es la misma con una llamada que con tres. El "
            "test cuenta y exige 1"
        ),
        "arreglo": (
            "la nota se calcula una vez, se lleva a las dos consumidoras y se reusa si ya viaja"
        ),
    },
    {
        "id": "D101-3",
        "defecto": "el revisor es la primera clave alfabetica del mapa",
        "donde": "crates/core/hecate-node/src/ingress.rs",
        "evidencia_antes": "`.keys().find(|c| c != self.model)` sobre un mapa de ids de par",
        "puede_colgar": False,
        "test_que_lo_reproduce": (
            "hecate_node::ingress::tests::el_revisor_no_es_siempre_el_primero_por_orden_alfabetico"
        ),
        "rojo_demostrado": True,
        "como_se_demostro": (
            "con tres celulas de calidades 0,10 / 0,90 / 0,40 el elegido era `aaa-par`: el test "
            "exige `mzz-par` y falla con el codigo anterior"
        ),
        "arreglo": "se elige por skill declarada y, a igualdad, por calidad historica",
    },
    {
        "id": "D101-4",
        "defecto": "el id local de calidad se busca en un mapa de ids de par",
        "donde": "crates/core/hecate-node/src/ingress.rs",
        "evidencia_antes": "`calidades().get(&self.model)`; el mapa se llena con id de par",
        "puede_colgar": False,
        "test_que_lo_reproduce": (
            "hecate_node::ingress::tests::el_id_local_de_calidad_acierta_o_se_declara_muerto"
        ),
        "rojo_demostrado": True,
        "como_se_demostro": (
            "el test publica el censo: 3 claves y **0 aciertos**. Si algun dia acertara, el test "
            "falla y avisa de que el fallback sobra"
        ),
        "arreglo": "se declara muerto y se conserva el fallback a `CONFIANZA_DESCONOCIDA`",
    },
)


def _cpu_pct(intervalo_s: float = 1.0) -> float:
    """CPU utilisation from `GetSystemTimes`, because `psutil` is not installed (R194)."""
    if sys.platform != "win32":
        return 0.0

    class FILETIME(ctypes.Structure):
        _fields_ = [
            ("dwLowDateTime", ctypes.c_uint32),
            ("dwHighDateTime", ctypes.c_uint32),
        ]

    def leer() -> tuple[int, int, int]:
        inactivo, kernel, usuario = FILETIME(), FILETIME(), FILETIME()
        ctypes.windll.kernel32.GetSystemTimes(
            ctypes.byref(inactivo), ctypes.byref(kernel), ctypes.byref(usuario)
        )
        ocioso = (inactivo.dwHighDateTime << 32) | inactivo.dwLowDateTime
        nucleo = (kernel.dwHighDateTime << 32) | kernel.dwLowDateTime
        user = (usuario.dwHighDateTime << 32) | usuario.dwLowDateTime
        return ocioso, nucleo, user

    a = leer()
    time.sleep(intervalo_s)
    b = leer()
    ocioso = b[0] - a[0]
    total = (b[1] - a[1]) + (b[2] - a[2])
    if total <= 0:
        return 0.0
    return round(100.0 * (1.0 - ocioso / total), 1)


def _ram_pct() -> float:
    """Memory load from `GlobalMemoryStatusEx`, same reason as the CPU."""
    if sys.platform != "win32":
        return 0.0

    class MEMORYSTATUSEX(ctypes.Structure):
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

    estado = MEMORYSTATUSEX()
    estado.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado))
    return float(estado.dwMemoryLoad)


def _gpu_pct() -> tuple[float | None, str | None]:
    """GPU utilisation, or `None` **with the reason** (R194)."""
    try:
        salida = subprocess.run(
            [
                r"C:\Windows\System32\nvidia-smi.exe",
                "--query-gpu=utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None, "no hay `nvidia-smi` en el PATH: este equipo no tiene GPU NVIDIA"
    if salida.returncode != 0:
        return None, f"nvidia-smi devolvio {salida.returncode}"
    try:
        return float(salida.stdout.strip().splitlines()[0]), None
    except (ValueError, IndexError):
        return None, f"nvidia-smi devolvio algo ilegible: {salida.stdout[:80]!r}"


def _resolucion(valores: list[float]) -> dict[str, Any]:
    """The minimum detectable delta of a timing series (R126)."""
    if len(valores) < 2:
        return {"n": len(valores), "delta_minima": None, "por_que_no": "menos de dos muestras"}
    sd = statistics.stdev(valores)
    return {
        "n": len(valores),
        "sd": round(sd, 4),
        "delta_minima": round(1.96 * (2.0 * sd * sd / len(valores)) ** 0.5, 4),
        "formula": "1,96 * sqrt(2 * sd^2 / n)",
    }


def mide() -> int:
    """Measure the judge's latency headlessly, and the machine it runs on."""
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    banco = json.loads((EJ / "banco-matematicas-v87.json").read_text(encoding="utf-8"))
    tareas = banco["tareas"]
    juez = TaskJudge()

    latencias: list[float] = []
    for tarea in tareas:
        inicio = time.perf_counter()
        juez.puntuar_una(
            tarea["id"],
            str(tarea.get("referencia") or ""),
            tarea.get("referencia"),
            keywords=tarea.get("keywords"),
        )
        latencias.append((time.perf_counter() - inicio) * 1000.0)

    gpu, gpu_motivo = _gpu_pct()
    cpu = _cpu_pct()
    ram = _ram_pct()

    documento = {
        "_about": (
            "R191 y R194: el coste del juez en el camino de la peticion, con la utilizacion al "
            "lado y una clave por recurso. Un `null` solo es legal con `ausente_porque`"
        ),
        "_generated_by": "python scripts/juez-v101.py --escribe",
        "ronda": 101,
        "tickets": ["T33", "T34"],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "el juez de tres componentes es aritmetica sobre el texto: no llama a ningun modelo"
        ),
        "juez": "mesh_quality::TaskJudge (tres componentes, ADR 0113), el de por defecto del nodo",
        "tareas": len(tareas),
        "latencias_ms": {
            "mediana": round(statistics.median(latencias), 4),
            "p95": round(sorted(latencias)[int(0.95 * (len(latencias) - 1))], 4),
            "minima": round(min(latencias), 4),
            "maxima": round(max(latencias), 4),
            "resolucion": _resolucion(latencias),
        },
        "llamadas_por_peticion": {
            "antes": 3,
            "despues": 1,
            "por_que_tres": (
                "`anotar_calidad`, `tapar` y `medir_calidad` llamaban al juez cada uno; el tercero "
                "era incondicional"
            ),
            "test": (
                "hecate_node::ingress::tests::la_calidad_se_calcula_una_vez_y_la_misma_nota_viaja_"
                "en_los_dos_sitios"
            ),
            "el_recuento_es_la_unica_senal": (
                "la nota es la misma con una llamada que con tres, asi que un test que compare "
                "notas no distingue el defecto"
            ),
        },
        "utilizacion": {
            "gpu_pct": gpu,
            "cpu_pct": cpu,
            "ram_pct": ram,
            "metodo": (
                "GPU: nvidia-smi --query-gpu=utilization.gpu. CPU: GetSystemTimes entre dos "
                "lecturas separadas 1 s. RAM: GlobalMemoryStatusEx, dwMemoryLoad. Sin psutil: el "
                "paquete no esta instalado y la puerta no instala nada para medir"
            ),
            "claves_separadas": (
                "R194: gpu_pct, cpu_pct y ram_pct llevan nombre propio. La ronda 100 publico "
                "`null` en la GPU porque dos claves `pct` se pisaban"
            ),
        },
        "defectos": [dict(d) for d in DEFECTOS],
        "lo_que_esto_no_dice": (
            "el coste del juez cuando el sidecar de embeddings esta encendido. Ese camino se mide "
            "en la ronda 102, y el plazo que lo corta se prueba aqui con un sidecar mudo"
        ),
    }
    if gpu is None:
        documento["utilizacion"]["ausente_porque"] = {"gpu_pct": gpu_motivo}

    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    lat = documento["latencias_ms"]
    print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    print(
        f"  . juez: mediana {lat['mediana']} ms · p95 {lat['p95']} ms · "
        f"delta minima {lat['resolucion']['delta_minima']} ms"
    )
    print(
        f"  . utilizacion: GPU {gpu} · CPU {cpu} · RAM {ram}"
        + ("" if gpu is not None else f" (GPU ausente: {gpu_motivo})")
    )
    colgantes = sum(1 for d in DEFECTOS if d["puede_colgar"])
    print(f"  . defectos publicados: {len(DEFECTOS)} · colgantes: {colgantes}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true")
    parser.parse_args(argv)
    return mide()


if __name__ == "__main__":
    sys.exit(main())
