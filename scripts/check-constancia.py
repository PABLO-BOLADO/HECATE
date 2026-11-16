#!/usr/bin/env python3
"""Comprueba que el libro de obra no miente: artefactos en disco, verificador y orden (R129, R131).

# Por que existe

`estado-ronda.py` dice donde esta uno; este dice si lo que el ledger afirma es verdad. Son dos
trabajos distintos y hacerlos en el mismo script obligaria a elegir entre informar y bloquear.

# Que comprueba, en este orden

| comprobacion | que exige |
| --- | --- |
| artefacto | fase `cerrado` con `artefacto` **existente en disco**; ticket cerrado, idem |
| verificacion | fase `cerrado` con `verificado_con` no vacio |
| horas | `real_h` no coincide con `est_h` en **todas** las fases |
| orden | monotono: ninguna fase `cerrado` despues de una abierta |
| estados | ningun ticket con un estado de la lista `ESTADOS_PROHIBIDOS` |
| siguiente | `siguiente_fase` es la primera no cerrada, no la que el agente prefiera |
| techo | `tickets_declarados` == suma de las fases == longitud de la lista (R132) |

# Los cinco estados prohibidos

Ninguno se puede comprobar, y un estado que no se puede comprobar no es un estado: es una forma de
no cerrar con apariencia de trabajo. Su equivalente legal es `propuesta_con_adr` con sus cinco
campos, que si se puede leer.

Uso:
    python scripts/check-constancia.py
    python scripts/check-constancia.py --orden
    python scripts/check-constancia.py --json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _ledger_de_la_ronda() -> Path:
    """El libro de la ronda **mas alta**, no el de una ronda escrita a mano.

    # El defecto que esto cierra (ronda 91)

    Aqui decia `rounds/v90/ledger.json`, y al empezar la ronda 91 el script contestaba
    «constancia en verde: 8 fases, 78 tickets, cerradas [0..7], siguiente None» sobre el libro de la
    ronda **anterior**: daba verde sin haber mirado el libro en curso. Es el mismo defecto que
    `estado-ronda.py` y que el cuarto numero de la puerta —una ronda escrita a mano que deja de
    seguir al arbol—, y por eso se deriva en los tres sitios.
    """
    candidatos = [
        (int(p.parent.name[1:]), p)
        for p in (RAIZ / "rounds").glob("v*/ledger.json")
        if p.parent.name[1:].isdigit()
    ]
    if not candidatos:
        raise SystemExit("no hay ningun rounds/v<N>/ledger.json: la ronda no ha empezado")
    return max(candidatos)[1]


LEDGER = _ledger_de_la_ronda()

#: Los cinco estados que R131 prohibe. En mayusculas a proposito: `check-rules.py` los busca asi en
#: este fichero para comprobar que la lista no se ha vaciado sin decirlo.
ESTADOS_PROHIBIDOS = (
    "EN_PROGRESO",
    "PENDIENTE",
    "CASI_HECHO",
    "PARCIAL",
    "BLOQUEADO_SIN_ADR",
)


def _existe(relativa: str) -> bool:
    """El artefacto existe **en disco**. La comprobacion es del disco, no del JSON."""
    return bool(relativa) and (RAIZ / relativa).exists()


def _problemas_de_fases(fases: list[dict]) -> list[str]:
    """Artefacto, verificador, sha y horas de cada fase cerrada.

    La **ultima** fase cerrada puede no tener `sha`: su commit se acaba de crear y el sha se escribe
    despues del push (R129 obligacion 5). Las anteriores no tienen esa excusa.
    """
    ultima = next((f.get("id") for f in reversed(fases) if f.get("estado") == "cerrado"), None)
    problemas: list[str] = []
    for fase in fases:
        if fase.get("estado") != "cerrado":
            continue
        ident = f"fase {fase.get('id')}"
        if not str(fase.get("artefacto") or "").strip():
            problemas.append(f"{ident}: cerrada sin `artefacto`")
        elif not _existe(str(fase["artefacto"])):
            problemas.append(f"{ident}: el artefacto `{fase['artefacto']}` no existe en disco")
        if not str(fase.get("verificado_con") or "").strip():
            problemas.append(f"{ident}: cerrada sin `verificado_con`")
        if fase.get("id") != ultima and not str(fase.get("sha") or "").strip():
            problemas.append(f"{ident}: cerrada sin `sha` y no es la ultima cerrada")
    pares = [(f.get("est_h"), f.get("real_h")) for f in fases if f.get("real_h")]
    if pares and all(a == b for a, b in pares):
        problemas.append("`real_h` coincide con `est_h` en todas las fases: se copio la estimacion")
    return problemas


def _problemas_de_tickets(tickets: list[dict]) -> list[str]:
    """Los cinco estados prohibidos y un ticket cerrado cuyo artefacto no existe."""
    problemas: list[str] = []
    for ticket in tickets:
        estado = str(ticket.get("estado") or "").strip().upper()
        if estado in ESTADOS_PROHIBIDOS:
            problemas.append(f"{ticket.get('id')}: estado prohibido `{estado.lower()}`")
        if ticket.get("estado") == "cerrado":
            artefacto = str(ticket.get("artefacto") or "").strip()
            if artefacto and not _existe(artefacto):
                problemas.append(f"{ticket.get('id')}: cerrado pero `{artefacto}` no existe")
    return problemas


def _problemas_de_orden(fases: list[dict], datos: dict) -> list[str]:
    """Orden monotono y `siguiente_fase` calculada, no escrita por el agente."""
    problemas: list[str] = []
    vista_abierta = False
    for fase in fases:
        if fase.get("estado") == "cerrado" and vista_abierta:
            problemas.append(f"fase {fase.get('id')}: cerrada despues de una abierta (orden roto)")
        if fase.get("estado") != "cerrado":
            vista_abierta = True
    calculada = next((f.get("id") for f in fases if f.get("estado") != "cerrado"), None)
    if datos.get("siguiente_fase") != calculada:
        problemas.append(
            f"`siguiente_fase` dice {datos.get('siguiente_fase')} y la primera no cerrada es "
            f"{calculada}: la escribe el script, no el agente"
        )
    return problemas


def _problemas_de_techo(datos: dict, fases: list[dict], tickets: list[dict]) -> list[str]:
    """R132: las tres cuentas de tickets coinciden."""
    declarados = datos.get("tickets_declarados")
    por_fase = sum(len(f.get("tickets") or []) for f in fases)
    en_lista = len(tickets)
    if declarados == por_fase == en_lista:
        return []
    detalle = f"declarados={declarados}, fases={por_fase}, lista={en_lista}"
    return [f"las tres cuentas no coinciden: {detalle}"]


def _problemas(datos: dict, *, solo_orden: bool) -> list[str]:
    """Las cuatro familias, en el orden en que se leen.

    Se extrae de `main` para que cada familia tenga su funcion y para que el numero de ramas de
    `main` no dependa de cuantas comprobaciones se anadan despues.
    """
    fases = datos.get("fases") or []
    tickets = datos.get("tickets") or []
    problemas = _problemas_de_orden(fases, datos)
    if solo_orden:
        return problemas
    problemas += _problemas_de_fases(fases)
    problemas += _problemas_de_tickets(tickets)
    problemas += _problemas_de_techo(datos, fases, tickets)
    return problemas


def _libro_pedido() -> Path:
    """El libro que pide `--libro <ruta>`, o el de la ronda mas alta.

    # Por que existe `--libro`

    R132 tiene techo de 90 tickets y obliga a **partir la ronda con ADR**. Un libro partido deja
    dos: el que lee la puerta (el de la ronda mas alta) y el otro, que sin este flag **nadie
    abriria** y por tanto no gobernaria nada. Un libro que no se abre es el defecto que R159
    castiga, aplicado al libro de obra: existe, se versiona, y ninguno de sus campos se comprueba.
    """
    for indice, argumento in enumerate(sys.argv[1:]):
        if argumento == "--libro":
            siguientes = sys.argv[indice + 2 : indice + 3]
            if not siguientes:
                raise SystemExit("--libro necesita una ruta")
            return (RAIZ / siguientes[0]).resolve()
        if argumento.startswith("--libro="):
            return (RAIZ / argumento.split("=", 1)[1]).resolve()
    return LEDGER


def main() -> int:
    libro = _libro_pedido()
    if not libro.is_file():
        print(f"CONSTANCIA EN ROJO · sin libro de obra: falta {libro.relative_to(RAIZ)}")
        return 1
    datos = json.loads(libro.read_text(encoding="utf-8"))
    fases = datos.get("fases") or []
    tickets = datos.get("tickets") or []
    calculada = next((f.get("id") for f in fases if f.get("estado") != "cerrado"), None)

    problemas = _problemas(datos, solo_orden="--orden" in sys.argv[1:])
    if problemas:
        print(f"CONSTANCIA EN ROJO · {len(problemas)} problema(s)")
        for problema in problemas[:20]:
            print(f"  - {problema}")
        if len(problemas) > 20:
            print(f"  ... y {len(problemas) - 20} mas")
        return 1

    if "--json" in sys.argv[1:]:
        print(
            json.dumps(
                {
                    "ok": True,
                    "fases": len(fases),
                    "tickets": len(tickets),
                    "cerradas": [f.get("id") for f in fases if f.get("estado") == "cerrado"],
                    "siguiente_fase": calculada,
                },
                ensure_ascii=False,
                indent=1,
            )
        )
        return 0
    cerradas = [f.get("id") for f in fases if f.get("estado") == "cerrado"]
    print(
        f"constancia en verde: {libro.parent.name}/{libro.name}, {len(fases)} fases, "
        f"{len(tickets)} tickets, cerradas {cerradas or 'ninguna'}, siguiente {calculada}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
