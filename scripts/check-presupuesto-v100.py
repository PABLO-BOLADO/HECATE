"""The round-100 generation budget, declared and executed (R124, R166).

# The defect it closes

Round 97 declared its generations in one phase and executed them in another, and published **562
against a declared 460**: one field with two meanings. R124 asks a budget to be declared before the
work and executed or returned afterwards, and R166 asks it to publish **three numbers per block**,
not one: declared, executed, returned.

# What this script does

It holds the declaration as a constant — so the declaration cannot be edited to match the result
after the fact — and reads the executed count from the artefacts that actually ran. A block whose
artefact is missing publishes `ejecutadas: 0` and stays `pendiente`, which is a legal state: a
`medido: false` is honest, an invented 140 is not.

Usage:
    python scripts/check-presupuesto-v100.py [--declara]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "presupuesto-v100.json"

#: **Frozen before the work.** Five blocks, 1 040 generationes. Round 99 closed with nothing
#: pending (it withdrew 520 with ADR 0239), so round 100 opens at zero and has to close at zero.
BLOQUES: Final[tuple[dict[str, Any], ...]] = (
    {
        "bloque": "A/B del laboratorio · 4 brazos x 140 tareas",
        "fase": 3,
        "declaradas": 560,
        "artefacto": "examples/laboratorio-v100.json",
        "clave": "tareas_generadas",
    },
    {
        "bloque": "concurrencia · 4 niveles x 140 tareas",
        "fase": 3,
        "declaradas": 280,
        "artefacto": "examples/laboratorio-v100.json",
        "clave": "tareas_generadas_concurrencia",
    },
    {
        "bloque": "tokens_por_tarea · dos contratos x 140",
        "fase": 3,
        "declaradas": 140,
        "artefacto": "examples/eficiencia-v100.json",
        "clave": "tareas_generadas",
    },
    {
        "bloque": "versatilidad · el segundo especialista",
        "fase": 3,
        "declaradas": 0,
        "artefacto": "examples/versatilidad-v100.json",
        "clave": "tareas_generadas",
        "por_que_cero": "se mide sobre el banco que ya existe: no se generan tareas nuevas (R117)",
    },
    {
        "bloque": "margen",
        "fase": 3,
        "declaradas": 60,
        "artefacto": None,
        "clave": None,
        "por_que_cero": "se devuelve si no se usa; no se inventa un uso para gastarlo",
        "devuelta_por": "declarado como margen y devuelto entero: no hay un bloque que lo pida",
    },
)


def _leer(ruta: str | None, clave: str | None) -> int:
    """The generations one artefact says it ran. A missing artefact is zero, not a guess."""
    if not ruta or not clave:
        return 0
    fichero = EJ / Path(ruta).name
    if not fichero.is_file():
        return 0
    try:
        datos = json.loads(fichero.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0
    valor = datos.get(clave)
    return int(valor) if isinstance(valor, int | float) else 0


def presupuesto() -> dict[str, Any]:
    """The five blocks with their three numbers each, and the round total.

    **`devueltas` is not the arithmetic complement of `ejecutadas`.** A block is *returned* only
    when it declares `devuelta_por` — a written reason with its command — and is *pending*
    otherwise. Computing `declared - executed` and calling it returned would make the pending
    column zero by construction, which is the shape of every control this round is chasing.
    """
    filas: list[dict[str, Any]] = []
    for bloque in BLOQUES:
        ejecutadas = _leer(bloque["artefacto"], bloque["clave"])
        declaradas = int(bloque["declaradas"])
        motivo = bloque.get("devuelta_por")
        devueltas = max(0, declaradas - ejecutadas) if motivo else 0
        pendiente = max(0, declaradas - ejecutadas - devueltas)
        filas.append(
            {
                **bloque,
                "ejecutadas": ejecutadas,
                "devueltas": devueltas,
                "pendiente": pendiente,
                "cumple": pendiente == 0,
            }
        )
    total_declaradas = sum(int(f["declaradas"]) for f in filas)
    total_ejecutadas = sum(int(f["ejecutadas"]) for f in filas)
    total_devueltas = sum(int(f["devueltas"]) for f in filas)
    return {
        "_about": (
            "R124 y R166: el presupuesto de generacion de la ronda 100, declarado antes de "
            "ejecutar y con los tres numeros por bloque. Declarar, ejecutar, devolver: un campo "
            "con dos significados es lo que hizo que la ronda 97 publicara 562 sobre 460"
        ),
        "_generated_by": "python scripts/check-presupuesto-v100.py",
        "ronda": 100,
        "tickets": ["T61"],
        "declaradas": total_declaradas,
        "ejecutadas": total_ejecutadas,
        "devueltas": total_devueltas,
        "pendiente_al_cerrar": total_declaradas - total_ejecutadas - total_devueltas,
        "bloques": filas,
        "nota_del_pendiente": (
            "el pendiente de R124 es lo declarado y no ejecutado NI devuelto con un motivo "
            "escrito. Un bloque sin artefacto y sin motivo es pendiente, no devuelto: si no, la "
            "columna saldria cero por construccion"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Measure, print the three numbers, and write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--declara", action="store_true")
    args = parser.parse_args(argv)

    documento = presupuesto()
    if args.declara:
        print("  . bloques declarados ANTES de ejecutar:")
        for fila in BLOQUES:
            print(f"    {fila['declaradas']:>4}  {fila['bloque']}")
        print(f"    ----\n    {sum(int(f['declaradas']) for f in BLOQUES):>4}  total")
        return 0

    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for fila in documento["bloques"]:
        print(
            f"  {fila['bloque'][:44]:<46} declaradas {fila['declaradas']:>4} · "
            f"ejecutadas {fila['ejecutadas']:>4} · devueltas {fila['devueltas']:>4} · "
            f"pendiente {fila['pendiente']:>4}"
        )
    print(
        f"  total: declaradas {documento['declaradas']} · ejecutadas {documento['ejecutadas']} · "
        f"devueltas {documento['devueltas']} · pendiente {documento['pendiente_al_cerrar']}"
    )
    print(f"  escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
