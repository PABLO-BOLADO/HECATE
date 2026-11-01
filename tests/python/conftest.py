"""Configuracion compartida de la suite de Python.

# Por que este fichero existe, y por que se llama conftest

No habia `conftest.py` en el repositorio, y por eso el defecto que encontro el prompt 61 se
reproducia en cada `pytest`: **cualquier** test que cargase un modelo de `torch` tomaba todos los
nucleos de la maquina. Medido entonces sobre los tests de emulacion de red de `mesh-worker-net`,
que miden latencia de reloj y tasa de entrega sobre UDP con perdida inyectada:

| con `torch` a todos los nucleos | con un solo hilo |
| --- | --- |
| 872 s y **29 de 40** entregas | 45,84 s y 13 de 13 tests en verde |

La causa no era el codigo bajo prueba: era contencion de CPU. Un test que mide tiempo y compite con
veinte hilos de algebra lineal mide la contencion, no el diseno.

# Por que aqui y no solo en el sidecar

`scripts/embedding_judge_sidecar.py` limita sus propios hilos, pero eso solo protege al sidecar. Los
tests de `tests/python/` que cargan modelos (`test_embedding_judge.py`, los de `subword`, los de
`transformers`) corren en **este** proceso, y ahi las variables de entorno del sidecar no llegan.

# Por que `set_num_threads` y no solo las variables de entorno

`OMP_NUM_THREADS` solo funciona si `torch` la lee **al importarse**. Cuando pytest ya importo
`torch` por otro test, la variable llega tarde y no hace nada. `torch.set_num_threads` es la API
autoritativa y funciona en cualquier momento.

# Efecto sobre la precision: ninguno

Medido en el prompt 61: con un hilo, las notas del test de parafrasis son **identicas** al cuarto
decimal (0,4029 / 0,2000 / 0,5244 / 0,2649) y el lote tarda **la mitad** (14,09 s -> 6,71 s). Para
lotes pequenos el coste de repartir entre hilos supera lo que se gana repartiendo.
"""

from __future__ import annotations

import contextlib
import os

# Las variables primero, por si `torch` aun no se importo: ahorran el coste de crear el pool.
for _variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_variable, "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def _limitar_hilos_de_torch() -> None:
    """Baja `torch` a un hilo de calculo, si esta instalado.

    Se importa `torch` aqui y no en la cabecera a proposito: hay tests que no lo necesitan y
    cargarlo cuesta cerca de un segundo. `importorskip` no sirve porque no queremos saltar nada,
    solo limitar cuando exista.
    """
    try:
        import torch  # noqa: PLC0415
    except ImportError:  # pragma: no cover - el venv del repo lo tiene siempre
        return
    torch.set_num_threads(1)
    # Exige llamarse antes del primer trabajo paralelo. Si algo lo arranco antes, el intra-op ya
    # esta limitado, que es lo que importa para compartir la maquina.
    with contextlib.suppress(RuntimeError):
        torch.set_num_interop_threads(1)


_limitar_hilos_de_torch()
