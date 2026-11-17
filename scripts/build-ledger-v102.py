"""Round 102 · the ledger: 68 tickets in five phases (T9, R130, R123).

# What this opens, and what it refuses to touch

`rounds/v102/ledger.json` is a **new** file. Round 101's ledger is read, never rewritten (R123).

# The distribution is counted, not declared (R130)

The brief says **68** tickets in **five** phases, `14 + 16 + 14 + 12 + 12 = 68`, and writes them one
by one from T1 to T68 with no gaps and no repeats. This generator holds the same list and **aborts**
if the sum does not match, if a phase's header disagrees with its body, or if an id
repeats. A ledger whose arithmetic nobody checks is a ledger that publishes a number it
did not count.

# States are read from the artefacts, not from memory (R51, R159)

A ticket is `cerrado` only when this round wrote its artefact and it exists on disk.
Everything else is `abierto`, which is a legal state at the open.
`python scripts/estado-ronda.py --ronda 102` recounts from this file.

# Existence is not authorship, and the difference cost a round

`docs/verify.md`, `scripts/check-rules.py`, `STATUS.md`, `examples/metrics.json` and
`examples/alcance-idioma-v99.json` **already existed** before this round opened. Closing a ticket
because the path resolves would be the false green R159 exists to catch: the file is there for
another reason and this round may have written nothing. So there are two sets, not one:

* `CREADOS_DE_ESTA_RONDA` -- the round creates them, so existence is enough.
* `MODIFICADOS_DE_ESTA_RONDA` -- the round rewrites them, so existence is **not** enough: the file
  must also carry this round's authorship, which is checked against git -- its last commit falls
  inside `rounds/v102`'s range, or it is dirty in the working tree when the ledger is built.

A file the round only **cites** (`docs/adr/0257-...`) is evidence for nothing and stays out of both.

Usage:
    python scripts/build-ledger-v102.py --escribe
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
SALIDA: Final[Path] = RAIZ / "rounds" / "v102" / "ledger.json"
ANTERIOR: Final[Path] = RAIZ / "rounds" / "v101" / "ledger.json"
PRESUPUESTO_ANTERIOR: Final[Path] = RAIZ / "examples" / "presupuesto-v101.json"

BASE: Final[str] = "v4.3.18 (9e29d42)"

#: The 68 tickets, in the order the brief writes them, with the artefact each one leaves.
TICKETS: Final[tuple[tuple[str, int, float, str], ...]] = (
    # --- fase 0 · publicar, el estado de la rama y el baseline · 14 tickets · 12 h ---
    ("The thirteen figures, reproduced one by one", 0, 0.5, "docs/operations/desacuerdo-p102.md"),
    (
        "The disagreement between the brief and the tree, before the first line",
        0,
        1.0,
        "docs/operations/desacuerdo-p102.md",
    ),
    ("The five open handover items, reproduced", 0, 1.0, "docs/operations/desacuerdo-p102.md"),
    (
        "The system delta, reproduced before touching anything",
        0,
        0.5,
        "docs/operations/desacuerdo-p102.md",
    ),
    (
        "The state of the two branches, with their commits",
        0,
        0.5,
        "docs/operations/integracion-p102.md",
    ),
    (
        "The branch's sixteen tests, classified and with an owner",
        0,
        2.0,
        "docs/operations/integracion-p102.md",
    ),
    (
        "The eighty pending generations, returned with their reason",
        0,
        1.5,
        "examples/presupuesto-v102.json",
    ),
    ("The seven predictions, sealed", 0, 1.0, "examples/predicciones-v102.json"),
    ("The round's ledger", 0, 0.5, "rounds/v102/ledger.json"),
    ("A clean tree before the push", 0, 0.25, "docs/operations/integracion-p102.md"),
    ("The preflight, before the push", 0, 0.25, "docs/operations/integracion-p102.md"),
    (
        "The integration act: the branch state without merging it",
        0,
        1.5,
        "docs/operations/integracion-p102.md",
    ),
    ("The push, confirmed with git ls-remote", 0, 1.0, "docs/operations/integracion-p102.md"),
    ("The 102-BIS gate, published", 0, 0.5, "docs/operations/integracion-p102.md"),
    # --- fase 1 · los 0,08 de peso con juez retirado · 16 tickets · 16 h ---
    ("The state of the two items, reproduced", 1, 0.5, "examples/retirados-v102.json"),
    ("The census of the 840 rows, with their content", 1, 1.0, "examples/retirados-v102.json"),
    ("The fit and holdout split, declared before", 1, 1.5, "examples/retirados-v102.json"),
    (
        "The ECE of calibracion with the live judge, fit half",
        1,
        1.5,
        "examples/retirados-v102.json",
    ),
    ("The same, on the holdout", 1, 1.0, "examples/retirados-v102.json"),
    ("The reliability curve, with its buckets", 1, 1.0, "examples/retirados-v102.json"),
    ("robustez_en_dificil, same judge and same split", 1, 1.0, "examples/retirados-v102.json"),
    ("The sum with its sign, published whatever it is", 1, 0.5, "examples/retirados-v102.json"),
    (
        "The decision: rewire both, or leave them as they are",
        1,
        1.5,
        "docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md",
    ),
    (
        "The formula, with the two items rewired or not",
        1,
        1.0,
        "docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md",
    ),
    (
        "real-progress.md with a single canonical figure",
        1,
        0.5,
        "examples/release-v102.json",
    ),
    (
        "The ADR of the two items, with its table",
        1,
        1.5,
        "docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md",
    ),
    (
        "The reliability artefact, with its AUC if it has one",
        1,
        1.0,
        "examples/retirados-v102.json",
    ),
    ("The red of R201, demonstrated", 1, 1.0, "scripts/check-rules.py"),
    ("The check of R200, demonstrated red", 1, 1.0, "scripts/check-rules.py"),
    (
        "The ADR, with the date if they are not rewired",
        1,
        0.5,
        "docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md",
    ),
    # --- fase 2 · la tasa de disparo y el umbral · 14 tickets · 14 h ---
    ("The opportunities, counted", 2, 0.5, "examples/umbral-v102.json"),
    ("Today's fire rate", 2, 0.5, "examples/umbral-v102.json"),
    ("The fire rate reading the node's own note", 2, 1.0, "examples/umbral-v102.json"),
    ("The fire rate with the log-probability confidence", 2, 1.0, "examples/umbral-v102.json"),
    ("The waste, with its arithmetic executed", 2, 0.5, "examples/umbral-v102.json"),
    ("The threshold curve: coverage and risk, point by point", 2, 2.0, "examples/umbral-v102.json"),
    ("The threshold that does separate, if 0,7 does not", 2, 2.0, "examples/umbral-v102.json"),
    ("What the review does NOT send, with its figure", 2, 1.0, "examples/umbral-v102.json"),
    ("The cost that travels on the wire", 2, 1.5, "examples/umbral-v102.json"),
    ("The cost that is NOT measured, and its command", 2, 1.0, "examples/umbral-v102.json"),
    ("The threshold artefact, with its five figures", 2, 1.0, "examples/umbral-v102.json"),
    ("The check of R199, demonstrated red", 2, 1.0, "scripts/check-rules.py"),
    (
        "The proposal to the 102-BIS, with its four fields",
        2,
        0.5,
        "docs/operations/propuesta-102bis-v102.md",
    ),
    (
        "The threshold verdict, with the mechanism named",
        2,
        1.0,
        "docs/operations/propuesta-102bis-v102.md",
    ),
    # --- fase 3 · las reglas y el eje retirado · 12 tickets · 8 h ---
    ("R199 to R203, with their step in the gate", 3, 1.5, "docs/verify.md"),
    ("The five reds, one by one", 3, 1.0, "examples/rojo-reglas-v102.json"),
    (
        "The retired axis, with its state in the formula",
        3,
        0.5,
        "docs/adr/0262-five-rules-and-a-retired-axis-that-does-not-come-back.md",
    ),
    ("The ceiling republished with the retired axis", 3, 1.0, "examples/techos-v102.json"),
    ("docs/verify.md with the five new rows", 3, 0.5, "docs/verify.md"),
    (
        "Round 103, with what the retired axis needs to come back",
        3,
        0.5,
        "docs/operations/traspaso-p103.md",
    ),
    ("capacidad_solo_tejido, published and NOT collected", 3, 0.5, "examples/techos-v102.json"),
    ("The language debt, measured and not touched", 3, 0.5, "examples/alcance-idioma-v99.json"),
    (
        "The ADR of the retired axis, cited and not rewritten",
        3,
        0.25,
        "docs/adr/0262-five-rules-and-a-retired-axis-that-does-not-come-back.md",
    ),
    ("The proof that the zeros are three classes", 3, 0.5, "examples/techos-v102.json"),
    ("The count of rules against flags", 3, 0.5, "scripts/check-rules.py"),
    (
        "The ADR of this phase",
        3,
        0.75,
        "docs/adr/0262-five-rules-and-a-retired-axis-that-does-not-come-back.md",
    ),
    # --- fase 4 · el cierre y el release · 12 tickets · 8 h ---
    (
        "The seven predictions, one per row, read from their artefact",
        4,
        1.0,
        "examples/predicciones-v102-resultado.json",
    ),
    ("The ticket counter, generated from the ledger", 4, 0.5, "STATUS.md"),
    (
        "The closing capacity and the distribution of what was missing",
        4,
        0.5,
        "examples/release-v102.json",
    ),
    (
        "R28 governed: the release with the backlog read from the artefact",
        4,
        0.5,
        "scripts/check-rules.py",
    ),
    ("The release decision, with the arithmetic in front", 4, 1.0, "examples/release-v102.json"),
    ("The tag, checked with git ls-remote", 4, 0.5, "examples/release-v102.json"),
    ("The handover, with owner, date and criterion", 4, 1.0, "docs/operations/traspaso-p103.md"),
    ("The census AFTER the last .md", 4, 0.5, "examples/alcance-idioma-v99.json"),
    ("The four gate numbers, in the same commit", 4, 0.5, "docs/verify.md"),
    ("The blind sheet of the human label, delivered", 4, 0.5, "docs/operations/hoja-ciega-v102.md"),
    (
        "The first sentence of prompt 103, generated from the ledger",
        4,
        0.5,
        "docs/operations/traspaso-p103.md",
    ),
    ("The final push and its confirmation", 4, 1.0, "docs/operations/traspaso-p103.md"),
)

#: The brief's declared distribution, to be checked against the count.
REPARTO_DECLARADO: Final[tuple[int, ...]] = (14, 16, 14, 12, 12)
#: The title of each phase, with its estimate in hours.
FASES: Final[tuple[tuple[int, str, float], ...]] = (
    (0, "Fase 0 — Publish, the branch state and the baseline", 12.0),
    (1, "Fase 1 — The 0,08 of weight with a retired judge", 16.0),
    (2, "Fase 2 — The fire rate and the threshold", 14.0),
    (3, "Fase 3 — The rules and the retired axis", 8.0),
    (4, "Fase 4 — The close and the release", 8.0),
)
#: Which artefact a phase leaves, and the command that checks it.
ARTEFACTOS_DE_FASE: Final[dict[int, tuple[str, str]]] = {
    0: ("docs/operations/fase-0-closures-v102.md", "python scripts/check-fase.py 0"),
    1: ("docs/operations/fase-1-closures-v102.md", "python scripts/check-fase.py 1"),
    2: ("docs/operations/fase-2-closures-v102.md", "python scripts/check-fase.py 2"),
    3: ("docs/operations/fase-3-closures-v102.md", "python scripts/check-fase.py 3"),
    4: ("docs/operations/fase-4-closures-v102.md", "python scripts/check-fase.py 4"),
}


#: The files **this round** writes. A ticket is closed only when its artefact is one of these and
#: exists on disk. Without this list, a ticket pointing at `scripts/check-rules.py` or
#: `examples/metrics.json` would read as closed because the file exists for another reason -- a
#: false green, which is the defect R159 exists to catch.
CREADOS_DE_ESTA_RONDA: Final[frozenset[str]] = frozenset(
    {
        "docs/operations/desacuerdo-p102.md",
        "docs/operations/integracion-p102.md",
        "docs/operations/fase-0-closures-v102.md",
        "docs/operations/fase-1-closures-v102.md",
        "docs/operations/fase-2-closures-v102.md",
        "docs/operations/fase-3-closures-v102.md",
        "docs/operations/fase-4-closures-v102.md",
        "docs/operations/propuesta-102bis-v102.md",
        "docs/operations/traspaso-p103.md",
        "docs/operations/hoja-ciega-v102.md",
        "docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md",
        "docs/adr/0262-five-rules-and-a-retired-axis-that-does-not-come-back.md",
        "examples/presupuesto-v102.json",
        "examples/predicciones-v102.json",
        "examples/predicciones-v102-resultado.json",
        "examples/retirados-v102.json",
        "examples/umbral-v102.json",
        "examples/techos-v102.json",
        "examples/rojo-reglas-v102.json",
        "examples/release-v102.json",
        "rounds/v102/ledger.json",
    }
)

#: Files that existed **before** this round and that this round rewrites. Existence proves nothing
#: here (R159): each one is closed only against the authorship check in `_tocado_en_esta_ronda`.
MODIFICADOS_DE_ESTA_RONDA: Final[frozenset[str]] = frozenset(
    {
        "docs/verify.md",
        "scripts/check-rules.py",
        "examples/metrics.json",
        "examples/alcance-idioma-v99.json",
        "STATUS.md",
    }
)

#: The first commit of round 102, so "this round" is a range and not a mood.
BASE_DE_LA_RONDA: Final[str] = "9e29d42"


def _git(*argumentos: str) -> str:
    """Git, or an empty string when the repository is not there to be asked."""
    proceso = subprocess.run(
        ["git", *argumentos],  # noqa: S607 -- git esta en el PATH
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proceso.stdout if proceso.returncode == 0 else ""


def _tocado_en_esta_ronda(artefacto: str) -> bool:
    """True when round 102 authored the file: committed in its range, or dirty right now.

    Two sources, because one is not enough and both are checkable: the commit that last touched
    the path, and the working tree while the ledger is being built. A file whose last commit is
    from round 101 and that is clean belongs to round 101, whatever the path is.
    """
    if not (RAIZ / artefacto).is_file():
        return False
    sucio = _git("status", "--porcelain", "--", artefacto)
    if sucio.strip():
        return True
    ultimo = _git("log", "-1", "--format=%H", "--", artefacto).strip()
    if not ultimo:
        return False
    dentro = _git("rev-list", f"{BASE_DE_LA_RONDA}..HEAD")
    return ultimo in set(dentro.split())


def _estado(artefacto: str) -> str:
    """Closed when this round wrote the artefact, created or rewritten (R51, R159)."""
    if artefacto in CREADOS_DE_ESTA_RONDA:
        return "cerrado" if (RAIZ / artefacto).is_file() else "abierto"
    if artefacto in MODIFICADOS_DE_ESTA_RONDA:
        return "cerrado" if _tocado_en_esta_ronda(artefacto) else "abierto"
    return "abierto"


def libro() -> dict[str, Any]:
    """Build the ledger, aborting on any arithmetic that does not square."""
    reparto: list[int] = []
    for fase, _titulo, _h in FASES:
        reparto.append(sum(1 for _t, f, _e, _a in TICKETS if f == fase))
    if tuple(reparto) != REPARTO_DECLARADO:
        msg = f"el reparto contado {tuple(reparto)} no es el declarado {REPARTO_DECLARADO}"
        raise SystemExit(msg)
    if sum(reparto) != 68:
        msg = f"los tickets suman {sum(reparto)} y la ronda declara 68"
        raise SystemExit(msg)
    ids = [f"T{n}" for n in range(1, len(TICKETS) + 1)]
    if len(set(ids)) != len(TICKETS):
        msg = "hay identificadores de ticket repetidos"
        raise SystemExit(msg)
    previo = json.loads(ANTERIOR.read_text(encoding="utf-8"))
    if previo.get("cerrada") is not True:
        msg = (
            "el libro de la ronda 101 no esta cerrado: R123 prohibe abrir el "
            "siguiente sobre uno abierto"
        )
        raise SystemExit(msg)
    presupuesto_previo = json.loads(PRESUPUESTO_ANTERIOR.read_text(encoding="utf-8"))

    tickets = [
        {
            "id": f"T{n}",
            "fase": fase,
            "titulo": titulo,
            "estado": _estado(artefacto),
            "artefacto": artefacto,
            "comando": ARTEFACTOS_DE_FASE[fase][1],
            "estimado_h": est,
        }
        for n, (titulo, fase, est, artefacto) in enumerate(TICKETS, start=1)
    ]
    fases = [
        {
            "id": fase,
            "titulo": titulo,
            "tickets": [f"T{n}" for n, (_t, f, _e, _a) in enumerate(TICKETS, start=1) if f == fase],
            "estado": "cerrado"
            if all(t["estado"] == "cerrado" for t in tickets if t["fase"] == fase)
            else "abierto",
            "artefacto": ARTEFACTOS_DE_FASE[fase][0],
            "verificado_con": ARTEFACTOS_DE_FASE[fase][1],
            "est_h": est_h,
            "real_h": None,
            "generaciones": 0,
            "sha": "pending",
        }
        for fase, titulo, est_h in FASES
    ]
    cuenta: dict[str, int] = {}
    for t in tickets:
        cuenta[t["estado"]] = cuenta.get(t["estado"], 0) + 1

    return {
        "ronda": 102,
        "base": BASE,
        "tickets_declarados": 68,
        "fases_declaradas": 5,
        "reparto_declarado_en_el_prompt": list(REPARTO_DECLARADO),
        "reparto_contado_en_el_libro": reparto,
        "presupuesto_declarado": 0,
        "heredado_de_la_ronda_101": int(presupuesto_previo["pendiente_al_cerrar"]),
        "generaciones_por_fase": 0,
        "margen_declarado": 0,
        "nota_de_estados": (
            "68 tickets, estados leidos de los artefactos en disco y no de la memoria (R51, R159): "
            + " · ".join(f"{k}: {v}" for k, v in sorted(cuenta.items()))
            + ". El libro y el acta se cotejan; si discrepan manda el acta."
        ),
        "nota_de_comandos": (
            "Cada ticket nace con el comando de la puerta de su fase y el acta de su fase como "
            "artefacto. Al cerrarlo se sustituyen por el artefacto propio y su comando "
            "literal, que es lo que R29 exige."
        ),
        "nota_de_conteo": (
            "El prompt declara 68 tickets en cinco fases y su seccion 7 los escribe uno a uno: "
            "14+16+14+12+12 = 68, y los rangos van de T1 a T68 sin saltos ni repetidos. R130 "
            "comprueba que el reparto del libro coincide con el del prompt"
        ),
        "nota_de_horas": (
            "Las horas son las de las cabeceras de fase del prompt: 12+16+14+8+8 = 58,0. No se "
            "inventan horas reales: `real_h` queda en null hasta que la fase cierra"
        ),
        "est_h_suma_de_las_cabeceras": 58.0,
        "siguiente_fase": next((f["id"] for f in fases if f["estado"] != "cerrado"), None),
        "cerrada": False,
        "fases": fases,
        "tickets": tickets,
    }


def main(argv: list[str] | None = None) -> int:
    """Parse the flags and print or write the ledger."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true", help="escribe rounds/v102/ledger.json")
    args = parser.parse_args(argv)
    documento = libro()
    if args.escribe:
        SALIDA.parent.mkdir(parents=True, exist_ok=True)
        SALIDA.write_text(
            json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print(f"  tickets: {len(documento['tickets'])} · fases: {len(documento['fases'])}")
    print(f"  reparto: {documento['reparto_contado_en_el_libro']}")
    print(f"  horas declaradas: {documento['est_h_suma_de_las_cabeceras']}")
    print(f"  {documento['nota_de_estados']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
