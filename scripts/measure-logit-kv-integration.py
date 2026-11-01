"""Mide el coste real de extraer logits, estados ocultos y KV cache.

Se ejecuta una vez por precision, en procesos separados, porque cargar `float32` y
`bfloat16` a la vez cuesta 3,6 GB y en este portatil es arriesgado. Cada ejecucion
imprime una fila; la tabla del informe se compone con las filas de las dos.

Uso:
    python scripts/measure-logit-kv-integration.py float32
    python scripts/measure-logit-kv-integration.py bfloat16
"""

from __future__ import annotations

import ctypes
import gc
import sys
import time
from ctypes import POINTER, byref, wintypes

import torch

from hecate.runtime.model_access import AccesoAlModelo

TEXTO = "Cuanto es 2 + 2? Responde solo con el numero. " * 4
REPETICIONES = 5


class _Contadores(ctypes.Structure):
    """`PROCESS_MEMORY_COUNTERS` de Win32: hace falta para leer el RSS sin psutil."""

    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def _preparar_rss() -> object:
    """Devuelve una funcion que lee el RSS en MB, en Windows."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    funcion = psapi.GetProcessMemoryInfo
    funcion.argtypes = [wintypes.HANDLE, POINTER(_Contadores), wintypes.DWORD]
    funcion.restype = wintypes.BOOL

    def rss() -> float:
        contadores = _Contadores()
        contadores.cb = ctypes.sizeof(_Contadores)
        funcion(kernel32.GetCurrentProcess(), byref(contadores), contadores.cb)
        return contadores.WorkingSetSize / 1e6

    return rss


def main() -> int:
    """Ejecuta la medicion y escribe la fila en formato `clave=valor`."""
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    nombre_dtype = sys.argv[1]
    dtype = {"float32": torch.float32, "bfloat16": torch.bfloat16}.get(nombre_dtype)
    if dtype is None:
        print(f"precision desconocida: {nombre_dtype}")
        return 2

    rss = _preparar_rss()
    base = rss()

    acceso = AccesoAlModelo(dtype=dtype)
    inicio = time.perf_counter()
    acceso.analizar("x")
    carga = time.perf_counter() - inicio
    pico = rss()

    acceso.analizar(TEXTO)  # calentar: la primera pasada paga la inicializacion de kernels
    inicio = time.perf_counter()
    for _ in range(REPETICIONES):
        salida = acceso.analizar(TEXTO)
    extraccion = (time.perf_counter() - inicio) / REPETICIONES

    bytes_kv = sum(
        nodo.element_size() * nodo.numel()
        for par in zip(salida.claves, salida.valores, strict=True)
        for nodo in par
    )
    parametros = sum(p.numel() for p in acceso._modelo.parameters()) / 1e6  # noqa: SLF001
    num_tokens = len(salida.tokens)

    acceso.liberar()
    del acceso, salida
    gc.collect()
    tras_liberar = rss()

    print(f"precision={nombre_dtype}")
    print(f"parametros_millones={parametros:.1f}")
    print(f"tokens={num_tokens}")
    print(f"carga_s={carga:.2f}")
    print(f"extraccion_s={extraccion:.3f}")
    print(f"rss_base_mb={base:.0f}")
    print(f"rss_pico_mb={pico:.0f}")
    print(f"rss_tras_liberar_mb={tras_liberar:.0f}")
    print(f"residual_mb={tras_liberar - base:.0f}")
    print(f"kv_mb={bytes_kv / 1e6:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
