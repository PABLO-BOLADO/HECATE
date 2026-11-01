"""Mide el coste de llamar al juez de Python desde el camino de la peticion.

# Por que hace falta esta medicion

El juez elegido (`EmbeddingJudge`) es codigo de Python: necesita `sentence-transformers`. El camino
de la peticion es Rust. La unica forma de usarlo sin reescribir el modelo en Rust es un sidecar.

El ticket 8 exige documentar ese coste **en cada llamada**, porque un juez que anade 100 ms a cada
respuesta no es un juez: es una degradacion.

# Que se mide

1. Coste de **arrancar el proceso** de Python (importar torch y sentence-transformers).
2. Coste de **una llamada** con el modelo ya cargado, por los dos caminos posibles:
   - proceso nuevo por llamada (lo que haria un `subprocess.run` ingenuo),
   - proceso persistente (lo que haria un sidecar HTTP).

Uso:
    python scripts/measure-judge-latency.py
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from hecate.runtime.embedding_judge import EmbeddingJudge

RAIZ = Path(__file__).resolve().parent.parent
PYTHON = RAIZ / ".venv" / "Scripts" / "python.exe"


def una_llamada_proceso_nuevo() -> float:
    """Coste de una llamada arrancando Python desde cero y cargando el modelo."""
    codigo = (
        "import time;"
        "t0=time.perf_counter();"
        "from hecate.runtime.embedding_judge import EmbeddingJudge;"
        "j=EmbeddingJudge();"
        "j.score('cuanto es 2+2','4','4');"
        "print(time.perf_counter()-t0)"
    )
    inicio = time.perf_counter()
    salida = subprocess.run(
        [str(PYTHON), "-c", codigo],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(RAIZ),
    )
    total = time.perf_counter() - inicio
    interno = float(salida.stdout.strip().splitlines()[-1])
    print(f"proceso_nuevo_total_s={total:.3f}")
    print(f"proceso_nuevo_dentro_del_proceso_s={interno:.3f}")
    return total


def llamadas_con_modelo_cargado(n: int = 20) -> float:
    """Coste medio de una llamada con el modelo ya en memoria, en el mismo proceso."""
    inicio = time.perf_counter()
    juez = EmbeddingJudge()
    juez.cargar()
    carga = time.perf_counter() - inicio
    print(f"carga_en_proceso_s={carga:.3f}")

    juez.score("calentar", "cuatro", "4")  # primera llamada: inicializa hilos de torch
    inicio = time.perf_counter()
    for _ in range(n):
        juez.score("Cuanto es 2 + 2?", "4", "4")
    medio = (time.perf_counter() - inicio) / n
    print(f"llamada_suelta_medio_ms={medio * 1000:.3f}")

    pares = [("4", "4")] * 32
    inicio = time.perf_counter()
    juez.score_lote(pares)
    lote = time.perf_counter() - inicio
    print(f"lote_32_total_ms={lote * 1000:.3f}")
    print(f"lote_32_por_item_ms={lote * 1000 / 32:.3f}")
    return medio


def main() -> int:
    """Ejecuta las mediciones."""
    print(f"python={PYTHON}")
    print(f"existe={PYTHON.exists()}")
    if not PYTHON.exists():
        print("sin interprete: no se puede medir")
        return 1
    nuevo = una_llamada_proceso_nuevo()
    suelto = llamadas_con_modelo_cargado()
    print(f"cociente_proceso_nuevo_vs_persistente={nuevo / suelto:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
