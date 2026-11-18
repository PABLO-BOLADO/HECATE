"""The curve that justifies the ceiling of the consultation, measured on pool v103 (T29, R208).

`MAXIMO_DE_CELULAS = 2` was justified by `examples/pool-marginal-v89.json`, a curve measured with
majority over cells of **one** architecture. A constant that inherits the conclusion of another
experiment is not justified by it. This script measures the same curve with the pool as it is:
accuracy of the majority over the first `k` cells, for `k = 1 .. 6`, in the order of the pool file
and in the order of diversity, over the six cells that have answered the 140 tasks.

It also publishes the architectures the curve was measured with. Rule R208 reads them: when the
pool declares a different set, the curve has expired and the constant is no longer justified.

Zero generations: it reads rows that exist.

Usage:
    python scripts/consulta-v103.py --mide
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.agregacion import consenso_numerico  # noqa: E402
from hecate.runtime.consulta_adaptativa import (  # noqa: E402
    MAXIMO_DE_CELULAS,
    orden_por_diversidad,
)

EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "consulta-v103.json"

_spec = importlib.util.spec_from_file_location("_ab", RAIZ / "scripts" / "ab-v103.py")
assert _spec is not None
assert _spec.loader is not None
_ab = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ab)
acierta = _ab._pool.acierta  # noqa: SLF001
filas_por_tarea = _ab._filas  # noqa: SLF001
candidatas_del_pool = _ab._candidatas  # noqa: SLF001


def _curva(
    orden: list[str],
    agrupadas: dict[str, dict[str, dict[str, object]]],
    tareas: dict[str, dict[str, object]],
) -> list[dict[str, object]]:
    filas: list[dict[str, object]] = []
    for k in range(1, len(orden) + 1):
        aciertos = tokens = 0
        for tarea in sorted(tareas):
            consultadas = [agrupadas[tarea][celda] for celda in orden[:k]]
            referencia = str(tareas[tarea].get("referencia") or "")
            aciertos += bool(acierta(str(consenso_numerico(consultadas).respuesta), referencia))
            tokens += sum(int(str(f["tokens"])) for f in consultadas)
        filas.append(
            {
                "k": k,
                "celdas": orden[:k],
                "aciertos": aciertos,
                "tokens_por_tarea": round(tokens / len(tareas), 2),
            }
        )
    return filas


def mide() -> int:
    lista = json.loads((EJ / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    tareas = {str(t["id"]): t for t in lista}
    agrupadas = filas_por_tarea()
    candidatas = candidatas_del_pool()
    pool = json.loads((EJ / "pool-v103.json").read_text(encoding="utf-8"))
    por_fichero = _curva([str(c["id"]) for c in candidatas], agrupadas, tareas)
    por_diversidad = _curva(orden_por_diversidad(candidatas), agrupadas, tareas)
    mejor = max(por_fichero, key=lambda fila: (int(str(fila["aciertos"])), -int(str(fila["k"]))))
    sola = por_fichero[0]
    sigue = int(str(mejor["k"])) == MAXIMO_DE_CELULAS
    datos: dict[str, object] = {
        "_about": "T29/R208: the curve that justifies the ceiling of the consultation, measured "
        "on pool v103. It replaces the justification by examples/pool-marginal-v89.json, a curve "
        "of one architecture",
        "_generated_by": "python scripts/consulta-v103.py --mide",
        "ronda": "103-bis",
        "generaciones": 0,
        "regla": "majority (`consenso_numerico`) over the first k cells",
        "n": {"tareas": len(tareas), "celulas": len(candidatas)},
        "arquitecturas_del_pool": sorted({str(c["arquitectura"]) for c in pool["celdas"]}),
        "caduca_cuando": "the pool declares a different set of architectures",
        "curva": {"orden_del_fichero": por_fichero, "orden_por_diversidad": por_diversidad},
        "constante": {
            "nombre": "MAXIMO_DE_CELULAS",
            "valor": MAXIMO_DE_CELULAS,
            "sigue": sigue,
            "por_que": f"in the order of the file the maximum is {mejor['aciertos']} of "
            f"{len(tareas)} at k = {mejor['k']}, against {sola['aciertos']} for the first "
            "cell alone; "
            + (
                "the constant stays as a safety floor justified by this curve"
                if sigue
                else "the constant is not where this curve has its maximum and has to move"
            ),
        },
        "funcion": "hecate.runtime.consulta_adaptativa.cuantas_celulas(desacuerdo, "
        "tipos_consultados, tipos_disponibles)",
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    for nombre, curva in (("file", por_fichero), ("diversity", por_diversidad)):
        print(f"  {nombre}: " + "  ".join(f"k={f['k']}:{f['aciertos']}" for f in curva))
    print(f"  the constant {MAXIMO_DE_CELULAS} stays: {sigue}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mide", action="store_true", required=True)
    parser.parse_args()
    return mide()


if __name__ == "__main__":
    raise SystemExit(main())
