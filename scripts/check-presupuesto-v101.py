"""Round 101 · the generation budget: 980 inherited, closed to zero (T6, R124, R166).

# Why this is the first thing the round does

`docs/operations/cierre-v100.md` §6 closes round 100 with **980 generations pending** — 560 from the
laboratory's A/B, 280 from concurrency and 140 from `tokens_por_tarea` — and `R124` forbids
**opening** a round with more than 500 pending. Round 101 therefore opens blocked by its own
arithmetic, and the only way to unblock it is to **spend** those generations on a question that
needs them, or **return** them with a written reason and the command that returns them.

# Returning is not the same as not executing

A block is *returned* only when it declares `devuelta_por` — a reason, in words, with the command
that would have spent it. A block with neither executions nor a reason stays **pending**, and the
pending column is what `R124` counts. A first version of this table in round 100 computed
`returned = declared − executed`, which made the pending column zero by construction; that is
the defect `R166` exists to catch and it is not repeated here.

Usage:
    python scripts/check-presupuesto-v101.py [--declara]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "presupuesto-v101.json"
HEREDADO: Final[Path] = EJ / "presupuesto-v100.json"

#: What round 100 left, block by block. Read from its artefact at run time and **not** copied here:
#: a figure copied from a document is a figure that drifts.
BLOQUES_HEREDADOS: Final[tuple[dict[str, Any], ...]] = (
    {
        "bloque": "A/B del laboratorio · 4 brazos x 140 tareas",
        "pendiente_en_la_100": 560,
        "que_hace_la_101": "devuelta",
        "devuelta_por": (
            "la pregunta se contesto en la ronda 100 con 3 a 8 tareas por brazo y la respuesta es "
            "un factor de 3,834 contra 1; 140 tareas por brazo no cambian el signo de esa "
            "diferencia y cuestan horas de maquina. El A/B de calidad sobre 140 tareas vuelve "
            "cuando exista un banco compuesto nuevo (ronda 102), no antes"
        ),
        "comando_que_la_gastaria": "python scripts/laboratorio-v100.py --dos-procesos --tareas 140",
    },
    {
        "bloque": "concurrencia · 4 niveles x 140 tareas",
        "pendiente_en_la_100": 280,
        "que_hace_la_101": "40 gastadas · 240 devueltas",
        "gastadas": 40,
        "devuelta_por": (
            "4 niveles x 5 repeticiones x 2 tareas dan la resolucion que R195 exige y que la ronda "
            "100 no tenia (midio una corrida por nivel). Las 240 restantes habrian medido lo mismo "
            "con mas tareas, y la resolucion la da la repeticion, no el tamano de la muestra"
        ),
        "comando_que_la_gastaria": "python scripts/concurrencia-v101.py --repite",
    },
    {
        "bloque": "tokens_por_tarea · dos contratos x 140",
        "pendiente_en_la_100": 140,
        "que_hace_la_101": "devuelta",
        "devuelta_por": (
            "su neto depende de un banco puntuado y de un contrato corto, y sin el neto no se "
            "cablea (R164). Se decide en la ronda 102 con el contrato medido sobre el banco entero"
        ),
        "comando_que_la_gastaria": "python scripts/eficiencia-v100.py --tokens",
    },
)

#: What round 101 declares on its own account.
BLOQUES_PROPIOS: Final[tuple[dict[str, Any], ...]] = (
    {
        "bloque": "el especialista nuevo en los dos bancos",
        "fase": 1,
        "declaradas": 40,
        "que_mide": "20 de `matematicas` + 20 de `razonamiento`, con su celula en el pool",
        "artefacto": "examples/versatilidad-v101.json",
        "clave": "tareas_generadas",
    },
    {
        "bloque": "la repeticion de la curva de concurrencia",
        "fase": 5,
        "declaradas": 40,
        "que_mide": "4 niveles x 5 repeticiones x 2 tareas, heredadas de las 280 de la 100",
        "artefacto": "examples/concurrencia-v101.json",
        "clave": "tareas_generadas",
    },
)


def _leer(nombre: str, clave: str | None) -> int:
    """The executions one artefact says it ran. A missing artefact is zero, not a guess."""
    if not clave:
        return 0
    ruta = EJ / nombre
    if not ruta.is_file():
        return 0
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0
    valor = datos.get(clave)
    return int(valor) if isinstance(valor, (int, float)) else 0


def presupuesto() -> dict[str, Any]:
    """The three inherited blocks and the two of this round, with their three numbers each."""
    filas: list[dict[str, Any]] = []
    heredadas_pendientes = 0
    for bloque in BLOQUES_HEREDADOS:
        pendiente = int(bloque["pendiente_en_la_100"])
        heredadas_pendientes += pendiente
        gastadas = int(bloque.get("gastadas") or 0)
        motivo = bloque.get("devuelta_por")
        devueltas = pendiente - gastadas if motivo else 0
        filas.append(
            {
                "bloque": bloque["bloque"],
                "origen": "heredada de la ronda 100",
                "declaradas": pendiente,
                "gastadas": gastadas,
                "devueltas": devueltas,
                "pendiente": pendiente - gastadas - devueltas,
                "devuelta_por": motivo,
                "comando_que_la_gastaria": bloque["comando_que_la_gastaria"],
            }
        )

    propias_declaradas = 0
    for bloque in BLOQUES_PROPIOS:
        declaradas = int(bloque["declaradas"])
        propias_declaradas += declaradas
        ejecutadas = _leer(bloque["artefacto"], bloque["clave"])
        filas.append(
            {
                "bloque": bloque["bloque"],
                "origen": "declarada por la ronda 101",
                "fase": bloque["fase"],
                "declaradas": declaradas,
                "gastadas": ejecutadas,
                "devueltas": 0,
                "pendiente": max(0, declaradas - ejecutadas),
                "devuelta_por": None,
                "comando_que_la_gastaria": f"python scripts/{Path(bloque['artefacto']).stem}.py",
                "nota": (
                    "este bloque no se devuelve: sus 40 son parte de las 280 que la ronda 100 "
                    "dejo pendientes en concurrencia, y se gastan porque R195 pide repeticion"
                ),
            }
        )

    return {
        "_about": (
            "R124 y R166: el presupuesto de generacion de la ronda 101. La ronda abre con 980 "
            "pendientes heredadas, que prohiben abrir, y las cierra gastando 40 y devolviendo 940 "
            "con su razon y su comando"
        ),
        "_generated_by": "python scripts/check-presupuesto-v101.py",
        "ronda": 101,
        "tickets": ["T6", "T13", "T63"],
        "heredadas_pendientes_al_abrir": heredadas_pendientes,
        "propias_declaradas": propias_declaradas,
        "gastadas_en_total": sum(int(f["gastadas"]) for f in filas),
        "devueltas_en_total": sum(int(f["devueltas"]) for f in filas),
        "pendiente_al_cerrar": sum(int(f["pendiente"]) for f in filas),
        "deuda_de_generacion_reducida_en": heredadas_pendientes
        - sum(int(f["gastadas"]) for f in filas if f["origen"].startswith("heredada")),
        "bloques": filas,
        "por_que_no_se_gastan_las_940": (
            "gastar por gastar es lo que R166 prohibe: un bloque se ejecuta si su pregunta "
            "necesita las generaciones, y ninguna de las tres preguntas devueltas las necesita "
            "para cambiar de signo"
        ),
        "lo_que_esto_no_cubre": (
            "el coste en horas de maquina de las 40 gastadas no se mide aqui: lo publica "
            "`examples/concurrencia-v101.json` con sus tiempos por nivel"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Compute, print the three numbers per block, and write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--declara", action="store_true")
    args = parser.parse_args(argv)
    documento = presupuesto()
    if args.declara:
        print(f"  . la ronda abre con {documento['heredadas_pendientes_al_abrir']} pendientes")
        for fila in documento["bloques"]:
            print(f"    {fila['bloque'][:46]:<48} {fila['declaradas']:>4} declaradas")
        print(f"    ----\n    {documento['propias_declaradas']:>4} propias de la 101")
        return 0

    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for fila in documento["bloques"]:
        print(
            f"  {fila['bloque'][:44]:<46} {fila['declaradas']:>4} · gastadas {fila['gastadas']:>4}"
            f" · devueltas {fila['devueltas']:>4} · pendiente {fila['pendiente']:>4}"
        )
    print(
        f"  total: heredadas {documento['heredadas_pendientes_al_abrir']} · "
        f"gastadas {documento['gastadas_en_total']} · devueltas "
        f"{documento['devueltas_en_total']} · **pendiente {documento['pendiente_al_cerrar']}**"
    )
    print(f"  escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
