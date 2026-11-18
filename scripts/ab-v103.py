"""The A/B of the composition, what it destroys, one iteration and the control (T34-T38).

# Declared before measuring

Everything that could be chosen after seeing the result is fixed in `DISENO` and is written to
`examples/ab-v103-diseno.json` by `--diseno`, **before** any accuracy of a MoE has been computed:
which cells each variant consults, the rule, the denominators of R172, the one extra variant of
T36, the shuffles of the control and the resolution of the comparison. `--mide` refuses to run if
the design on disk is not the one in this file.

# No generation

Every variant is a rule applied to answers that already exist: the dense cells from the dumps of
earlier rounds, the three MoE from `examples/moe-v103-raw.json`. Both variants read the same rows
of the same session, so the A/B is interleaved by construction (R3). The cost of a variant is the
tokens and milliseconds of the cells it consults, summed from those rows.

# The variants

- **A**, the rule of today: the first two cells **in the order of the pool file** that generate
  text from text and have answered the bank, composed by majority (`consenso_numerico`, the
  policy `scripts/measure-pool-v89.py` calls consensus).
- **B**: the first two cells **in the order of diversity** (`orden_por_diversidad`), composed by
  `fusion_conclusion` with support 1, which orders the fragments by support and leaves the most
  corroborated last.
- **B'** (T36, one variant and no more): the cells of B; when the two answers share no fragment
  —total disagreement— the answer of the more confident cell stands alone, otherwise B.
- **control** (T37): the rule of B over two cells drawn at random from the same candidates, with
  the declared seeds. If shuffling gives what B gives, B measures the rule and not the diversity.

Usage:
    python scripts/ab-v103.py --diseno
    python scripts/ab-v103.py --mide
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import random
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.agregacion import consenso_numerico, fusion_conclusion  # noqa: E402
from hecate.runtime.consulta_adaptativa import orden_por_diversidad  # noqa: E402

EJ: Final[Path] = RAIZ / "examples"
DISENO_JSON: Final[Path] = EJ / "ab-v103-diseno.json"
SALIDA: Final[Path] = EJ / "ab-v103.json"
POOL: Final[Path] = EJ / "pool-v103.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"
FUENTES: Final[dict[str, str]] = {
    "llama-3.2-3b": "emergence-raw-v2.json",
    "smollm2-135m": "emergence-raw-v2.json",
    "qwen2.5-coder-1.5b": "pool-celula-1.5b-v89.json",
    "olmoe-1b-7b": "moe-v103-raw.json",
    "granite-3.0-3b-a800m": "moe-v103-raw.json",
    "qwen1.5-moe-a2.7b": "moe-v103-raw.json",
}

DISENO: Final[dict[str, object]] = {
    "_about": "T34-T38: the design of the A/B, written before any accuracy of a MoE was "
    "computed. `--mide` refuses to run against a different design",
    "banco": "examples/judge-tasks.json, 140 tasks, 7 categories of 20",
    "candidatas": sorted(FUENTES),
    "por_que_estas": "the cells of pool v103 that generate text from text and have answered "
    "the 140 tasks; the remote cell and the cells that need an image have not",
    "k": 2,
    "por_que_k_2": "the ceiling the tissue obeys today (`MAXIMO_DE_CELULAS`); both variants "
    "consult the same number of cells so that only the order and the rule differ",
    "A": {"orden": "the order of the pool file", "regla": "consenso_numerico (majority)"},
    "B": {"orden": "orden_por_diversidad", "regla": "fusion_conclusion, minimo=1"},
    "B_prima": {
        "orden": "orden_por_diversidad",
        "regla": "fusion_conclusion; when the fused answer keeps no fragment shared by both "
        "cells, the answer of the more confident cell alone",
        "es_la_unica_variante_adicional": True,
    },
    "instrumento": "`acierta` of scripts/measure-pool-v89.py",
    "r172": {
        "preserva_los_aciertos": "of the tasks where at least one consulted cell is right, "
        "the fraction where the composition is right",
        "destruidos": "tasks where at least one consulted cell is right and the composition "
        "is wrong",
        "creados": "tasks where no consulted cell is right and the composition is right",
        "denominador_de_preserva": "tasks where at least one consulted cell is right, counted "
        "per variant over the 140 and per category over its 20",
        "regla_de_decision": "a variant that destroys more than it creates is regressive and "
        "is not wired, even if it wins a category",
    },
    "comparacion": {
        "diferencia": "tasks right under B minus tasks right under A, over the same 140",
        "intervalo": "percentile bootstrap of the paired per-task difference, 10000 resamples, "
        "seed 103, level 0.95",
        "resolucion": "1 task of 140 (0.0071); P6 asks for >= 2 tasks and an interval that "
        "does not include 0",
    },
    "control": {
        "que": "the rule of B over 2 cells drawn at random from the candidates",
        "semillas": list(range(20)),
        "senal_real": "tasks right under B",
        "senal_con_barajado": "mean of tasks right over the 20 shuffles",
        "desenlace": "`la_diversidad_aporta` if B exceeds every shuffle; `el_orden_no_importa` "
        "if B is inside the range of the shuffles; `la_diversidad_resta` if B is below every "
        "shuffle",
    },
    "veredicto_admitido": ["efecto real", "fragil", "artefacto"],
    "como_se_elige_el_veredicto": "`efecto real`: B beats A by >= 2 tasks, the interval "
    "excludes 0 and the control says `la_diversidad_aporta`. `artefacto`: the control says "
    "`el_orden_no_importa` or `la_diversidad_resta`. `fragil`: anything else",
    "generaciones": 0,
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


def _huella(datos: dict[str, object]) -> str:
    canonico = json.dumps(datos, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _filas() -> dict[str, dict[str, dict[str, object]]]:
    """Task -> cell -> row, for the candidate cells only."""
    agrupadas: dict[str, dict[str, dict[str, object]]] = {}
    leidos: dict[str, list[dict[str, object]]] = {}
    for celda, fichero in FUENTES.items():
        if fichero not in leidos:
            filas = _json(EJ / fichero)["filas"]
            assert isinstance(filas, list)
            leidos[fichero] = filas
        for fila in leidos[fichero]:
            if fila["celda"] == celda:
                agrupadas.setdefault(str(fila["tarea"]), {})[celda] = fila
    return agrupadas


def _candidatas() -> list[dict[str, object]]:
    celdas = _json(POOL)["celdas"]
    assert isinstance(celdas, list)
    return [celula for celula in celdas if celula["id"] in FUENTES]


def _regla_b_prima(filas: list[dict[str, object]]) -> str:
    fusion = fusion_conclusion(filas, minimo=1)
    # `supervivientes` counts the cells that contribute a fragment with support >= 2: zero means
    # the two answers share nothing, which is what "total disagreement" is here.
    if fusion.supervivientes > 0:
        return str(fusion.respuesta)
    segura = max(filas, key=lambda fila: float(str(fila.get("confianza") or 0.0)))
    return str(segura["respuesta"])


REGLAS: Final = {
    "A": lambda filas: str(consenso_numerico(filas).respuesta),
    "B": lambda filas: str(fusion_conclusion(filas, minimo=1).respuesta),
    "B_prima": _regla_b_prima,
}


def _mide(
    celdas: list[str],
    regla: str,
    agrupadas: dict[str, dict[str, dict[str, object]]],
    tareas: dict[str, dict[str, object]],
) -> dict[str, object]:
    por_tarea: dict[str, bool] = {}
    alguna: dict[str, bool] = {}
    tokens = 0
    ms = 0.0
    for tarea in sorted(tareas):
        filas = [agrupadas[tarea][celda] for celda in celdas]
        referencia = str(tareas[tarea].get("referencia") or "")
        por_tarea[tarea] = bool(_pool.acierta(REGLAS[regla](filas), referencia))
        alguna[tarea] = any(_pool.acierta(str(f["respuesta"]), referencia) for f in filas)
        tokens += sum(int(str(f["tokens"])) for f in filas)
        ms += sum(float(str(f["ms"])) for f in filas)

    def r172(ids: list[str]) -> dict[str, object]:
        base = [t for t in ids if alguna[t]]
        preservados = sum(1 for t in base if por_tarea[t])
        return {
            "n": len(ids),
            "aciertos": sum(1 for t in ids if por_tarea[t]),
            "denominador_de_preserva": len(base),
            "preserva_los_aciertos": round(preservados / len(base), 4) if base else None,
            "destruidos": len(base) - preservados,
            "creados": sum(1 for t in ids if not alguna[t] and por_tarea[t]),
        }

    categorias = sorted({str(t["categoria"]) for t in tareas.values()})
    pool = {str(c["id"]): c for c in _candidatas()}
    aportaron = sorted(
        celda
        for celda in celdas
        if any(
            _pool.acierta(
                str(agrupadas[t][celda]["respuesta"]), str(tareas[t].get("referencia") or "")
            )
            and por_tarea[t]
            for t in tareas
        )
    )
    bloques = sum(
        int(str(pool[c].get("expertos_por_token") or 0))
        * int(str(pool[c].get("capas_con_moe") or 0))
        for c in celdas
    )
    return {
        "celdas": celdas,
        "regla": regla,
        "celulas_disparadas": len(celdas),
        "celulas_que_aportaron": len(aportaron),
        "cuales_aportaron": aportaron,
        "expertos_disparados": bloques,
        "que_cuenta_expertos_disparados": "expert blocks used per generated token by the "
        "cells consulted: experts per token x layers with MoE, from the GGUF; 0 for a dense "
        "cell. It is a property of the files, not an observation of the routing",
        "que_cuenta_aportaron": "cells consulted that are right on at least one task the "
        "composition gets right; a cell that never is does not count as used",
        **r172(sorted(tareas)),
        "por_categoria": {
            c: r172([t for t in sorted(tareas) if tareas[t]["categoria"] == c]) for c in categorias
        },
        "tokens": tokens,
        "tokens_por_tarea": round(tokens / len(tareas), 2),
        "ms_sumados_de_las_celdas": round(ms, 1),
        "_por_tarea": por_tarea,
    }


def _intervalo(a: dict[str, bool], b: dict[str, bool]) -> dict[str, object]:
    ids = sorted(a)
    diferencias = [int(b[t]) - int(a[t]) for t in ids]
    azar = random.Random(103)  # noqa: S311 - a seeded resample, not a secret
    remuestras = sorted(sum(azar.choices(diferencias, k=len(diferencias))) for _ in range(10_000))
    return {
        "diferencia_en_tareas": sum(diferencias),
        "ic95_en_tareas": [remuestras[249], remuestras[9749]],
        "incluye_0": remuestras[249] <= 0 <= remuestras[9749],
        "solo_b_acierta": sum(1 for d in diferencias if d == 1),
        "solo_a_acierta": sum(1 for d in diferencias if d == -1),
    }


def mide() -> int:
    if not DISENO_JSON.exists() or _json(DISENO_JSON).get("huella") != _huella(DISENO):
        raise SystemExit("the design on disk is not the one in this file: run --diseno first")
    lista = _json(TAREAS)["tareas"]
    assert isinstance(lista, list)
    tareas = {str(t["id"]): t for t in lista}
    agrupadas = _filas()
    incompletas = [t for t in tareas if set(agrupadas.get(t, {})) != set(FUENTES)]
    if incompletas:
        raise SystemExit(f"{len(incompletas)} tasks lack a row of some candidate cell")
    candidatas = _candidatas()
    del_fichero = [str(c["id"]) for c in candidatas][:2]
    por_diversidad = orden_por_diversidad(candidatas)[:2]
    a = _mide(del_fichero, "A", agrupadas, tareas)
    b = _mide(por_diversidad, "B", agrupadas, tareas)
    b_prima = _mide(por_diversidad, "B_prima", agrupadas, tareas)

    barajados = []
    semillas = DISENO["control"]["semillas"]  # type: ignore[index]
    for semilla in semillas:
        par = random.Random(semilla).sample(sorted(FUENTES), 2)  # noqa: S311
        medida = _mide(par, "B", agrupadas, tareas)
        barajados.append({"semilla": semilla, "celdas": par, "aciertos": medida["aciertos"]})
    cifras = [int(str(x["aciertos"])) for x in barajados]
    real = int(str(b["aciertos"]))
    if real > max(cifras):
        desenlace = "la_diversidad_aporta"
    elif real < min(cifras):
        desenlace = "la_diversidad_resta"
    else:
        desenlace = "el_orden_no_importa"
    media = sum(cifras) / len(cifras)

    comparacion = _intervalo(a["_por_tarea"], b["_por_tarea"])  # type: ignore[arg-type]
    iteracion = _intervalo(a["_por_tarea"], b_prima["_por_tarea"])  # type: ignore[arg-type]
    gana = int(str(comparacion["diferencia_en_tareas"])) >= 2 and not comparacion["incluye_0"]
    if gana and desenlace == "la_diversidad_aporta":
        veredicto = "efecto real"
    elif desenlace in ("el_orden_no_importa", "la_diversidad_resta"):
        veredicto = "artefacto"
    else:
        veredicto = "fragil"

    def limpia(variante: dict[str, object]) -> dict[str, object]:
        return {k: v for k, v in variante.items() if not k.startswith("_")}

    def regresiva(variante: dict[str, object]) -> bool:
        return int(str(variante["destruidos"])) > int(str(variante["creados"]))

    datos = {
        "_about": "T34-T38: the A/B of the composition over answers that already exist. Zero "
        "generations",
        "_generated_by": "python scripts/ab-v103.py --mide",
        "diseno": "examples/ab-v103-diseno.json",
        "huella_del_diseno": _huella(DISENO),
        "generaciones": 0,
        "A": limpia(a),
        "B": limpia(b),
        "B_prima": limpia(b_prima),
        "B_menos_A": comparacion,
        "B_prima_menos_A": iteracion,
        "p6_se_cumple": gana,
        "r172": {
            "A_es_regresiva": regresiva(a),
            "B_es_regresiva": regresiva(b),
            "B_prima_es_regresiva": regresiva(b_prima),
            "se_cablea_B": gana and not regresiva(b),
        },
        "control": {
            "senal_real": real,
            "senal_con_barajado": round(media, 2),
            "rango_del_barajado": [min(cifras), max(cifras)],
            "caida": round(real - media, 2),
            "desenlace": desenlace,
            "barajados": barajados,
        },
        "coste": {
            "alcance": {"numerador": len(tareas), "denominador": len(tareas)},
            "que_se_suma": "the tokens and milliseconds of the cells each variant consults, "
            "from their own rows; the rule itself generates nothing",
            "tokens_por_tarea": {
                "A": a["tokens_por_tarea"],
                "B": b["tokens_por_tarea"],
            },
            "ms_no_comparables": "the dense rows come from the CPU build of earlier rounds and "
            "the MoE rows from the GPU build: the two sums are published, not compared",
            "ms_sumados": {
                "A": a["ms_sumados_de_las_celdas"],
                "B": b["ms_sumados_de_las_celdas"],
            },
        },
        "veredicto": veredicto,
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    for nombre, v in (("A", a), ("B", b), ("B'", b_prima)):
        print(
            f"  {nombre:3s} {v['celdas']} -> {v['aciertos']}/140, preserves "
            f"{v['preserva_los_aciertos']}, destroyed {v['destruidos']}, created {v['creados']}"
        )
    print(f"  B - A: {comparacion}")
    print(f"  control: real {real}, shuffled {media:.2f} {min(cifras)}-{max(cifras)}: {desenlace}")
    print(f"  verdict: {veredicto}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--diseno", action="store_true", help="write the design, before measuring")
    modo.add_argument("--mide", action="store_true", help="measure against the sealed design")
    args = parser.parse_args()
    if args.mide:
        return mide()
    if SALIDA.exists():
        raise SystemExit("the A/B is already measured: the design is not rewritten after it")
    DISENO_JSON.write_text(
        json.dumps({**DISENO, "huella": _huella(DISENO)}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"design written, fingerprint {_huella(DISENO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
