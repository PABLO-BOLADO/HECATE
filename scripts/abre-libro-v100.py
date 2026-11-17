#!/usr/bin/env python
"""Abre rounds/v100/ledger.json: 88 tickets in three phases, and nothing else touched.

# Why a generator and not a hand-written file

The ledger of round 99 closed with `cerrada: true`. Round 100 opens next to it and does
not rewrite
it** (R123). The three phases, the counts and the hours are written here once and the ledger is
derived from them, so a count that does not add up cannot be typed by accident.

# The three phases

    30 + 28 + 30 = 88 tickets   ·   30,0 + 24,0 + 8,0 = 62,0 h
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "rounds" / "v100" / "ledger.json"

#: The three phases: titles, hours and the tickets with their artefact and command.
FASES = {
    1: {
        "titulo": "Phase 1 · The language of the repository, changed in batches",
        "est_h": 30.0,
        "artefacto": "docs/operations/fase-1-closures-v100.md",
        "generaciones": 0,
        "tickets": [
            (
                "T1",
                "the thirteen figures, reproduced one by one",
                "python scripts/check-metrics.py",
                1.0,
            ),
            (
                "T2",
                "the disagreement between the prompt and the tree, before a line",
                "bash scripts/preflight.sh",
                1.0,
            ),
            (
                "T3",
                "the seven predictions, sealed",
                "python scripts/predicciones-v100.py --verifica",
                0.5,
            ),
            (
                "T4",
                "the round-100 book, round 99 untouched",
                "python scripts/estado-ronda.py --ronda 100",
                1.0,
            ),
            (
                "T5",
                "the two denominators of the census and their change of sign",
                "python scripts/idioma-v99.py --censo",
                1.0,
            ),
            (
                "T6",
                "the language baseline sealed, and a new document made red",
                "python scripts/idioma-v100.py --sella",
                2.0,
            ),
            (
                "T7",
                "the seven batches, with their size declared and the band",
                "python scripts/lote-v100.py --declara todos",
                1.0,
            ),
            (
                "T8",
                "lote1 · README.md and its Rule in the same commit",
                "python scripts/check_metrics.py",
                2.0,
            ),
            ("T9", "lote1 · STATUS.md and its Rule", "python scripts/check_metrics.py", 2.0),
            ("T10", "lote1 · docs/targets.md and its Rule", "python scripts/check_metrics.py", 1.5),
            ("T11", "lote1 · docs/roadmap.md and its Rule", "python scripts/check_metrics.py", 1.5),
            (
                "T12",
                "lote1 closed: words and documents that crossed",
                "python scripts/lote-v100.py --verifica lote1",
                0.5,
            ),
            (
                "T13",
                "lote2 · the ADR census by family, with each ratio",
                "python scripts/idioma-v100.py --censo --ruta docs/adr",
                1.0,
            ),
            (
                "T14",
                "lote2 · ADRs 0001 to 0060",
                "python scripts/lote-v100.py --verifica lote2a",
                2.0,
            ),
            (
                "T15",
                "lote2 · ADRs 0061 to 0120",
                "python scripts/lote-v100.py --verifica lote2b",
                2.0,
            ),
            (
                "T16",
                "lote2 · ADRs 0121 to 0180",
                "python scripts/lote-v100.py --verifica lote2c",
                2.0,
            ),
            (
                "T17",
                "lote2 · ADRs 0181 to 0238",
                "python scripts/lote-v100.py --verifica lote2d",
                2.0,
            ),
            (
                "T18",
                "lote2 closed, the index intact",
                "python scripts/check-rules.py --solo-indice-adr",
                0.5,
            ),
            (
                "T19",
                "lote3 · the census of docs/operations",
                "python scripts/idioma-v100.py --censo --ruta docs/operations",
                1.0,
            ),
            (
                "T20",
                "lote3 · the phase records of rounds 86 to 93",
                "python scripts/lote-v100.py --verifica lote3a",
                1.0,
            ),
            (
                "T21",
                "lote3 · the phase records of rounds 94 to 99",
                "python scripts/lote-v100.py --verifica lote3b",
                1.0,
            ),
            (
                "T22",
                "lote3 · real-progress.md, the gate literal intact",
                "python scripts/check_metrics.py",
                1.0,
            ),
            (
                "T23",
                "lote3 · traspaso, ticket-audit and the board",
                "python scripts/audit-tickets.py",
                1.0,
            ),
            (
                "T24",
                "lote4 · the census of the six technical folders",
                "python scripts/idioma-v100.py --censo --ruta docs/benchmarks",
                1.0,
            ),
            (
                "T25",
                "lote4 · benchmarks and architecture",
                "python scripts/lote-v100.py --verifica lote4a",
                1.0,
            ),
            (
                "T26",
                "lote4 · performance, research, deep-research, data-architecture",
                "python scripts/lote-v100.py --verifica lote4b",
                1.0,
            ),
            (
                "T27",
                "lote5 · the top-level docs and the root",
                "python scripts/lote-v100.py --verifica lote5",
                1.0,
            ),
            ("T28", "lote6 · Rust and Python comments and docstrings", "cargo fmt --check", 1.0),
            (
                "T29",
                "lote7 · the operator messages and the push order corrected",
                "bash scripts/preflight.sh",
                1.5,
            ),
            (
                "T30",
                "the census after the last .md, and the debt with its price",
                "python scripts/idioma-v100.py --censo",
                0.5,
            ),
        ],
    },
    2: {
        "titulo": "Phase 2 · The deep and complete audit",
        "est_h": 24.0,
        "artefacto": "docs/operations/auditoria-v100.md",
        "generaciones": 0,
        "tickets": [
            (
                "T31",
                "the method: five censuses, each with its command",
                "python scripts/auditoria-v100.py --metodo",
                0.5,
            ),
            (
                "T32",
                "census 1 · the 25 items, one per row, with its margin",
                "python scripts/auditoria-v100.py --items",
                1.5,
            ),
            (
                "T33",
                "the class of every zero, R190 in its first use",
                "python scripts/auditoria-v100.py --ceros",
                1.0,
            ),
            (
                "T34",
                "the 1,9993 unclassified, named: versatilidad",
                "python scripts/auditoria-v100.py --sin-clasificar",
                1.0,
            ),
            (
                "T35",
                "census 2 · written and not wired",
                "python scripts/auditoria-v100.py --huerfanos",
                2.0,
            ),
            ("T36", "the verdict of every orphan", "python scripts/check-fase.py 2", 0.5),
            (
                "T37",
                "census 2b · the artefacts the formula does not read",
                "python scripts/auditoria-v100.py --artefactos",
                1.0,
            ),
            (
                "T38",
                "census 3 · the tests that do not test",
                "python scripts/auditoria-v100.py --pruebas",
                2.0,
            ),
            (
                "T39",
                "census 3b · step 4 of the gate, 35 of the 65 minutes",
                "python scripts/corridas-puerta-v100.py --paso 4",
                1.0,
            ),
            (
                "T40",
                "census 4 · the documents that contradict the tree",
                "python scripts/auditoria-v100.py --contradicciones",
                2.0,
            ),
            (
                "T41",
                "census 4b · duplicated figures and their survivor",
                "python scripts/check-rules.py --solo-cifra-unica",
                1.0,
            ),
            (
                "T42",
                "census 5 · the hardware debt",
                "python scripts/auditoria-v100.py --hardware",
                1.0,
            ),
            (
                "T43",
                "the contract debt, with its price",
                "python scripts/auditoria-v100.py --contrato",
                1.0,
            ),
            (
                "T44",
                "the gate debt: steps that check nothing, duplicated flags",
                "grep -oE 'regla_con_hueco +[a-z0-9-]+' scripts/verify.sh",
                1.0,
            ),
            (
                "T45",
                "the map of the request path, with its milliseconds",
                "python scripts/auditoria-v100.py --camino",
                1.5,
            ),
            (
                "T46",
                "where the time goes now: the new bottleneck, measured",
                "python scripts/arnes-v100.py --mide",
                2.0,
            ),
            (
                "T47",
                "utilisation beside time: R191 in its first use",
                "python scripts/arnes-v100.py --utilizacion",
                1.0,
            ),
            (
                "T48",
                "the inventory of unused silicon",
                "python scripts/laboratorio-v100.py --inventario",
                1.0,
            ),
            (
                "T49",
                "the three possible backends, with their price",
                "python scripts/laboratorio-v100.py --inventario",
                0.5,
            ),
            (
                "T50",
                "the prioritised debt ledger, order written first",
                "python scripts/deuda-v100.py --ledger",
                1.0,
            ),
            (
                "T51",
                "the ten debts this round actually closes",
                "python scripts/deuda-v100.py --cierra",
                0.5,
            ),
            (
                "T52",
                "the debts that remain, with date and criterion",
                "python scripts/deuda-v100.py --queda",
                0.5,
            ),
            ("T53", "ADR · the audit and its method", "python scripts/check-fase.py 2", 0.5),
            (
                "T54",
                "the R190 check, made red",
                "python scripts/check-rules.py --solo-clase-del-cero",
                0.5,
            ),
            (
                "T55",
                "the R193 check, made red",
                "python scripts/check-rules.py --solo-huerfanos",
                0.5,
            ),
            (
                "T56",
                "the single document of the debt",
                "python scripts/auditoria-v100.py --publica",
                1.0,
            ),
            (
                "T57",
                "the audit against the objective",
                "python scripts/deuda-v100.py --objetivo",
                0.5,
            ),
            ("T58", "the verdict of the audit", "python scripts/check-fase.py 2", 0.5),
        ],
    },
    3: {
        "titulo": "Phase 3 · The four-silicon lab, the optimisation and the plan",
        "est_h": 8.0,
        "artefacto": "docs/operations/fase-3-closures-v100.md",
        "generaciones": 1040,
        "tickets": [
            (
                "T59",
                "the lab contract, declared before powering anything",
                "python scripts/laboratorio-v100.py --declara",
                0.5,
            ),
            (
                "T60",
                "the device budget, applied by code and not only measured",
                "cargo test -p mesh_orchestrator host_guard",
                1.0,
            ),
            (
                "T61",
                "the 1040 generations: budget executed or returned",
                "python scripts/check-presupuesto-v100.py",
                0.5,
            ),
            (
                "T62",
                "one process, two silicons: the layer split, in a ladder",
                "python scripts/laboratorio-v100.py --capas",
                0.5,
            ),
            (
                "T63",
                "two processes at once: one CUDA and one CPU",
                "python scripts/laboratorio-v100.py --dos-procesos",
                0.5,
            ),
            (
                "T64",
                "concurrency on the card: 1, 2, 4 and 8 requests",
                "python scripts/laboratorio-v100.py --concurrencia",
                0.5,
            ),
            (
                "T65",
                "the card's ceiling: how many cells fit in 4613 MiB",
                "python scripts/laboratorio-v100.py --caben",
                0.5,
            ),
            (
                "T66",
                "three cells of different size, at once, with the aggregate",
                "python scripts/laboratorio-v100.py --tres-celulas",
                0.5,
            ),
            (
                "T67",
                "the Intel Arc Pro 140T iGPU: build a backend and measure it, or declare it",
                "cmake -B build-sycl -DGGML_SYCL=ON",
                1.0,
            ),
            (
                "T68",
                "the Intel AI Boost NPU: OpenVINO, and its TOPS or Absent",
                'python -c "import openvino"',
                0.5,
            ),
            (
                "T69",
                "tokenisation and detraction out of the hot path",
                "python scripts/arnes-v100.py --optimiza",
                0.3,
            ),
            (
                "T70",
                "the cached prefix: the same system instruction in the 140 tasks",
                "python scripts/arnes-v100.py --prefijo",
                0.3,
            ),
            (
                "T71",
                "the new bottleneck, named with its table and its owner",
                "python scripts/arnes-v100.py --cuello",
                0.3,
            ),
            (
                "T72",
                "tokens_por_tarea: the efficiency item with 1,8590 of margin",
                "python scripts/eficiencia-v100.py --tokens",
                0.2,
            ),
            (
                "T73",
                "ttft_p50 and streaming_first: 0,5884 between the two",
                "python scripts/eficiencia-v100.py --ttft",
                0.2,
            ),
            (
                "T74",
                "versatilidad: the second specialist, and 2 of 2 or nothing",
                "python scripts/versatilidad-v100.py --mide",
                0.3,
            ),
            (
                "T75",
                "the compound bank: why 0,004 and what would move it",
                "python scripts/eficiencia-v100.py --compuesto",
                0.2,
            ),
            (
                "T76",
                "the confidence contract, written and NOT started",
                "python scripts/contrato-confianza-v100.py --escribe",
                0.3,
            ),
            (
                "T77",
                "the gate: one run per push, measured",
                "python scripts/corridas-puerta-v100.py",
                0.2,
            ),
            (
                "T78",
                "HECATE_JOBS: same set of ids and same verdicts",
                "HECATE_JOBS=8 bash scripts/verify.sh",
                0.2,
            ),
            (
                "T79",
                "cargo nextest: 2-3x and isolation per test",
                "cargo nextest run --workspace",
                0.2,
            ),
            (
                "T80",
                "the gate in tiers: fast preflight and full gate",
                "bash scripts/preflight.sh",
                0.2,
            ),
            (
                "T81",
                "the comprehensive plan: twelve debts with margin, cost, risk, date",
                "python scripts/plan-v100.py --escribe",
                0.3,
            ),
            (
                "T82",
                "the Jetson plan: what is done on day one, with date and criterion",
                "python scripts/plan-v100.py --jetson",
                0.3,
            ),
            (
                "T83",
                "capacity at closing, and the split of what was missing",
                "python scripts/compute-capacity.py --json",
                0.2,
            ),
            (
                "T84",
                "the seven predictions, one per row, read from their artefact",
                "python scripts/check-fase.py 3",
                0.2,
            ),
            (
                "T85",
                "docs/verify.md with the 170 steps and the four numbers",
                "python scripts/check_metrics.py",
                0.2,
            ),
            ("T86", "the counter and the release", "python scripts/prompt-final-v100.py", 0.2),
            (
                "T87",
                "the handover, with owner, date and criterion",
                "python scripts/audit-tickets.py",
                0.2,
            ),
            (
                "T88",
                "the R191 and R192 checks, made red, and the close",
                "python scripts/check-rules.py --solo-recurso-ocioso",
                0.2,
            ),
        ],
    },
}


def main() -> int:
    """Write the round-100 ledger with 88 tickets in three phases."""
    fases = []
    tickets = []
    for numero, plan in FASES.items():
        identificadores = [t[0] for t in plan["tickets"]]
        fases.append(
            {
                "id": numero,
                "titulo": plan["titulo"],
                "tickets": identificadores,
                "estado": "abierto",
                "artefacto": plan["artefacto"],
                "verificado_con": f"python scripts/check-fase.py {numero}",
                "est_h": plan["est_h"],
                "real_h": None,
                "generaciones": plan["generaciones"],
                "sha": None,
            }
        )
        for identificador, titulo, comando, horas in plan["tickets"]:
            tickets.append(
                {
                    "id": identificador,
                    "fase": numero,
                    "titulo": titulo,
                    "estado": "abierto",
                    "artefacto": plan["artefacto"],
                    "comando": comando,
                    "estimado_h": horas,
                    "motivo_del_cierre": None,
                }
            )

    total = sum(len(p["tickets"]) for p in FASES.values())
    horas = sum(float(p["est_h"]) for p in FASES.values())
    artefacto = {
        "_about": (
            "El libro de la ronda 100: tres fases, 88 tickets, y la deuda de idioma, la "
            "auditoria y "
            "el laboratorio de cuatro silicios. `rounds/v99/ledger.json` no se reescribe (R123)"
        ),
        "_generated_by": "python scripts/abre-libro-v100.py",
        "ronda": 100,
        "base": "v4.3.17",
        "disparo": (
            "que el repositorio hable un solo idioma, que la deuda quede contada con su cifra "
            "en una "
            "tabla, y que el laboratorio de cuatro silicios nombre y ataque el cuello nuevo"
        ),
        "fases_declaradas": len(FASES),
        "tickets_declarados": total,
        "est_h_suma_de_las_cabeceras": horas,
        "reparto_declarado_en_el_prompt": "30 + 28 + 30 = 88",
        "reparto_contado_en_el_libro": " + ".join(str(len(p["tickets"])) for p in FASES.values())
        + f" = {total}",
        "presupuesto_declarado": 1040,
        "generaciones_por_fase": {str(n): p["generaciones"] for n, p in FASES.items()},
        "generaciones_retiradas": 0,
        "margen_declarado": 0.48,
        "siguiente_fase": 1,
        "cerrada": False,
        "real_h_medido_en_git": 0.0,
        "nota_de_estados": (
            "un ticket cierra `cerrado`, `falsado` con su tabla, o `propuesta_con_ADR` con sus "
            "cinco "
            "campos (R51). En esta ronda la FASE 1 cierra tickets que NO mueven capacidad, y lo "
            "declara (R11)"
        ),
        "nota_de_generaciones": (
            "las 1040 son todas de la FASE 3; la traduccion y la auditoria no generan (R138) y su "
            "cero se declara"
        ),
        "nota_de_horas": (
            "las horas de las cabeceras son estimaciones: 30 + 24 + 8 = 62,0 h. Las reales se "
            "derivan del reloj de git al cerrar cada fase"
        ),
        "nota_de_libro_partido": (
            "el libro de la 99 cerro con `cerrada: true`; este abre al lado y no lo toca (R123)"
        ),
        "fases": fases,
        "tickets": tickets,
    }
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(
        json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"  escrito {DESTINO.relative_to(RAIZ)}")
    print(
        f"  {len(fases)} fases · {total} tickets · {horas} h · "
        f"{artefacto['presupuesto_declarado']} generaciones"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
