#!/usr/bin/env python3
"""Write the round-103 ledger and check that its counts square (R124, R129).

Round 100 through 103-bis left no ledger: `rounds/` stops at `v99`. Without a ledger
`scripts/estado-ronda.py` cannot say which phase and ticket come next, which is what makes a round
resumable after the context runs out. This generator restores that constancy for round 103.

It refuses to overwrite a ledger whose `cerrada` is `true`, so re-running it never erases the proof
that the round closed.

Usage:
    python scripts/ronda-v103-ledger.py --escribe
    python scripts/ronda-v103-ledger.py --check
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LEDGER = RAIZ / "rounds" / "v103" / "ledger.json"

#: (id, title, first ticket, last ticket). The nine phases of prompt 103.
FASES: tuple[tuple[int, str, int, int], ...] = (
    (0, "Open without believing anything", 1, 6),
    (1, "The formula knows which round it lives in", 7, 12),
    (2, "No axis enters the formula by omission", 13, 18),
    (3, "The 0,08 charged with a retired judge", 19, 24),
    (4, "The item that counts machines", 25, 29),
    (5, "The document a new agent reads", 30, 36),
    (6, "Superseded, orphan and the split", 37, 42),
    (7, "Does the engine return confidence?", 43, 47),
    (8, "Close", 48, 52),
)

#: Ticket number -> (artefacto, comando). The artefacto is what proves the ticket; the command is
#: what a resuming agent runs to verify it.
TICKETS: dict[int, tuple[str, str]] = {
    1: ("docs/operations/apertura-v103.md", "git status --porcelain"),
    2: ("examples/capacidad-v103-apertura.json", "python scripts/compute-capacity.py --json"),
    3: ("docs/operations/apertura-v103.md", "grep -nE 'STEP_TOTAL=' scripts/verify.sh"),
    4: ("docs/operations/hallazgos-v103.md", "python scripts/ronda-v103-ledger.py --check"),
    5: ("docs/operations/apertura-v103.md", "ls docs/adr | tail -5"),
    6: ("rounds/v103/ledger.json", "python scripts/estado-ronda.py --ronda 103"),
    7: ("examples/ronda-vigente.json", "python scripts/ronda-vigente.py --escribe"),
    8: (
        "scripts/compute-capacity.py",
        "python -m pytest tests/python/test_capacity.py -k reloj -q",
    ),
    9: ("docs/operations/reloj-de-la-formula-v103.md", "python scripts/compute-capacity.py --json"),
    10: ("scripts/check-fase.py", "python scripts/check-fase.py 103"),
    11: ("scripts/verify.sh", "bash scripts/verify.sh --solo-191"),
    12: ("docs/adr/0265-the-formula-reads-the-round-from-the-tree.md", "ls docs/adr/0265-*"),
    13: ("examples/eje-capacidad-v103.json", "python scripts/ejes-v103.py --escribe-capacidad"),
    14: (
        "examples/eje-versatilidad-v103.json",
        "python scripts/ejes-v103.py --escribe-versatilidad",
    ),
    15: ("tests/python/test_capacity.py", "python -m pytest tests/python/test_capacity.py -q"),
    16: ("scripts/verify.sh", "bash scripts/verify.sh --solo-192"),
    17: ("scripts/verify.sh", "bash scripts/verify.sh --solo-193"),
    18: ("examples/capacidad-v103-fase2.json", "python scripts/compute-capacity.py --json"),
    19: (
        "examples/auditoria-instrumentos-v103.json",
        "python scripts/auditoria-instrumentos-v103.py",
    ),
    20: ("examples/recablea-calibracion-v103.json", "python scripts/recablea-calibracion-v103.py"),
    21: ("scripts/compute-capacity.py", "grep -n 'calibracion' -A6 scripts/compute-capacity.py"),
    22: ("scripts/verify.sh", "bash scripts/verify.sh --solo-194"),
    23: (
        "docs/operations/instrumento-retirado-v103.md",
        "ls docs/operations/instrumento-retirado-v103.md",
    ),
    24: (
        "docs/adr/0266-a-figure-is-charged-with-the-current-instrument-or-not-charged.md",
        "ls docs/adr/0266-*",
    ),
    25: (
        "scripts/compute-capacity.py",
        "python -m pytest tests/python/test_capacity.py -k nodos -q",
    ),
    26: ("scripts/compute-capacity.py", "python scripts/compute-capacity.py --json"),
    27: (
        "tests/python/test_capacity.py",
        "python -m pytest tests/python/test_capacity.py -k maquina -q",
    ),
    28: ("scripts/verify.sh", "bash scripts/verify.sh --solo-195"),
    29: ("docs/operations/maquinas-v103.md", "ls docs/operations/maquinas-v103.md"),
    30: (
        ".github/copilot-instructions.md",
        "grep -nE '4\\.3\\.|70,44|R211' .github/copilot-instructions.md",
    ),
    31: ("scripts/verify.sh", "bash scripts/verify.sh --solo-196"),
    32: ("scripts/verify.sh", "bash scripts/verify.sh --solo-196"),
    33: (
        ".github/copilot-instructions.md",
        "python scripts/check-rules.py --solo-documento-del-agente",
    ),
    34: ("examples/metrics.json", "python scripts/check_metrics.py"),
    35: ("docs/verify.md", "grep -c '^| *[0-9]' docs/verify.md"),
    36: ("docs/operations/cadencia-v103.md", "ls docs/operations/cadencia-v103.md"),
    37: ("scripts/verify.sh", "bash scripts/verify.sh --solo-197"),
    38: (
        "docs/operations/artefactos-superados-v103.md",
        "ls docs/operations/artefactos-superados-v103.md",
    ),
    39: ("scripts/estado-ronda.py", "python scripts/estado-ronda.py --ronda 103 --json"),
    40: (
        "docs/operations/scripts-sin-lector-v103.md",
        "ls docs/operations/scripts-sin-lector-v103.md",
    ),
    41: ("docs/operations/reparto-v103.md", "ls docs/operations/reparto-v103.md"),
    42: ("docs/operations/confianza-v103.md", "ls docs/operations/confianza-v103.md"),
    43: ("examples/confianza-v103.json", "python scripts/sonda-confianza-v103.py"),
    44: ("docs/operations/confianza-v103.md", "ls docs/operations/confianza-v103.md"),
    45: ("docs/operations/confianza-v103.md", "ls docs/operations/confianza-v103.md"),
    46: ("examples/confianza-v103.json", "python scripts/sonda-confianza-v103.py --valida"),
    47: ("examples/presupuesto-v103.json", "python scripts/check-rules.py --solo-presupuesto"),
    48: ("examples/metrics.json", "python scripts/check_metrics.py"),
    49: ("examples/alcance-idioma-v99.json", "python scripts/alcance-idioma-v99.py --mide"),
    50: ("docs/operations/cierre-v103.md", "git ls-remote origin refs/heads/main"),
    # The ADR number moved while the round ran: 0268 is the machine rule, and the release decision
    # was written as 0272. A ledger that keeps pointing at the number it guessed at phase 0 declares
    # an artifact the tree never produced, and R129 reads the disk, not the intention.
    51: (
        "docs/adr/0272-release-decision-v103-a-patch-because-the-capacity-went-down-0-01.md",
        "git describe --tags",
    ),
    52: ("docs/operations/cierre-v103.md", "ls docs/operations/cierre-v103.md"),
}

PRESUPUESTO_DECLARADO = 40

#: Estimated hours per phase, from the prompt's timeline (sums to 52 h).
EST_H: dict[int, float] = {0: 5, 1: 6, 2: 6, 3: 6, 4: 4, 5: 8, 6: 6, 7: 5, 8: 6}

#: The artifact that proves each phase when it closes (R129).
ARTEFACTO_DE_FASE: dict[int, str] = {
    0: "docs/operations/apertura-v103.md",
    1: "docs/operations/reloj-de-la-formula-v103.md",
    2: "examples/eje-capacidad-v103.json",
    3: "docs/operations/instrumento-retirado-v103.md",
    4: "docs/operations/maquinas-v103.md",
    5: ".github/copilot-instructions.md",
    6: "docs/operations/reparto-v103.md",
    7: "examples/confianza-v103.json",
    8: "docs/operations/cierre-v103.md",
}


def construir() -> dict:
    """Build the ledger dict from the phase and ticket tables."""
    tickets = []
    fases = []
    for fase_id, titulo, primero, ultimo in FASES:
        ids = [f"T{n}" for n in range(primero, ultimo + 1)]
        fases.append(
            {
                "id": fase_id,
                "titulo": titulo,
                "tickets": ids,
                "estado": "abierto",
                "est_h": float(EST_H[fase_id]),
                "real_h": 0.0,
            }
        )
        for n in range(primero, ultimo + 1):
            artefacto, comando = TICKETS[n]
            tickets.append(
                {
                    "id": f"T{n}",
                    "fase": fase_id,
                    "estado": "no_iniciado",
                    "artefacto": artefacto,
                    "comando": comando,
                }
            )
    return {
        "ronda": 103,
        "base": "v4.3.20",
        "disparo": (
            "no figure is charged by omission or with a retired instrument, and the round the "
            "formula believes it lives in is the one the tree publishes"
        ),
        "tickets_declarados": len(tickets),
        "fases_declaradas": len(fases),
        "presupuesto_declarado": PRESUPUESTO_DECLARADO,
        "siguiente_fase": 0,
        "cerrada": False,
        "nota_de_generaciones": (
            "40 declared, all in T43 (the confianza probe): 2 cells x 20 tasks. The rest of the "
            "round is instrumentation and buys 0 generations (R138). Any block returned needs "
            "`devuelta_por`; without it the row is pending and counts toward the 500 ceiling (R124)."
        ),
        "fases": fases,
        "tickets": tickets,
    }


def comprobar(datos: dict) -> list[str]:
    """The invariants that make the ledger trustworthy, as a list of problems."""
    problemas = []
    declarados = datos.get("tickets_declarados")
    reales = len(datos.get("tickets") or [])
    if declarados != reales:
        problemas.append(f"tickets_declarados {declarados} != {reales} rows")
    suma_fases = sum(len(f.get("tickets") or []) for f in datos.get("fases") or [])
    if suma_fases != reales:
        problemas.append(f"phases sum {suma_fases} != {reales} rows")
    ids = [t.get("id") for t in datos.get("tickets") or []]
    if len(set(ids)) != len(ids):
        problemas.append("duplicate ticket ids")
    sin_artefacto = [t["id"] for t in datos.get("tickets") or [] if not t.get("artefacto")]
    if sin_artefacto:
        problemas.append(f"tickets without artefacto: {sin_artefacto}")
    sin_comando = [t["id"] for t in datos.get("tickets") or [] if not t.get("comando")]
    if sin_comando:
        problemas.append(f"tickets without comando: {sin_comando}")
    return problemas


def _completar(datos: dict) -> None:
    """Backfill `est_h` and `real_h` on every phase, so R129 finds them present.

    Older commits of this ledger were written before those fields existed. Filling them from the
    prompt's timeline is not inventing a figure: `est_h` is the declared estimate and `real_h` is
    left at 0.0 for a phase that has not been measured yet.
    """
    for fase in datos.get("fases") or []:
        fase.setdefault("est_h", float(EST_H.get(fase.get("id"), 0)))
        fase.setdefault("real_h", 0.0)


def actualizar(datos: dict, fase_id: int, sha: str, real_h: float | None = None) -> None:
    """Close every ticket of a phase, stamp the phase with its sha, and advance the pointer."""
    for ticket in datos["tickets"]:
        if ticket.get("fase") == fase_id:
            ticket["estado"] = "cerrado"
    for fase in datos["fases"]:
        if fase.get("id") == fase_id:
            fase["estado"] = "cerrado"
            fase["sha"] = sha
            fase["artefacto"] = ARTEFACTO_DE_FASE[fase_id]
            fase["verificado_con"] = "bash scripts/preflight.sh"
            if real_h is not None:
                fase["real_h"] = real_h
    abiertas = [f["id"] for f in datos["fases"] if f.get("estado") != "cerrado"]
    datos["siguiente_fase"] = abiertas[0] if abiertas else None
    datos["cerrada"] = not abiertas


def _arg(args: list[str], nombre: str) -> str | None:
    """The value that follows a flag, or None when the flag is absent."""
    if nombre not in args:
        return None
    pos = args.index(nombre)
    return args[pos + 1] if pos + 1 < len(args) else None


def main() -> int:
    """Entry point: `--escribe`, `--cierra-fase N [--sha X]`, or `--check` (default)."""
    args = sys.argv[1:]
    datos = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.is_file() else construir()
    _completar(datos)
    escribe = "--escribe" in args or "--cierra-fase" in args
    if datos.get("cerrada") is True and escribe:
        print(f"x {LEDGER} esta cerrada: no se sobrescribe")
        return 1
    fase_txt = _arg(args, "--cierra-fase")
    if fase_txt is not None:
        real_txt = _arg(args, "--real-h")
        actualizar(
            datos,
            int(fase_txt),
            _arg(args, "--sha") or "",
            None if real_txt is None else float(real_txt),
        )
    problemas = comprobar(datos)
    if problemas:
        print("x " + "; ".join(problemas))
        return 1
    if escribe:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        cerrados = sum(1 for t in datos["tickets"] if t.get("estado") == "cerrado")
        print(f"escrito {LEDGER} · {cerrados}/{len(datos['tickets'])} tickets cerrados")
        return 0
    print(
        f"OK · {len(datos['tickets'])} tickets · {len(datos['fases'])} fases · "
        f"presupuesto {datos['presupuesto_declarado']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
