#!/usr/bin/env python3
"""Dice en que fase y en que ticket esta la ronda, y cual es el comando literal siguiente (R129).

# Por que existe

La ronda 88 se corto al cerrar la fase 1 y hubo que relanzar el prompt: el estado vivia en el
contexto del agente y **el arbol no dice que falta**. Un agente nuevo tiene 656 documentos, 150 ADR
y 151 tickets; sin un comando que responda «vas por aqui», la unica forma de saberlo es leerlo todo.

# Que imprime

    RONDA 89 · SIGUIENTE FASE: 2 · tickets T22-T40
    base v4.3.6 (67ba233) · progreso 21/74 · commits 1/6
    fases cerradas: 0 (12 tk) · 1 (9 tk)
    artefactos que faltan en esta fase:
      - python/hecate/runtime/verificador.py
    siguiente comando: bash scripts/preflight.sh

# Lo que NO hace

No escribe. No cierra fases. No decide. Es de solo lectura, para que se pueda ejecutar al empezar
sin miedo a dejar el arbol sucio (R122 exige arbol limpio para la puerta).

Uso:
    python scripts/estado-ronda.py
    python scripts/estado-ronda.py --json
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def ledger_de_la_ronda() -> Path:
    """El libro de obra de la ronda **mas alta que exista**, no el de una ronda escrita a mano.

    # El defecto que esto cierra

    Hasta la ronda 91 esta constante era `rounds/v90/ledger.json`. Al empezar la ronda 91 el
    script seguia leyendo el libro de la 90 y contestaba `RONDA 90 · RONDA COMPLETA`, es decir
    mandaba a escribir el cierre de una ronda ya cerrada. Es el mismo defecto que el cuarto numero
    de la puerta: una cifra que se escribe una vez y deja de seguir al arbol. Se deriva del disco y
    se puede forzar con `--ronda N` o con `HECATE_LEDGER=<ruta>` (lo ultimo existe para poder
    ensayar un ledger sin tocarlo).
    """
    forzado = os.environ.get("HECATE_LEDGER", "").strip()
    if forzado:
        return Path(forzado)
    for i, arg in enumerate(sys.argv[1:]):
        if arg == "--ronda" and i + 2 <= len(sys.argv[1:]):
            return RAIZ / "rounds" / f"v{sys.argv[2 + i]}" / "ledger.json"
        if arg.startswith("--ronda="):
            return RAIZ / "rounds" / f"v{arg.split('=', 1)[1]}" / "ledger.json"
    candidatos = [
        (int(p.parent.name[1:]), p)
        for p in (RAIZ / "rounds").glob("v*/ledger.json")
        if p.parent.name[1:].isdigit()
    ]
    if not candidatos:
        raise SystemExit("no hay ningun rounds/v<N>/ledger.json: la ronda no ha empezado")
    return max(candidatos)[1]


def cargar() -> dict:
    """El ledger, o un error legible si no existe o no es JSON."""
    ledger = ledger_de_la_ronda()
    if not ledger.is_file():
        raise SystemExit(f"falta {ledger}: la ronda no ha empezado")
    try:
        return json.loads(ledger.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{ledger} no es JSON valido: {exc}") from exc


def pendientes(fase: dict) -> list[str]:
    """Artefactos de la fase que **no existen en disco**: es lo que hay que escribir.

    Se comprueba el disco y no el `estado` del ledger a proposito. Un ledger que dice `cerrado` con
    un artefacto que falta es peor que no tener ledger: miente con formato de dato.
    """
    datos = cargar()
    faltan: list[str] = []
    for ticket in datos.get("tickets") or []:
        if ticket.get("fase") != fase.get("id"):
            continue
        if ticket.get("estado") == "cerrado":
            continue
        artefacto = str(ticket.get("artefacto") or "").strip()
        if artefacto and not (RAIZ / artefacto).exists() and artefacto not in faltan:
            faltan.append(artefacto)
    return faltan


def siguiente_ticket(fase: dict) -> dict | None:
    """El primer ticket **no cerrado** de la fase, entero (id, artefacto y comando).

    # El defecto que esto cierra, encontrado ejecutando el propio script

    La primera version imprimia `fase["tickets"][0]`, es decir el primero de la lista, aunque
    estuviera cerrado. Con T1–T11 cerrados decia «siguiente ticket: T1», que manda a repetir once
    tickets de trabajo ya hecho. Es exactamente la cifra que R130 mide (`tickets_reabiertos`), y la
    estaba fabricando el propio libro de obra.

    Devuelve el ticket y no el id porque el comando literal viaja con el: R129 pide «cual es el
    comando siguiente», y un `bash scripts/preflight.sh` generico no reanuda nada. El comando se
    imprime **si el libro lo trae**; si no lo trae se dice, en vez de inventarlo.
    """
    datos = cargar()
    for ticket in datos.get("tickets") or []:
        if ticket.get("fase") == fase.get("id") and ticket.get("estado") != "cerrado":
            return ticket
    return None


def main() -> int:
    datos = cargar()
    fases = datos.get("fases") or []
    tickets = datos.get("tickets") or []
    cerradas = [f for f in fases if f.get("estado") == "cerrado"]
    abiertas = [f for f in fases if f.get("estado") != "cerrado"]
    siguiente = abiertas[0] if abiertas else None
    con_sha = [f for f in cerradas if str(f.get("sha") or "").strip()]
    progreso = sum(1 for t in tickets if t.get("estado") == "cerrado")

    if "--json" in sys.argv[1:]:
        print(
            json.dumps(
                {
                    "ronda": datos.get("ronda"),
                    "base": datos.get("base"),
                    "siguiente_fase": None if siguiente is None else siguiente.get("id"),
                    "progreso": f"{progreso}/{len(tickets)}",
                    "commits": f"{len(con_sha)}/{len(fases)}",
                    "fases_cerradas": [f.get("id") for f in cerradas],
                    "artefactos_que_faltan": [] if siguiente is None else pendientes(siguiente),
                },
                ensure_ascii=False,
                indent=1,
            )
        )
        return 0

    if siguiente is None:
        print(f"RONDA {datos.get('ronda')} · RONDA COMPLETA · {progreso}/{len(tickets)} tickets")
        print(f"base {datos.get('base')} · commits {len(con_sha)}/{len(fases)}")
        print("siguiente comando: python scripts/check-constancia.py")
        return 0

    ids = siguiente.get("tickets") or []
    rango = f"{ids[0]}-{ids[-1]}" if ids else "(sin tickets)"
    print(f"RONDA {datos.get('ronda')} · SIGUIENTE FASE: {siguiente.get('id')} · tickets {rango}")
    print(
        f"base {datos.get('base')} · progreso {progreso}/{len(tickets)} · "
        f"commits {len(con_sha)}/{len(fases)}"
    )
    if cerradas:
        detalle = " · ".join(f"{f.get('id')} ({len(f.get('tickets') or [])} tk)" for f in cerradas)
        print(f"fases cerradas: {detalle}")
    else:
        print("fases cerradas: ninguna")

    faltan = pendientes(siguiente)
    if faltan:
        print("artefactos que faltan en esta fase:")
        for artefacto in faltan:
            print(f"  - {artefacto}")
    else:
        print("artefactos de la fase: todos en disco")

    primero = siguiente_ticket(siguiente)
    print(f"fase: {siguiente.get('titulo')}")
    if primero is None:
        print("siguiente ticket: ninguno (todos cerrados)")
        print("siguiente comando: bash scripts/preflight.sh")
        return 0
    print(f"siguiente ticket: {primero.get('id')} · {primero.get('titulo') or '(sin titulo)'}")
    if primero.get("artefacto"):
        print(f"artefacto del ticket: {primero['artefacto']}")
    comando = str(primero.get("comando") or "").strip()
    if comando:
        print(f"siguiente comando: {comando}")
    else:
        print("siguiente comando: (el libro no declara comando literal para este ticket)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
