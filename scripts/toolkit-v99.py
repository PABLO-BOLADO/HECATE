#!/usr/bin/env python
"""T95 · sondea el toolkit y el compilador, y publica su salida literal.

El artefacto que escribe este script es el que sostiene la fase 11 entera: la version
del driver, la CUDA que soporta, la version que se instalo, las arquitecturas que el
compilador puede emitir y la del dispositivo. Sin esas cinco filas no se compila nada,
porque T99 exige comprobar la arquitectura **antes** de la compilacion y no despues del
fallo.

Uso:
    python scripts/toolkit-v99.py            # sondea y escribe examples/toolkit-v99.json
    python scripts/toolkit-v99.py --json     # lo mismo, y lo imprime
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "toolkit-v99.json"

NVCC_CANDIDATOS = [
    Path(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.5\bin\nvcc.exe"),
]
TOOLKIT_RAIZ = Path(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA")
LLAMA = Path("C:/hecate-engines/llama.cpp")


def _corre(cmd: list[str], timeout: int = 120) -> dict:
    """Ejecuta y devuelve stdout, stderr y el codigo, sin lanzar."""
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        return {
            "ok": p.returncode == 0,
            "rc": p.returncode,
            "out": (p.stdout or "").strip(),
            "err": (p.stderr or "").strip(),
        }
    except FileNotFoundError:
        return {"ok": False, "rc": None, "out": "", "err": "no existe el ejecutable"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "rc": None, "out": "", "err": "agoto el tiempo"}


def _nvcc() -> Path | None:
    en_path = shutil.which("nvcc")
    if en_path:
        return Path(en_path)
    for c in NVCC_CANDIDATOS:
        if c.exists():
            return c
    if TOOLKIT_RAIZ.exists():
        versiones = sorted(TOOLKIT_RAIZ.glob("v*"), reverse=True)
        for v in versiones:
            exe = v / "bin" / "nvcc.exe"
            if exe.exists():
                return exe
    return None


def driver() -> dict:
    r = _corre(
        [
            "nvidia-smi",
            "--query-gpu=driver_version,name,memory.total,compute_cap",
            "--format=csv,noheader",
        ]
    )
    if not r["ok"]:
        return {"detectado": False, "salida": r["err"], "nvidia_smi": shutil.which("nvidia-smi")}
    partes = [p.strip() for p in r["out"].split(",")]
    cabecera = _corre(["nvidia-smi"])
    umd = None
    if cabecera["ok"]:
        m = re.search(r"CUDA UMD Version:\s*([\d.]+)", cabecera["out"])
        umd = m.group(1) if m else None
    return {
        "detectado": True,
        "driver_version": partes[0] if len(partes) > 0 else None,
        "gpu": partes[1] if len(partes) > 1 else None,
        "vram_total_mib": int(partes[2].split()[0]) if len(partes) > 2 else None,
        "compute_cap": partes[3] if len(partes) > 3 else None,
        "cuda_umd_del_driver": umd,
        "salida_literal": r["out"],
    }


def toolkit() -> dict:
    existe = TOOLKIT_RAIZ.exists()
    versiones = sorted(p.name for p in TOOLKIT_RAIZ.glob("v*")) if existe else []
    nvcc = _nvcc()
    d: dict = {
        "directorio_existe": existe,
        "versiones_instaladas": versiones,
        "nvcc": str(nvcc) if nvcc else None,
        "nvcc_en_el_path": bool(shutil.which("nvcc")),
    }
    if not nvcc:
        d["version"] = None
        d["arquitecturas"] = []
        d["codigos"] = []
        return d
    v = _corre([str(nvcc), "--version"])
    d["version_literal"] = v["out"]
    m = re.search(r"release ([\d.]+),\s*V([\d.]+)", v["out"])
    d["version"] = m.group(1) if m else None
    d["version_interna"] = m.group(2) if m else None
    arq = _corre([str(nvcc), "--list-gpu-arch"])
    coc = _corre([str(nvcc), "--list-gpu-code"])
    d["arquitecturas"] = [
        linea.strip() for linea in arq["out"].splitlines() if linea.strip().startswith("compute_")
    ]
    d["codigos"] = [
        linea.strip() for linea in coc["out"].splitlines() if linea.strip().startswith("sm_")
    ]
    return d


def _cl_instalado() -> str | None:
    """`cl.exe` existe aunque no este en el PATH: vive bajo VC\\Tools\\MSVC.

    La distincion importa y costo un rato descubrirla: `shutil.which("cl")` devuelve `None` en un
    proceso que no ha cargado `vcvars64.bat`, y creer eso convertiria «no esta en el PATH» en «no
    esta instalado», que es el diagnostico equivocado. El build lo demuestra: compila.
    """
    for raiz in (
        Path(r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC"),
        Path(r"C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Tools\MSVC"),
        Path(r"C:\Program Files\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC"),
    ):
        if not raiz.exists():
            continue
        for version in sorted((p for p in raiz.iterdir() if p.is_dir()), reverse=True):
            exe = version / "bin" / "Hostx64" / "x64" / "cl.exe"
            if exe.exists():
                return str(exe)
    return None


def compilador_host() -> dict:
    """El compilador anfitrion de CUDA: en Windows es MSVC, nunca MinGW."""
    cl_path = shutil.which("cl")
    cl_instalado = _cl_instalado()
    gxx = shutil.which("g++")
    vcvars = Path(
        r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build"
        r"\vcvars64.bat"
    )
    integracion = Path(
        r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\MSBuild\Microsoft\VC\v170"
        r"\BuildCustomizations\CUDA 13.5.targets"
    )
    return {
        "cl_en_el_path": cl_path is not None,
        "cl": cl_path,
        "msvc_instalado": cl_instalado is not None,
        "cl_instalado_en": cl_instalado,
        "vcvars64": str(vcvars) if vcvars.exists() else None,
        "integracion_cuda_msbuild": str(integracion) if integracion.exists() else None,
        "gxx_en_el_path": gxx is not None,
        "gxx": gxx,
        "cuda_en_windows_exige": (
            "MSVC (cl.exe); nvcc no acepta MinGW como compilador anfitrion. El cmake de MinGW "
            "ademas revienta al detectar MSVC, asi que se usa el nativo de Kitware."
        ),
    }


def comprobacion_de_arquitectura(disp: dict, tk: dict) -> dict:
    """T99: la sm_ del dispositivo tiene que estar en lo que nvcc sabe emitir."""
    cc = disp.get("compute_cap")
    if not cc or not tk.get("codigos"):
        return {
            "comprobable": False,
            "por_que": "falta la compute capability o la lista de codigos",
        }
    sm = "sm_" + cc.replace(".", "")
    return {
        "comprobable": True,
        "dispositivo": cc,
        "sm_necesaria": sm,
        "esta_en_nvcc": sm in tk["codigos"],
        "codigos_de_nvcc": tk["codigos"],
        "cuando_se_comprueba": "antes de compilar, no despues del fallo (T99)",
    }


def fuente() -> dict:
    if not LLAMA.exists():
        return {"existe": False, "ruta": str(LLAMA)}
    r = _corre(["git", "-C", str(LLAMA), "rev-parse", "--short=7", "HEAD"])
    s = _corre(["git", "-C", str(LLAMA), "status", "--porcelain"])
    return {
        "existe": True,
        "ruta": str(LLAMA),
        "commit": r["out"] or None,
        "arbol_sucio": bool(s["out"].strip()),
        "lineas_sucias": len(s["out"].splitlines()) if s["out"].strip() else 0,
    }


def build_gpu() -> dict:
    d = LLAMA / "build-gpu"
    binario = d / "bin" / "llama-server.exe"
    if not binario.exists():
        candidatos = list(d.rglob("llama-server.exe")) if d.exists() else []
        binario = candidatos[0] if candidatos else binario
    if not binario.exists():
        return {"existe": False, "directorio": str(d)}
    dispositivos = _corre([str(binario), "--list-devices"], timeout=60)
    return {
        "existe": True,
        "ruta": str(binario),
        "mb": round(binario.stat().st_size / 1e6, 2),
        "list_devices_literal": dispositivos["out"] or dispositivos["err"],
        "ve_la_tarjeta": "(none)" not in (dispositivos["out"] or dispositivos["err"]),
    }


def main() -> int:
    disp = driver()
    tk = toolkit()
    host = compilador_host()
    arq = comprobacion_de_arquitectura(disp, tk)
    src = fuente()
    gpu = build_gpu()

    doc = {
        "_about": (
            "Lo que el silicio tiene y lo que el compilador puede emitir, con la salida literal de "
            "cada sonda. La cuarta lectura del prompt 99 autoriza en su seccion 0.4 instalar el "
            "toolkit y recompilar con backend GPU; este artefacto es la medida de lo que esa "
            "autorizacion produjo, no la promesa de lo que produciria."
        ),
        "_generated_by": "scripts/toolkit-v99.py",
        "ronda": 99,
        "tickets": ["T95", "T97", "T98", "T99", "T100", "T101", "T102"],
        "fecha": datetime.now(timezone.utc).date().isoformat(),
        "driver": disp,
        "toolkit": tk,
        "compilador_host": host,
        "arquitectura": arq,
        "fuente": src,
        "build_gpu": gpu,
        "declaracion_r184": {
            "backend": "cuda" if gpu.get("ve_la_tarjeta") else "cpu",
            "n_gpu_layers": None,
            "vram_disponible_mib": disp.get("vram_total_mib"),
        },
        "bloqueo": None,
    }

    if not tk.get("directorio_existe"):
        doc["bloqueo"] = {
            "cual": "el toolkit de CUDA no esta instalado",
            "medido": True,
            "se_arregla": "winget install --id Nvidia.CUDA --exact (autorizado por 0.4)",
        }
    elif not host["msvc_instalado"]:
        doc["bloqueo"] = {
            "cual": "CUDA en Windows exige MSVC y no hay cl.exe instalado",
            "medido": True,
            "por_que_no_vale_mingw": host["cuda_en_windows_exige"],
            "que_se_instalo": "Visual Studio BuildTools 2022 con la carga VCTools",
            "se_arregla": "instalar el toolchain MSVC y reconfigurar build-gpu",
        }
    elif not host["integracion_cuda_msbuild"]:
        doc["bloqueo"] = {
            "cual": (
                "MSBuild no tiene la integracion de CUDA (CUDA se instalo antes que Visual Studio)"
            ),
            "medido": True,
            "se_arregla": (
                "copiar extras/visual_studio_integration/MSBuildExtensions al directorio "
                "BuildCustomizations de MSBuild, o reinstalar CUDA"
            ),
        }
    elif not arq.get("esta_en_nvcc"):
        doc["bloqueo"] = {
            "cual": f"nvcc no sabe emitir {arq.get('sm_necesaria')}",
            "medido": True,
            "se_arregla": "un toolkit mas nuevo; se comprueba antes de compilar (T99)",
        }
    elif not gpu.get("existe"):
        doc["bloqueo"] = {
            "cual": "build-gpu no existe todavia: falta configurar y compilar",
            "medido": True,
            "se_arregla": "cmake -S . -B build-gpu -DGGML_CUDA=ON y ninja",
        }

    SALIDA.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"driver      : {disp.get('driver_version')} · CUDA UMD "
        f"{disp.get('cuda_umd_del_driver')} · {disp.get('gpu')}"
    )
    print(
        f"toolkit     : {tk.get('versiones_instaladas')} · nvcc {tk.get('version')} "
        f"en el PATH: {tk.get('nvcc_en_el_path')}"
    )
    print(
        f"arquitectura: dispositivo {arq.get('dispositivo')} -> "
        f"{arq.get('sm_necesaria')} · en nvcc: {arq.get('esta_en_nvcc')}"
    )
    print(f"host        : cl {host['cl_en_el_path']} · g++ {host['gxx_en_el_path']}")
    print(f"fuente      : {src.get('commit')} · sucio: {src.get('arbol_sucio')}")
    print(f"build-gpu   : existe {gpu.get('existe')} · ve la tarjeta: {gpu.get('ve_la_tarjeta')}")
    if doc["bloqueo"]:
        print(f"BLOQUEO     : {doc['bloqueo']['cual']}")
    else:
        print("BLOQUEO     : ninguno")
    print(f"escrito     : {SALIDA.relative_to(RAIZ)}")

    if "--json" in sys.argv[1:]:
        print()
        print(json.dumps(doc, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
