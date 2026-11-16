#!/usr/bin/env python
"""T91/T92/T101 · sondea el silicio y publica cada campo con su FieldSource.

El vocabulario es el del crate, no uno inventado aqui: `Measured` (un benchmark de este
script), `Detected` (lo reporta el sistema o el driver), `Declared` (lo dice el operador,
sin verificar) y `Absent` (no esta). `is_trustworthy()` admite los dos primeros y solo los
dos primeros — `crates/core/mesh-profiler/src/capability.rs:108`.

Uso:
    python scripts/silicio-v99.py           # sondea y escribe examples/silicio-v99.json
    python scripts/silicio-v99.py --json    # lo mismo, y lo imprime
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "examples" / "silicio-v99.json"
LLAMA = Path("C:/hecate-engines/llama.cpp")
BIN_CPU = LLAMA / "build" / "bin" / "llama-server.exe"

#: El binario con CUDA. El generador de Visual Studio lo deja en `bin/Release`, y el de Ninja en
#: `bin`; se buscan los dos porque la disposicion depende del generador y no del proyecto.
BIN_GPU_CANDIDATOS = [
    LLAMA / "build-gpu" / "bin" / "Release" / "llama-server.exe",
    LLAMA / "build-gpu" / "bin" / "llama-server.exe",
]

#: Donde CUDA 13 deja el runtime en Windows. No esta en `bin`, esta en `bin\x64`, y sin esto el
#: binario muere con 0xC0000135 (DLL no encontrada) sin decir cual — un fallo que se lee como «el
#: binario esta roto» cuando lo que falta es una ruta.
CUDA_RUNTIME = Path(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5\bin\x64")


def _bin_gpu() -> Path:
    """El primer `llama-server.exe` de CUDA que exista, o la ruta esperada si no hay ninguno."""
    for candidato in BIN_GPU_CANDIDATOS:
        if candidato.exists():
            return candidato
    return BIN_GPU_CANDIDATOS[0]


#: El presupuesto de dispositivo de la seccion 5.5, como constantes y no como prosa.
RESERVA_VRAM_MIB = 1500
RESERVA_RAM_GB = 32.0
RESERVA_HILOS = 4


#: Las sondas de PowerShell, como constantes.
#:
#: Estan aqui y no dentro de las funciones porque una cadena de 160 caracteres esconde su propio
#: error de tipeo, y porque leidas juntas son la lista de lo que se le pregunta al sistema. Ninguna
#: se ejecuta sin pasar por `_ps`.
PS_CPU = (
    "$c=Get-CimInstance Win32_Processor; "
    "'{0}|{1}|{2}' -f $c.Name,$c.NumberOfCores,$c.NumberOfLogicalProcessors"
)
PS_RAM_TOTAL = "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,2)"
PS_RAM_LIBRE = "[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB,2)"
PS_IGPU = (
    "(Get-CimInstance Win32_VideoController "
    "| Where-Object { $_.Name -notmatch 'NVIDIA' } | Select-Object -First 1).Name"
)
PS_NPU_PNP = (
    "(Get-PnpDevice -Class ComputeAccelerator -ErrorAction SilentlyContinue "
    "| Select-Object -First 1).FriendlyName"
)
PS_NPU_NOMBRE = (
    "(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue "
    "| Where-Object { $_.Name -match 'AI Boost|VPU|Neural|NPU' } | Select-Object -First 1).Name"
)


#: Las sondas de PowerShell, como constantes.
#:
#: Estan aqui y no dentro de las funciones porque una cadena de 170 caracteres esconde su propio
#: error de tipeo, y porque leidas juntas son la lista de lo que se le pregunta al sistema. Ninguna
#: se ejecuta sin pasar por `_ps`.
PS_CPU = (
    "$c=Get-CimInstance Win32_Processor; "
    "'{0}|{1}|{2}' -f $c.Name,$c.NumberOfCores,$c.NumberOfLogicalProcessors"
)
PS_IGPU = (
    "(Get-CimInstance Win32_VideoController "
    "| Where-Object { $_.Name -notmatch 'NVIDIA' } | Select-Object -First 1).Name"
)
PS_NPU_PNP = (
    "(Get-PnpDevice -Class ComputeAccelerator -ErrorAction SilentlyContinue "
    "| Select-Object -First 1).FriendlyName"
)
PS_NPU_NOMBRE = (
    "(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue "
    "| Where-Object { $_.Name -match 'AI Boost|VPU|Neural|NPU' } | Select-Object -First 1).Name"
)


def _primera_linea(texto: str) -> str | None:
    """La primera linea no vacia de una salida, o `None`. Existe para que el campo quepa en 100."""
    for linea in texto.splitlines():
        if linea.strip():
            return linea.strip()
    return None


def _corre(cmd: list[str], timeout: int = 60, entorno: dict | None = None) -> dict:
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            env=entorno,
            check=False,
        )
        return {
            "ok": p.returncode == 0,
            "out": (p.stdout or "").strip(),
            "err": (p.stderr or "").strip(),
        }
    except FileNotFoundError:
        return {"ok": False, "out": "", "err": "no existe"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "out": "", "err": "agoto el tiempo"}


def _ps(cmd: str) -> str:
    r = _corre(["powershell", "-NoProfile", "-Command", cmd])
    return r["out"] if r["ok"] else ""


def cpu() -> dict:
    datos = _ps(PS_CPU)
    if not datos:
        return {"detectado": False, "source": "Absent"}
    nombre, fisicos, logicos = [x.strip() for x in datos.split("|")]
    return {
        "detectado": True,
        "nombre": nombre,
        "nucleos_fisicos": int(fisicos),
        "nucleos_logicos": int(logicos),
        "smt": int(fisicos) != int(logicos),
        "asignables_despues_de_la_reserva": int(fisicos) - RESERVA_HILOS,
        "source": "Detected",
    }


def ram() -> dict:
    datos = _ps(PS_RAM_TOTAL)
    libre = _ps(PS_RAM_LIBRE)
    if not datos:
        return {"detectado": False, "source": "Absent"}
    total = float(datos.replace(",", "."))
    return {
        "detectado": True,
        "total_gb": total,
        "libre_gb": float(libre.replace(",", ".")) if libre else None,
        "asignables_despues_de_la_reserva": round(total - RESERVA_RAM_GB, 2),
        "source": "Detected",
    }


def gpu() -> dict:
    r = _corre(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.free,driver_version,compute_cap",
            "--format=csv,noheader",
        ]
    )
    if not r["ok"]:
        return {"detectado": False, "source": "Absent", "salida": r["err"]}
    p = [x.strip() for x in r["out"].replace("\n", ",").split(",")]
    total = int(p[1].split()[0])
    libre = int(p[2].split()[0])
    return {
        "detectado": True,
        "nombre": p[0],
        "vram_total_mib": total,
        "vram_libre_mib": libre,
        "driver": p[3],
        "compute_cap": p[4],
        "reserva_mib": RESERVA_VRAM_MIB,
        "asignables_mib": total - RESERVA_VRAM_MIB,
        "cabe_el_presupuesto": libre >= RESERVA_VRAM_MIB,
        "source": "Detected",
    }


def igpu() -> dict:
    datos = _ps(PS_IGPU)
    return {
        "detectado": bool(datos),
        "nombre": datos or None,
        "source": "Detected" if datos else "Absent",
    }


def npu() -> dict:
    """La NPU. Se busca de verdad; si no aparece, se publica `Absent` y no se inventa."""
    intentos = []

    # 1) El dispositivo en el arbol de PnP.
    pnp = _ps(PS_NPU_PNP)
    intentos.append({"sonda": "Get-PnpDevice -Class ComputeAccelerator", "resultado": pnp or None})

    # 2) El nombre en la lista de dispositivos del sistema.
    devs = _ps(PS_NPU_NOMBRE)
    intentos.append(
        {"sonda": "Win32_PnPEntity con AI Boost|VPU|Neural|NPU", "resultado": devs or None}
    )

    # 3) OpenVINO: la via normal de Intel para medir TOPS.
    ov = shutil.which("benchmark_app")
    intentos.append({"sonda": "benchmark_app (OpenVINO) en el PATH", "resultado": ov})

    # 4) El unico escritor de npu_tops en todo el arbol.
    unico = _corre(["git", "-C", str(RAIZ), "grep", "-n", "with_declared_npu", "--", "crates"])
    intentos.append(
        {
            "sonda": "git grep with_declared_npu en crates/",
            "resultado": len(unico["out"].splitlines()) if unico["ok"] else None,
        }
    )

    hay_dispositivo = bool(pnp or devs)
    hay_medida = bool(ov)
    return {
        "dispositivo_presente": hay_dispositivo,
        "se_puede_medir": hay_medida,
        "tops": None,
        "medido": False,
        "source": "Declared" if hay_dispositivo else "Absent",
        "por_que_no_se_mide": (
            None
            if hay_medida
            else (
                "no hay OpenVINO ni una herramienta de medida del NPU instalada, y el "
                "unico escritor de `npu_tops` en el arbol es "
                "`ProfileOptions::with_npu_tops`, que marca el campo `Declared` por "
                "construccion (D99-S5)"
            )
        ),
        "intentos": intentos,
    }


def binario(ruta: Path) -> dict:
    if not ruta.exists():
        return {"existe": False, "ruta": str(ruta)}
    # El runtime de CUDA 13 vive en `bin\x64`, no en `bin`. Se pasa el PATH al hijo en lugar de
    # fiarse del del proceso: el binario muere con 0xC0000135 si falta, y no dice cual falta.
    entorno = dict(os.environ)
    if CUDA_RUNTIME.exists():
        entorno["PATH"] = f"{CUDA_RUNTIME};{CUDA_RUNTIME.parent};{entorno.get('PATH', '')}"
    d = _corre([str(ruta), "--list-devices"], timeout=120, entorno=entorno)
    v = _corre([str(ruta), "--version"], timeout=60, entorno=entorno)
    salida = d["out"] or d["err"]
    return {
        "existe": True,
        "ruta": str(ruta),
        "mb": round(ruta.stat().st_size / 1e6, 2),
        "list_devices_literal": salida,
        "ve_la_tarjeta": "(none)" not in salida and "CUDA" in salida,
        "version_literal": _primera_linea(v["out"] or v["err"]),
    }


def main() -> int:
    anterior = {}
    if SALIDA.exists():
        try:
            anterior = json.loads(SALIDA.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            anterior = {}

    c = cpu()
    r = ram()
    g = gpu()
    ig = igpu()
    n = npu()
    cpu_bin = binario(BIN_CPU)
    gpu_bin = binario(_bin_gpu())

    doc = {
        "_about": (
            "Lo que el silicio de esta maquina tiene, campo por campo, con su FieldSource "
            "y la salida literal de cada sonda. Es el artefacto de T91 (el inventario) y "
            "T92 (el techo del chipset)."
        ),
        "_generated_by": "scripts/silicio-v99.py",
        "ronda": 99,
        "mitad": "silicio",
        "tickets": ["T91", "T92", "T101"],
        "fecha": datetime.now(timezone.utc).date().isoformat(),
        "medido_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "vocabulario_de_fuente": {
            "Measured": "medido por un benchmark de este script o del crate",
            "Detected": "reportado por el sistema operativo o el driver",
            "Declared": "declarado por el operador, sin verificar",
            "Absent": "no disponible",
            "is_trustworthy": "Measured y Detected; los otros dos no (capability.rs:108)",
        },
        "cpu": c,
        "ram": r,
        "gpu": g,
        "igpu": ig,
        "npu": n,
        "presupuesto_de_dispositivo": {
            "vram_reservada_mib": RESERVA_VRAM_MIB,
            "ram_reservada_gb": RESERVA_RAM_GB,
            "hilos_reservados": RESERVA_HILOS,
            "asignable": {
                "vram_mib": g.get("asignables_mib"),
                "ram_gb": r.get("asignables_despues_de_la_reserva"),
                "hilos": c.get("asignables_despues_de_la_reserva"),
            },
            "cabe": (
                g.get("cabe_el_presupuesto", False)
                and (r.get("asignables_despues_de_la_reserva") or 0) > 0
                and (c.get("asignables_despues_de_la_reserva") or 0) > 0
            ),
            "lo_impone_algun_codigo": False,
            "por_que_no": (
                "host_guard.rs decide Continue/Downgrade/Pause a partir de un "
                "`current_load` que le pasa quien llama, con umbrales 0,70/0,80/0,85, y "
                "su propio docstring registra que no impone limites del sistema "
                "operativo. El presupuesto se mide, no se garantiza."
            ),
        },
        "motor": {
            "cpu": cpu_bin,
            "gpu": gpu_bin,
            "backend_declarado": "cuda" if gpu_bin.get("ve_la_tarjeta") else "cpu",
            "declaracion_r184": {
                "backend": "cuda" if gpu_bin.get("ve_la_tarjeta") else "cpu",
                "n_gpu_layers": None,
                "vram_disponible_mib": g.get("vram_libre_mib"),
            },
        },
        "el_cuello": anterior.get("el_cuello"),
        "antes_del_toolkit": anterior.get("antes_del_toolkit"),
    }

    SALIDA.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"cpu   : {c.get('nombre')} · {c.get('nucleos_fisicos')}F/"
        f"{c.get('nucleos_logicos')}L · smt {c.get('smt')} · {c.get('source')}"
    )
    print(
        f"ram   : {r.get('total_gb')} GB ({r.get('libre_gb')} libres) · asignables "
        f"{r.get('asignables_despues_de_la_reserva')}"
    )
    print(
        f"gpu   : {g.get('nombre')} · {g.get('vram_total_mib')} MiB "
        f"({g.get('vram_libre_mib')} libres) · {g.get('source')}"
    )
    print(f"igpu  : {ig.get('nombre')} · {ig.get('source')}")
    print(
        f"npu   : presente {n.get('dispositivo_presente')} · "
        f"medible {n.get('se_puede_medir')} · tops {n.get('tops')} · {n.get('source')}"
    )
    print(f"bin cpu: existe {cpu_bin.get('existe')} · ve la tarjeta {cpu_bin.get('ve_la_tarjeta')}")
    print(f"bin gpu: existe {gpu_bin.get('existe')} · ve la tarjeta {gpu_bin.get('ve_la_tarjeta')}")
    presupuesto = doc["presupuesto_de_dispositivo"]
    print(
        f"presupuesto: cabe {presupuesto['cabe']} · lo impone algun codigo "
        f"{presupuesto['lo_impone_algun_codigo']}"
    )
    print(f"escrito: {SALIDA.relative_to(RAIZ)}")

    if "--json" in sys.argv[1:]:
        print()
        print(json.dumps(doc, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
