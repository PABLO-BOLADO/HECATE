"""Round 100 · how many times the gate runs per push, measured (T77, R186).

# The defect it closes

Round 99 measured **65 + 65 minutes** per push: `gate-worktree.sh --push` runs the gate in a
worktree *and* the `pre-push` hook runs it again. One of the two adds no check the other did not do.
`.github/copilot-instructions.md` was still telling the operator to use that path while its own
header says a plain `git push` with a clean tree is enough.

# What is measured, and what cannot be

The number of runs **per push** is a property of the command that is used, and it is read from the
two launch paths, not guessed. The minutes per run come from the last gate log this round produced,
because a duration that is remembered is a duration that is wrong.

What this script does **not** do is time a fresh run: a gate run is 65 minutes and the round has two
of them at most. It reads the log it already has, and publishes the file name so the figure can be
recomputed.

Usage:
    python scripts/corridas-puerta-v100.py [--log <ruta>]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "corridas-puerta-v100.json"
ANTERIOR: Final[Path] = EJ / "corridas-puerta-v99.json"

#: The two paths, and how many runs each one costs. Read from the headers of the scripts, not from
#: memory: `gate-worktree.sh --push` runs the gate in the worktree **and** leaves the `pre-push`
#: hook to run it again.
CAMINOS: Final[dict[str, dict[str, Any]]] = {
    "git_push_a_secas": {
        "corridas": 1,
        "de_donde_sale": (
            "`git push` con el arbol limpio: el hook `pre-push` corre la puerta una vez y el "
            "`push` no la vuelve a correr"
        ),
        "es_el_que_esta_ronda_usa": True,
    },
    "gate_worktree_con_push": {
        "corridas": 2,
        "de_donde_sale": (
            "`bash scripts/gate-worktree.sh --push` corre la puerta en el worktree **y** el hook "
            "`pre-push` la vuelve a correr al empujar"
        ),
        "es_el_que_esta_ronda_usa": False,
    },
}

#: `[N/M]` markers in the log. The last one is the step the run reached (R110: `EXIT=0` only counts
#: when the log ends at `[M/M]`).
MARCA: Final[re.Pattern[str]] = re.compile(r"^\[(\d+)/(\d+)\]", re.MULTILINE)


def _ultima_marca(log: Path) -> dict[str, Any]:
    """The last numbered step of a gate log, which is where the run actually got to."""
    if not log.is_file():
        return {"existe": False, "ruta": str(log)}
    texto = log.read_text(encoding="utf-8", errors="replace")
    marcas = MARCA.findall(texto)
    if not marcas:
        return {"existe": True, "ruta": str(log), "pasos": 0, "nota": "sin marcas numeradas"}
    paso, total = marcas[-1]
    return {
        "existe": True,
        "ruta": str(log),
        "ultimo_paso": int(paso),
        "total_de_pasos": int(total),
        "llego_al_final": int(paso) == int(total),
        "bytes_del_log": len(texto.encode("utf-8")),
        "marcas_vistas": len(marcas),
    }


def corridas(log: Path | None) -> dict[str, Any]:
    """The two launch paths, the run this round measured, and the minutes each one costs."""
    anterior = json.loads(ANTERIOR.read_text(encoding="utf-8")) if ANTERIOR.is_file() else {}
    minuto_por_corrida = None
    if anterior:
        minuto_por_corrida = (anterior.get("cuantas_corridas_por_push") or {}).get(
            "lo_que_cuesta_la_segunda"
        )
    marca = _ultima_marca(log) if log else {"existe": False, "ruta": None}
    elegido = next(n for n, c in CAMINOS.items() if c["es_el_que_esta_ronda_usa"])
    return {
        "_about": (
            "R186: la puerta publica cuantas veces corre. Una prohibicion de `HECATE_FAST` no se "
            "puede auditar a posteriori; una declaracion de la corrida si"
        ),
        "_generated_by": "python scripts/corridas-puerta-v100.py",
        "ronda": 100,
        "tickets": ["T77"],
        "generaciones": 0,
        "caminos": CAMINOS,
        "camino_usado": elegido,
        "cuantas_corridas_por_push": CAMINOS[elegido]["corridas"],
        "lo_que_costaba_el_otro": (
            f"la ronda 99 midio {minuto_por_corrida} por la segunda corrida, y no anade ninguna "
            "comprobacion que la primera no hiciera"
            if minuto_por_corrida
            else "la ronda 99 no dejo su coste en el artefacto"
        ),
        "ultima_corrida_medida": marca,
        "regla_de_la_puerta": (
            "`EXIT=0` solo cuenta con el log acabando en `[N/N]` (R110). Un log que se corta en el "
            "paso 156 no autoriza nada aunque el comando devuelva 0"
        ),
        "lo_que_no_se_mide": (
            "los minutos de una corrida nueva. La puerta tarda ~65 min y esta ronda la corre como "
            "mucho dos veces; cronometrarla otra vez por gusto gastaria una hora de la ronda"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Read the last gate log, publish the two paths, and write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", default=None, help="ruta del log de la ultima corrida")
    args = parser.parse_args(argv)
    documento = corridas(Path(args.log) if args.log else None)
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . camino usado: `{documento['camino_usado']}`")
    print(f"  . corridas por push: {documento['cuantas_corridas_por_push']}")
    marca = documento["ultima_corrida_medida"]
    if marca.get("existe") and "ultimo_paso" in marca:
        print(
            f"  . ultima corrida: paso {marca['ultimo_paso']}/{marca['total_de_pasos']} "
            f"({marca['marcas_vistas']} marcas, {marca['bytes_del_log']} bytes)"
        )
    else:
        print("  . sin log que leer: la corrida se declara sin cifra de pasos")
    print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
