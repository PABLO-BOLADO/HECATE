#!/usr/bin/env python3
"""Las tres rutas, las dos condiciones y la calibracion que no se pudo ejecutar (R124, R166, R171).

# Las dos condiciones, que son dos

**R38** pide que la capacidad suba **+2,00** sobre la base 68,92, o sea **70,92**. La **condicion A
del ADR 0061** pide **80 %** para comprar hardware. Publicarlas juntas es R171, y la frase que
importa es que la compra **cruza el release y no la condicion de compra**: 72,6033 >= 70,92 y
72,6033 < 80,00.

# Lo que esta ronda NO puede hacer

La calibracion del juez (T58) pide **140 generaciones**. En este arbol, hoy:

* no hay backend de inferencia escuchando, y
* los `.pt` del repositorio son el **NCM** (el compresor), no los modelos del pool.

Asi que se cierra `propuesta_con_ADR` con su comando literal (R124) y con la cota que hoy se
publica, en vez de fingir una medida. **R166: el presupuesto declarado se ejecuta o se devuelve**, y
aqui se devuelve con su precio.

Uso::

    .venv/Scripts/python.exe scripts/decision-v98.py

Escribe `examples/dos-condiciones-v98.json` e imprime la tabla.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"

#: La cifra de partida y los dos umbrales. La base no se mueve (R38) y la compra tampoco (ADR 0061).
CAPACIDAD_HOY: Final[float] = 69.27
OBJETIVO_DEL_RELEASE: Final[float] = 70.92
CONDICION_DE_COMPRA: Final[float] = 80.0

#: Lo que la compra daria: dos nodos fisicos, medido en la ronda 94 y no re-medido aqui (R14).
CAPACIDAD_CON_LA_COMPRA: Final[float] = 72.6033
COSTE_DE_LA_COMPRA_USD: Final[int] = 360
NODOS_QUE_COMPRA: Final[int] = 2

#: El peso de la capacidad en la formula (R120).
PESO_DE_CAPACIDAD: Final[float] = 0.06

#: El techo del software: las 71 tareas que nadie resuelve pasarian a resolverlas solo el tejido.
#:
#: **La cifra no se escribe, se ejecuta** (R133). El techo de la ronda 97 se publico como 71,5603 y
#: nadie lo habia recalculado desde sus terminos; aqui sale de `tejido`, `discordantes` y el peso,
#: que es lo unico que lo hace comprobable por un tercero.
TECHO_TEJIDO: Final[int] = 82
TECHO_DISCORDANTES: Final[int] = 93
TECHO_DELTA: Final[float] = round(
    (TECHO_TEJIDO / TECHO_DISCORDANTES - 0.5) * PESO_DE_CAPACIDAD * 100, 4
)
TECHO_DEL_SOFTWARE: Final[float] = round(CAPACIDAD_HOY + TECHO_DELTA, 4)

#: La cota de la calibracion que la ronda 97 dejo publicada, sin medir.
COTA_DE_LA_CALIBRACION: Final[float] = 0.8

#: Las generaciones que pide la calibracion. Se devuelven (R166), no se gastan.
GENERACIONES_DE_LA_CALIBRACION: Final[int] = 140


def _backlog() -> dict[str, Any]:
    """El backlog, leido del informe que produce `audit-tickets.py` (R161).

    La cifra **no se escribe a mano, se lee**. Si el informe no esta, se devuelve `medido: false`
    con el comando que lo produce en vez de un cero que nadie ha comprobado.
    """
    import re  # noqa: PLC0415

    informe = RAIZ / "docs" / "operations" / "ticket-audit.md"
    if not informe.is_file():
        return {
            "medido": False,
            "comando": ".venv/Scripts/python.exe scripts/audit-tickets.py",
            "por_que_no": "el informe de auditoria no existe todavia",
        }
    texto = informe.read_text(encoding="utf-8", errors="replace")
    recuento: dict[str, int] = {}
    for estado in ("cerrado", "falsado", "eliminado_con_ADR", "abierto_con_dueno", "huerfano"):
        patron = rf"\| `{estado}` \| \*?\*?(\d+)\*?\*? \|"
        encontrado = re.search(patron, texto)
        if encontrado:
            recuento[estado] = int(encontrado.group(1))
    abiertos = recuento.get("abierto_con_dueno", 0)
    return {
        "medido": bool(recuento),
        "de_donde": "docs/operations/ticket-audit.md, generado por scripts/audit-tickets.py",
        "recuento": recuento,
        "abiertos": abiertos,
        "huerfanos": recuento.get("huerfano", 0),
        "tope": 15,
        "dentro_del_tope": abiertos <= 15,
        "por_que_importa": (
            "R25 fija el tope en quince abiertos y R29 exige cero huerfanos: un ticket declarado "
            "sin la orden de shell que lo respalda no existe"
        ),
    }


def main() -> int:
    """Compone las dos condiciones, las tres rutas y la calibracion, y escribe el artefacto."""
    puntos_de_la_compra = round(CAPACIDAD_CON_LA_COMPRA - CAPACIDAD_HOY, 4)
    usd_por_punto = round(COSTE_DE_LA_COMPRA_USD / puntos_de_la_compra, 2)
    holgura_sobre_el_release = round(CAPACIDAD_CON_LA_COMPRA - OBJETIVO_DEL_RELEASE, 4)
    falta_para_la_compra = round(CONDICION_DE_COMPRA - CAPACIDAD_CON_LA_COMPRA, 4)
    falta_para_el_release_hoy = round(OBJETIVO_DEL_RELEASE - CAPACIDAD_HOY, 4)
    distancia_techo_hardware = round(CAPACIDAD_CON_LA_COMPRA - TECHO_DEL_SOFTWARE, 4)

    tabla = [
        {
            "condicion": "release",
            "que_pide": "R38: la capacidad sube +2,00 sobre la base 68,92",
            "exige": OBJETIVO_DEL_RELEASE,
            "hoy": CAPACIDAD_HOY,
            "falta_hoy": falta_para_el_release_hoy,
            "con_la_compra": CAPACIDAD_CON_LA_COMPRA,
            "cruza_con_la_compra": CAPACIDAD_CON_LA_COMPRA >= OBJETIVO_DEL_RELEASE,
            "holgura": holgura_sobre_el_release,
        },
        {
            "condicion": "compra",
            "que_pide": "ADR 0061 condicion A: 80 % de capacidad para comprar hardware",
            "exige": CONDICION_DE_COMPRA,
            "hoy": CAPACIDAD_HOY,
            "falta_hoy": round(CONDICION_DE_COMPRA - CAPACIDAD_HOY, 4),
            "con_la_compra": CAPACIDAD_CON_LA_COMPRA,
            "cruza_con_la_compra": CAPACIDAD_CON_LA_COMPRA >= CONDICION_DE_COMPRA,
            "holgura": round(CAPACIDAD_CON_LA_COMPRA - CONDICION_DE_COMPRA, 4),
        },
    ]

    artefacto: dict[str, Any] = {
        "generado_por": "scripts/decision-v98.py",
        "ronda": 98,
        "fase": 6,
        "regla": "R171 · la condicion de compra y la del release se publican juntas (R174)",
        "reglas": ["R38", "R103", "R124", "R125", "R166", "R171", "R174"],
        "tickets": ["T55", "T56", "T57", "T58", "T59", "T60", "T61", "T62"],
        "generaciones": 0,
        "generaciones_declaradas": GENERACIONES_DE_LA_CALIBRACION,
        "capacidad_hoy": CAPACIDAD_HOY,
        "tabla": tabla,
        "la_frase_exacta": (
            f"con la compra, capacidad {CAPACIDAD_CON_LA_COMPRA}: "
            f"{CAPACIDAD_CON_LA_COMPRA} >= {OBJETIVO_DEL_RELEASE} "
            f"(holgura +{holgura_sobre_el_release}) y "
            f"{CAPACIDAD_CON_LA_COMPRA} < {CONDICION_DE_COMPRA} "
            f"(faltan {falta_para_la_compra}): cruza el release y no la condicion de compra"
        ),
        "el_coste": {
            "usd": COSTE_DE_LA_COMPRA_USD,
            "nodos": NODOS_QUE_COMPRA,
            "puntos_que_daria": puntos_de_la_compra,
            "usd_por_punto": usd_por_punto,
            "reparto": (
                f"{COSTE_DE_LA_COMPRA_USD} USD / {puntos_de_la_compra} puntos = "
                f"{usd_por_punto} USD/punto"
            ),
            "holgura_sobre_el_release": holgura_sobre_el_release,
        },
        "el_numero_que_la_compra_daria": {
            "capacidad": CAPACIDAD_CON_LA_COMPRA,
            "cruza_el_release": CAPACIDAD_CON_LA_COMPRA >= OBJETIVO_DEL_RELEASE,
            "cruza_la_condicion_de_compra": CAPACIDAD_CON_LA_COMPRA >= CONDICION_DE_COMPRA,
            "la_frase_exacta": (
                f"con la compra, capacidad {CAPACIDAD_CON_LA_COMPRA}: "
                f"{CAPACIDAD_CON_LA_COMPRA} >= {OBJETIVO_DEL_RELEASE} "
                f"(holgura +{holgura_sobre_el_release}) y "
                f"{CAPACIDAD_CON_LA_COMPRA} < {CONDICION_DE_COMPRA} "
                f"(faltan {falta_para_la_compra}): cruza el release y no la condicion de compra"
            ),
        },
        "lo_que_la_compra_no_desbloquea": (
            f"la condicion de compra del ADR 0061 ({CONDICION_DE_COMPRA}): con los dos nodos la "
            f"capacidad es {CAPACIDAD_CON_LA_COMPRA}, asi que **no** autoriza la siguiente compra "
            f"ni cierra la deuda de hardware (faltan {falta_para_la_compra} puntos). Desbloquea el "
            "release, y solo el release"
        ),
        "techo_del_software": {
            "de": {"tejido": 11, "discordantes": 22},
            "a": {"tejido": TECHO_TEJIDO, "discordantes": TECHO_DISCORDANTES},
            "estado": round(TECHO_TEJIDO / TECHO_DISCORDANTES, 4),
            "delta_puntos": TECHO_DELTA,
            "capacidad": TECHO_DEL_SOFTWARE,
            "y_menos_que_la_compra": round(
                TECHO_DEL_SOFTWARE - (CAPACIDAD_HOY + puntos_de_la_compra), 4
            ),
            "cruza_el_release": TECHO_DEL_SOFTWARE >= OBJETIVO_DEL_RELEASE,
            "holgura_sobre_el_release": round(TECHO_DEL_SOFTWARE - OBJETIVO_DEL_RELEASE, 4),
            "queda_por_debajo_del_hardware": distancia_techo_hardware,
            "supuesto": (
                "las 71 tareas que ni el tejido ni el router resuelven pasarian a resolverlas solo "
                "el tejido; no se alcanza con el pool de hoy y se publica como techo, no como plan"
            ),
            "que_significa_ganar_el_minor": (
                "el techo del software cruza R38 pero sigue por debajo del hardware: ganar el "
                "minor no gana la comparacion, y esa frase va en el ADR de release"
            ),
        },
        "calibracion": {
            "estado": "propuesta_con_ADR",
            "cota_publicada": COTA_DE_LA_CALIBRACION,
            "medida": False,
            "por_que_no_se_hace_en_esta_ronda": (
                "pide 140 generaciones y en este arbol no hay backend de inferencia escuchando ni "
                "los modelos del pool: los `.pt` del repositorio son el NCM, no el pool"
            ),
            "solucion": (
                "levantar el backend con las cinco celulas, correr las 140 generaciones del "
                "contrato vigente y recalcular la nota con y sin calibracion"
            ),
            "coste_en_horas": 3.0,
            "condicion_de_reapertura": (
                "hay backend escuchando y el volcado trae `confianza` por respuesta; sin las dos "
                "cosas la calibracion no es medible y se queda en cota"
            ),
            "ticket_de_la_ronda_siguiente": "ronda 99 · T1",
            "comando_literal": (
                ".venv/Scripts/python.exe scripts/calibra-juez-v99.py --generaciones 140 "
                "--contrato vigente --json > examples/calibracion-v99.json"
            ),
            "lo_que_no_cambia_si_se_mide": (
                "la cota de 0,8 puntos es una cota superior: medirla puede bajarla, no subirla sin "
                "romper algo"
            ),
        },
        "rutas": {
            "A2": {
                "nombre": "la base que el binario puede elegir",
                "criterio": "cablear la composicion con una base disponible y legitima",
                "estado": "falsado",
                "fecha_de_evaluacion": "ronda 98 · fase 3",
                "cifra": (
                    "la mejor base cableable da 15 de 22 y capacidad 70,0492: falta 0,87 para R38"
                ),
                "artefacto": "examples/base-que-el-binario-puede-elegir-v98.json",
                "adr": "docs/adr/0232-the-base-the-binary-cannot-choose.md",
            },
            "B": {
                "nombre": "el pool",
                "criterio": (
                    "`modelos_distintos` >= 2 y >= 1 de las 71 resueltas por la celula nueva"
                ),
                "estado": "propuesta_con_ADR",
                "fecha_de_evaluacion": "ronda 97, sin reabrir (R14)",
                "cifra": "hasta +1,9672 por la via de la nota; una celula no basta",
                "artefacto": "examples/dos-condiciones-v97.json",
                "adr": "docs/adr/0224-route-a-closes-falsado.md",
            },
            "C": {
                "nombre": "la firma humana",
                "criterio": "una persona etiqueta las 20 filas de la hoja ciega de creatividad",
                "estado": "abierta",
                "fecha_de_evaluacion": "ronda 98 · fase 5, sigue sin firma",
                "cifra": "+0,2858 puntos si se cubre la categoria; hoy 0",
                "artefacto": "examples/cobertura-denominador-v98.json",
                "adr": "docs/adr/0234-withdrawing-a-category-is-not-fixing-it.md",
            },
            "D": {
                "nombre": "el hardware",
                "criterio": "dos nodos fisicos, 360 USD",
                "estado": "decision_del_titular",
                "fecha_de_evaluacion": "ronda 98, cuarta vez que se eleva",
                "cifra": f"+{puntos_de_la_compra} -> {CAPACIDAD_CON_LA_COMPRA}",
                "artefacto": "examples/dos-condiciones-v98.json",
                "adr": "docs/adr/0235-the-decision-that-is-elevated-again.md",
            },
        },
        "tres_rutas_en_una_tabla": [
            {"ruta": "software medido", "capacidad": CAPACIDAD_HOY, "cruza_r38": False, "coste": 0},
            {
                "ruta": "software, mejor cableado disponible",
                "capacidad": 70.0492,
                "cruza_r38": False,
                "coste": 0,
            },
            {
                "ruta": "software, techo",
                "capacidad": TECHO_DEL_SOFTWARE,
                "cruza_r38": True,
                "coste": 0,
                "alcanzable": False,
            },
            {
                "ruta": "hardware, dos nodos",
                "capacidad": CAPACIDAD_CON_LA_COMPRA,
                "cruza_r38": True,
                "coste": COSTE_DE_LA_COMPRA_USD,
                "alcanzable": True,
            },
        ],
        "quien_decide": {
            "que": "comprar o no los dos nodos",
            "quien": "el titular del proyecto, no el agente (R171, condicion B del ADR 0061)",
            "ronda": "cuarta vez que se eleva",
            "lo_que_el_agente_no_hace": "no compra hardware ni simula que lo tiene (R15, R41)",
        },
        "backlog": _backlog(),
        "decision": {
            "capacidad_al_cerrar": CAPACIDAD_HOY,
            "se_emite_minor": False,
            "por_que": (
                f"R38 pide {OBJETIVO_DEL_RELEASE} y la capacidad cierra en {CAPACIDAD_HOY}: faltan "
                f"{falta_para_el_release_hoy} puntos, y las dos palancas de software de esta ronda "
                "no los dan (fase 3 cerro falsada con su tabla y fase 5 vale 0 sin firma)"
            ),
            "lo_que_queda_abierto": (
                "la firma humana (+0,2858), la calibracion del juez (cota 0,8) y la decision del "
                "hardware (+3,3333)"
            ),
        },
    }

    destino = EJ / "dos-condiciones-v98.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{'condicion':10s} {'exige':>8s} {'hoy':>8s} {'con compra':>11s} {'cruza':>6s}")
    for fila in tabla:
        print(
            f"{fila['condicion']:10s} {fila['exige']:8.2f} {fila['hoy']:8.2f} "
            f"{fila['con_la_compra']:11.4f} {'si' if fila['cruza_con_la_compra'] else 'NO':>6s}"
        )
    print(f"\n{artefacto['la_frase_exacta']}")
    print(f"coste             : {artefacto['el_coste']['reparto']}")
    print(f"techo del software: {TECHO_DEL_SOFTWARE} ({distancia_techo_hardware} bajo el hardware)")
    print(
        f"calibracion       : {artefacto['calibracion']['estado']} (cota {COTA_DE_LA_CALIBRACION})"
    )
    print(f"escrito           : {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
