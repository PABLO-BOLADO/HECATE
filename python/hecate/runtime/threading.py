"""Aprovechamiento del intérprete: hilos reales frente a hilos aparentes.

El nodo sirve peticiones concurrentes y el planificador reparte trabajo por CPU. Cuánto se gana
con más hilos depende enteramente de una propiedad del intérprete —si mantiene el GIL— y esa
propiedad **no se deduce de la versión**: existen 3.13 y 3.14 con GIL y sin él, y la build sin GIL
puede tener el GIL reactivado en tiempo de ejecución.

Por eso este módulo no adivina: pregunta al intérprete. Si no hay hilos reales, el banco de
pruebas **no se ejecuta** y se devuelve el motivo, en lugar de publicar un `1.0×` que parecería una
medición y sería un artefacto del GIL.
"""

from __future__ import annotations

import sys
import sysconfig
import threading
import time
from dataclasses import dataclass, field
from typing import Final

#: Motivo que se publica cuando el intérprete serializa los hilos.
GIL_REASON: Final = "no medido: intérprete no free-threaded"

#: Trabajo mínimo por hilo para que el coste de arrancarlos no domine.
DEFAULT_ITERATIONS: Final = 300_000


@dataclass(frozen=True, slots=True)
class InterpreterInfo:
    """Lo que el intérprete declara sobre sí mismo."""

    version: str
    free_threaded_build: bool
    gil_enabled: bool
    detail: str

    @property
    def can_run_parallel_python(self) -> bool:
        """`True` sólo si es una build sin GIL **y** el GIL sigue desactivado."""
        return self.free_threaded_build and not self.gil_enabled


def detect() -> InterpreterInfo:
    """Interroga al intérprete sobre su GIL.

    Se combinan dos fuentes: `sysconfig` describe cómo se compiló y `sys._is_gil_enabled` describe
    cómo está ahora. Ninguna basta sola: una build `Py_GIL_DISABLED` puede tener el GIL reactivado
    por una extensión incompatible, y en ese caso el módulo debe decir la verdad, no la de la
    compilación.
    """
    declared = sysconfig.get_config_var("Py_GIL_DISABLED")
    free_threaded_build = bool(declared)
    is_gil_enabled = getattr(sys, "_is_gil_enabled", None)
    if is_gil_enabled is None:
        # Antes de 3.13 no existe la consulta; sin ella no se puede afirmar nada.
        gil_enabled = True
        detail = "el intérprete no expone sys._is_gil_enabled"
    else:
        gil_enabled = bool(is_gil_enabled())
        detail = (
            "build sin GIL"
            if free_threaded_build and not gil_enabled
            else "build con GIL"
            if not free_threaded_build
            else "build sin GIL con el GIL reactivado en ejecución"
        )
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    return InterpreterInfo(
        version=version,
        free_threaded_build=free_threaded_build,
        gil_enabled=gil_enabled,
        detail=detail,
    )


@dataclass(frozen=True, slots=True)
class ThreadingReport:
    """Resultado del banco de pruebas de hilos."""

    measured: bool
    workers: int
    sequential_ms: float
    threaded_ms: float
    speedup: float
    reason: str = ""
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def uses_real_threads(self) -> bool:
        """`True` si el paralelismo se tradujo en menos tiempo, no sólo en más hilos."""
        return self.measured and self.speedup > 1.0


def _cpu_work(iterations: int) -> int:
    """Trabajo ligado a CPU: sin E/S, sin liberar el GIL."""
    total = 0
    for i in range(iterations):
        total += (i * i) % 7
    return total


def benchmark_workers(workers: int = 4, iterations: int = DEFAULT_ITERATIONS) -> ThreadingReport:
    """Mide la ganancia de repartir trabajo ligado a CPU entre `workers` hilos.

    Si el intérprete no ejecuta bytecode en paralelo, devuelve `measured=False` y el motivo. No se
    devuelve un `speedup` inventado.
    """
    if workers < 1:
        msg = "workers debe ser al menos 1"
        raise ValueError(msg)
    info = detect()
    sequential_ms = _time(lambda: [_cpu_work(iterations) for _ in range(workers)])
    if not info.can_run_parallel_python:
        return ThreadingReport(
            measured=False,
            workers=workers,
            sequential_ms=sequential_ms,
            threaded_ms=float("nan"),
            speedup=float("nan"),
            reason=GIL_REASON,
            notes=(info.detail,),
        )

    results: list[int] = [0] * workers

    def worker(slot: int) -> None:
        results[slot] = _cpu_work(iterations)

    def run() -> None:
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

    threaded_ms = _time(run)
    speedup = sequential_ms / threaded_ms if threaded_ms > 0 else 1.0
    return ThreadingReport(
        measured=True,
        workers=workers,
        sequential_ms=sequential_ms,
        threaded_ms=threaded_ms,
        speedup=speedup,
        notes=(info.detail,),
    )


def _time(action: object) -> float:
    """Ejecuta `action` y devuelve sus milisegundos."""
    assert callable(action)
    start = time.perf_counter()
    action()
    return (time.perf_counter() - start) * 1_000.0


def scaling_law(workers: int, serial_fraction: float) -> float:
    """Aceleración según Amdahl para una fracción serie dada.

    Se usa para interpretar el resultado: un `1.0×` en un intérprete con GIL es exactamente lo que
    predice la ley con `serial_fraction = 1`, no una anomalía.
    """
    if workers < 1:
        msg = "workers debe ser al menos 1"
        raise ValueError(msg)
    if not 0.0 <= serial_fraction <= 1.0:
        msg = "serial_fraction debe estar entre 0 y 1"
        raise ValueError(msg)
    return 1.0 / (serial_fraction + (1.0 - serial_fraction) / workers)
