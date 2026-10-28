"""Aprovechamiento real del intérprete.

`hecate.runtime.threading` comparte nombre con el módulo `threading` de la biblioteca estándar. No
hay conflicto: las importaciones son absolutas por defecto desde Python 3, así que dentro del
paquete `hecate.runtime` un `import threading` sigue resolviendo al de la biblioteca estándar y
este módulo sólo se alcanza como `hecate.runtime.threading`. Se deja escrito aquí porque el nombre
invita al error.
"""

from __future__ import annotations

from hecate.runtime.threading import (
    GIL_REASON,
    InterpreterInfo,
    ThreadingReport,
    benchmark_workers,
    detect,
    scaling_law,
)

__all__ = [
    "GIL_REASON",
    "InterpreterInfo",
    "ThreadingReport",
    "benchmark_workers",
    "detect",
    "scaling_law",
]
