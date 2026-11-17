"""Round 102 · the budget: 80 pending, 0 spent, 80 returned, 0 left (T7, R124, R166).

# What the round opens with, and what it owes

Round 101 closed with **80 pending**: under R124's ceiling of 500, so the round may open, and over
zero, so the round owes an answer. This artefact gives it: **0 spent, 80 returned, 0 left**, with a
reason and a command per block.

# The two blocks are not the ones the round's brief names

The brief's budget table says the 80 pending are *"concurrencia (40)"* and
*"tokens_por_tarea (40)"*. `examples/presupuesto-v101.json` says something else, and the
artefact wins (R177: when the brief and the tree disagree, the tree wins and the
disagreement is written down):

| block | declared | spent | returned | pending |
| --- | ---: | ---: | ---: | ---: |
| A/B del laboratorio | 560 | 0 | 560 | 0 |
| concurrencia | 280 | 40 | 240 | **0** |
| `tokens_por_tarea` | 140 | 0 | 140 | **0** |
| el especialista nuevo en los dos bancos | 40 | 0 | 0 | **40** |
| la repeticion de la curva de concurrencia | 40 | 0 | 0 | **40** |

The two names the brief uses closed at **pending 0**. Returning them would be returning blocks that
were already returned, which is a block not executed under another name.

# The two reasons, and they are different reasons

* **The specialist (40).** It existed to feed `versatilidad`, and `versatilidad` was
  **retired by its own control** (ADR 0257): the real signal was −0,3029 and the shuffled
  control −0,1904, so the axis
  separates the wrong way. Generating a specialist for a retired axis re-measures a falsified
  prediction (R14), and R203 forbids reopening the axis without a new bank whose shuffle cannot
  produce signal by construction. Returning the 40 is the only legal move.
* **The repetition of the concurrency curve (40).** It was **already executed**. Round 101's own
  artefact publishes `estabilidad_entre_corridas.corridas: 3` and every level carries
  `repeticiones: 5`, above the declared minimum of 3. The 40 are not pending; they are spent, and
  producing them twice would be the double-counting this artefact has to name.

# The defect this artefact publishes about round 101's own table

Three figures, all measured against `examples/presupuesto-v101.json`:

1. The declared total is **1 060**, not **1 040**: the five blocks are 560 + 280 + 140 + 40 + 40.
2. There is **no `margen` block of 60** anywhere in the artefact.
3. The repetition block's own `nota` says *"sus 40 son parte de las 280 ... y se gastan"* while its
   own fields say `gastadas: 0` and `pendiente: 40`. **The note and the fields contradict
   each other**, and that contradiction is what made the block look pending for a whole
   round.

This artefact does not rewrite round 101's ledger (R123). It records the three defects, returns the
80 with the two real reasons, and closes at **0**.

Usage:
    python scripts/check-presupuesto-v102.py --escribe
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "presupuesto-v102.json"
ANTERIOR: Final[Path] = EJ / "presupuesto-v101.json"

#: What the round declares for itself. Zero, and it says why (R138).
PROPIAS: Final[int] = 0
#: The ceiling a round may not cross when it opens (R124).
TECHO_DE_R124: Final[int] = 500

#: The two blocks that were really pending, with the reason each is returned.
BLOQUES_DEVUELTOS: Final[tuple[dict[str, Any], ...]] = (
    {
        "bloque": "el especialista nuevo en los dos bancos",
        "declaradas": 40,
        "gastadas": 0,
        "devueltas": 40,
        "comando_que_la_gastaria": "python scripts/versatilidad-v101.py",
        "devuelta_por": (
            "el eje al que alimentaba, `versatilidad`, se retiro por su propio control (ADR 0257): "
            "senal real -0,3029 contra barajada -0,1904, separa al reves. Generar un especialista "
            "para un eje retirado es re-medir una falsacion (R14) y R203 prohibe reabrirlo sin un "
            "banco nuevo cuyo barajado no pueda producir senal por construccion"
        ),
    },
    {
        "bloque": "la repeticion de la curva de concurrencia",
        "declaradas": 40,
        "gastadas": 0,
        "devueltas": 40,
        "comando_que_la_gastaria": "python scripts/concurrencia-v101.py",
        "devuelta_por": (
            "ya se ejecuto: `examples/concurrencia-v101.json` publica "
            "`estabilidad_entre_corridas.corridas: 3` y cada nivel lleva `repeticiones: 5`, "
            "por encima del minimo declarado de 3. La curva satura a cuatro peticiones "
            "en vuelo y la resolucion la da la repeticion, no el tamano de la muestra "
            "(R195), asi que repetirla otra vez mide lo mismo"
        ),
    },
)

#: Where the brief and the tree disagree, published instead of silently corrected.
DESACUERDOS: Final[tuple[dict[str, Any], ...]] = (
    {
        "que_dice_el_prompt": (
            "total declarado 1 040 (A/B 560 + concurrencia 280 + tokens 140 + margen 60)"
        ),
        "que_dice_el_arbol": "1 060: 560 + 280 + 140 + 40 + 40",
        "clase": "aritmetica",
        "prueba": "sum(b['declaradas'] for b in examples/presupuesto-v101.json['bloques']) == 1060",
    },
    {
        "que_dice_el_prompt": "hay un bloque `margen` de 60",
        "que_dice_el_arbol": "no existe ningun bloque con ese nombre",
        "clase": "concepto",
        "prueba": "[b['bloque'] for b in ...]['bloques'] no contiene 'margen'",
    },
    {
        "que_dice_el_prompt": "los 80 pendientes son concurrencia (40) y tokens_por_tarea (40)",
        "que_dice_el_arbol": (
            "esos dos cerraron con pendiente 0; los 80 son el especialista nuevo (40) y la "
            "repeticion de la curva (40)"
        ),
        "clase": "concepto",
        "prueba": "los dos bloques con `pendiente > 0` en presupuesto-v101.json",
    },
    {
        "que_dice_el_prompt": "la repeticion de la curva esta pendiente",
        "que_dice_el_arbol": (
            "se ejecuto: `concurrencia-v101.json` publica `corridas: 3`; su propia `nota` dice que "
            "sus 40 `se gastan`, mientras sus campos dicen `gastadas: 0`"
        ),
        "clase": "concepto",
        "prueba": "examples/concurrencia-v101.json['estabilidad_entre_corridas']['corridas'] == 3",
    },
)


def _anterior() -> dict[str, Any]:
    """Read the round-101 budget, which is the only source for what is inherited."""
    return json.loads(ANTERIOR.read_text(encoding="utf-8"))


def presupuesto() -> dict[str, Any]:
    """Build the artefact, with its three numbers and its ceiling checked."""
    previo = _anterior()
    heredado = int(previo["pendiente_al_cerrar"])
    gastadas = sum(b["gastadas"] for b in BLOQUES_DEVUELTOS)
    devueltas = sum(b["devueltas"] for b in BLOQUES_DEVUELTOS)
    pendiente = heredado + PROPIAS - gastadas - devueltas
    if pendiente != 0:
        msg = (
            f"el presupuesto no cierra en 0: {heredado} heredadas + {PROPIAS} propias "
            f"- {gastadas} gastadas - {devueltas} devueltas = {pendiente}"
        )
        raise SystemExit(msg)
    if heredado > TECHO_DE_R124:
        msg = f"la ronda abre con {heredado} pendientes y R124 prohibe pasar de {TECHO_DE_R124}"
        raise SystemExit(msg)
    suma_declarada = sum(b["declaradas"] for b in BLOQUES_DEVUELTOS)
    if suma_declarada != heredado + PROPIAS:
        msg = (
            f"los bloques devueltos suman {suma_declarada} y lo heredado mas lo propio es "
            f"{heredado + PROPIAS}: falta un bloque o sobra"
        )
        raise SystemExit(msg)

    return {
        "_about": (
            "R124 y R166: el presupuesto de generacion de la ronda 102. Abre con 80 pendientes, "
            "gasta 0, devuelve 80 con su razon y su comando, y cierra en 0"
        ),
        "_generated_by": "python scripts/check-presupuesto-v102.py --escribe",
        "ronda": 102,
        "tickets": ["T7"],
        "heredadas_pendientes_al_abrir": heredado,
        "propias_declaradas": PROPIAS,
        "gastadas_en_total": gastadas,
        "devueltas_en_total": devueltas,
        "pendiente_al_cerrar": pendiente,
        "techo_de_r124": TECHO_DE_R124,
        "cabe_bajo_el_techo": heredado <= TECHO_DE_R124,
        "deuda_de_generacion_reducida_en": devueltas,
        "por_que_la_ronda_no_declara_generaciones": (
            "`calibracion`, `robustez_en_dificil` y la tasa de disparo se calculan sobre las 840 "
            "filas que existen desde la ronda 79; no hace falta generar nada (R138)"
        ),
        "bloques": list(BLOQUES_DEVUELTOS),
        "desacuerdos_con_el_prompt": list(DESACUERDOS),
        "lo_que_no_hace": (
            "no reescribe el libro de la ronda 101 (R123): solo lee su `pendiente_al_cerrar` y "
            "publica las cuatro divergencias que encuentra"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Parse the flags and print or write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--escribe", action="store_true", help="escribe examples/presupuesto-v102.json"
    )
    args = parser.parse_args(argv)
    documento = presupuesto()
    if args.escribe:
        SALIDA.write_text(
            json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print(
        f"heredadas {documento['heredadas_pendientes_al_abrir']} · "
        f"gastadas {documento['gastadas_en_total']} · "
        f"devueltas {documento['devueltas_en_total']} · "
        f"pendiente {documento['pendiente_al_cerrar']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
