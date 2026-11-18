"""Do two cells say the same thing? The overlap between cells, measured on the bank (T25, T27).

# Two overlaps, and only one of them can be measured across models

The brief defines the overlap of two MoE as the Jaccard of the **sets of experts** each one
activates. Inside one model that is a measurement. Across two models it is not: expert 5 of a
model with 64 experts and expert 5 of a model with 40 are two unrelated matrices that share an
index. A Jaccard over those indices would be a number, and it would mean nothing. That overlap
also needs the gate of every block observed token by token, which the engine does not expose.
It is published here as `no_medido`, with that reason, instead of as a figure.

What two cells of any architecture do share is the bank. So the overlap that is measured is
**functional**, and it answers the question the rule asks —are these two cells one cell?—
without pretending to look inside:

- `jaccard_de_aciertos`: of the tasks either cell gets right, the fraction both get right;
- `correlacion_por_categoria`: Pearson between their accuracy in the seven categories.

# The threshold, declared before looking

`UMBRAL = 0.80` on the Jaccard of right answers, the same figure rule R204 uses. It is written in
this file, which was committed before any pair was computed. Two cells at or above it are
declared redundant: they contribute once, not twice.

Zero generations: it reads rows that exist.

Usage:
    python scripts/solapamiento-v103.py --mide
"""

from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import math
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "solapamiento-v103.json"
UMBRAL: Final[float] = 0.80
FUENTES: Final[dict[str, str]] = {
    "llama-3.2-3b": "emergence-raw-v2.json",
    "smollm2-135m": "emergence-raw-v2.json",
    "qwen2.5-coder-1.5b": "pool-celula-1.5b-v89.json",
    "olmoe-1b-7b": "moe-v103-raw.json",
    "granite-3.0-3b-a800m": "moe-v103-raw.json",
    "qwen1.5-moe-a2.7b": "moe-v103-raw.json",
}

_spec = importlib.util.spec_from_file_location("_pool", RAIZ / "scripts" / "measure-pool-v89.py")
assert _spec is not None
assert _spec.loader is not None
_pool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pool)


def _json(ruta: Path) -> dict[str, object]:
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert isinstance(datos, dict)
    return datos


def _pearson(a: list[float], b: list[float]) -> float | None:
    media_a, media_b = sum(a) / len(a), sum(b) / len(b)
    da = [x - media_a for x in a]
    db = [x - media_b for x in b]
    norma = math.sqrt(sum(x * x for x in da) * sum(x * x for x in db))
    if norma == 0:
        return None
    return round(sum(x * y for x, y in zip(da, db, strict=True)) / norma, 4)


def mide() -> int:
    lista = _json(EJ / "judge-tasks.json")["tareas"]
    assert isinstance(lista, list)
    tareas = {str(t["id"]): t for t in lista}
    categorias = sorted({str(t["categoria"]) for t in lista})
    pool = _json(EJ / "pool-v103.json")["celdas"]
    assert isinstance(pool, list)
    tipo = {str(c["id"]): str(c["tipo_de_modelo"]) for c in pool}

    aciertos: dict[str, set[str]] = {}
    for celda, fichero in FUENTES.items():
        filas = _json(EJ / fichero)["filas"]
        assert isinstance(filas, list)
        aciertos[celda] = {
            str(f["tarea"])
            for f in filas
            if f["celda"] == celda
            and _pool.acierta(str(f["respuesta"]), str(tareas[str(f["tarea"])]["referencia"]))
        }
    perfil = {
        celda: [
            sum(1 for t in buenas if tareas[t]["categoria"] == categoria) / 20
            for categoria in categorias
        ]
        for celda, buenas in aciertos.items()
    }
    pares = []
    for a, b in itertools.combinations(sorted(FUENTES), 2):
        union = aciertos[a] | aciertos[b]
        jaccard = round(len(aciertos[a] & aciertos[b]) / len(union), 4) if union else None
        pares.append(
            {
                "a": a,
                "b": b,
                "tipos": [tipo[a], tipo[b]],
                "aciertan_los_dos": len(aciertos[a] & aciertos[b]),
                "acierta_alguno": len(union),
                "solo_a": len(aciertos[a] - aciertos[b]),
                "solo_b": len(aciertos[b] - aciertos[a]),
                "jaccard_de_aciertos": jaccard,
                "correlacion_por_categoria": _pearson(perfil[a], perfil[b]),
                "redundantes": jaccard is not None and jaccard >= UMBRAL,
            }
        )
    redundantes = [[p["a"], p["b"]] for p in pares if p["redundantes"]]
    moe = [p for p in pares if p["tipos"] == ["MoE", "MoE"]]
    datos = {
        "_about": "T25/T27: the functional overlap between the cells of pool v103 that have "
        "answered the bank. The overlap of expert sets across models is not measured, and "
        "says why",
        "_generated_by": "python scripts/solapamiento-v103.py --mide",
        "ronda": "103-bis",
        "generaciones": 0,
        "n": {"tareas": len(tareas), "categorias": len(categorias), "celulas": len(FUENTES)},
        "umbral": UMBRAL,
        "umbral_declarado_antes": "in this script, committed before any pair was computed",
        "pares": pares,
        "parejas_redundantes": redundantes,
        "pares_de_moe": moe,
        "solapamiento_de_expertos": {
            "medido": False,
            "por_que": "the engine does not expose which experts each token is routed to, and "
            "expert indices of two different models name unrelated matrices: a Jaccard over "
            "them is not a measurement",
            "que_haria_falta": "a hook on the gate of every MoE block, per model, and a "
            "comparison of what the experts do rather than of their indices",
        },
        "lo_que_dice_y_lo_que_no": "a low overlap says two cells get different tasks right; "
        "it does not say a composition can use that, which is what the A/B measures",
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    for p in pares:
        print(
            f"  {p['a']:22s} {p['b']:22s} jaccard {p['jaccard_de_aciertos']}  "
            f"r {p['correlacion_por_categoria']}  both {p['aciertan_los_dos']}"
        )
    print(f"redundant pairs at {UMBRAL}: {redundantes}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mide", action="store_true", required=True)
    parser.parse_args()
    return mide()


if __name__ == "__main__":
    raise SystemExit(main())
