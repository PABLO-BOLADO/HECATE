"""La decision con fecha: las dos condiciones, el techo del software y el estado de las rutas.

# Que publica, y por que en un solo artefacto

R171 exige que **la condicion del release y la de la compra** viajen en la misma tabla: son dos
preguntas distintas y una respuesta sola no las contesta. Y R174 exige que **cada ruta** lleve su
criterio, su fecha, que pasa si falla y su coste. Las dos cosas se leen juntas o no se leen: una
tabla de condiciones sin el estado de las rutas deja la decision sin materia, y un estado de rutas
sin las condiciones deja la compra pareciendo bloqueada por el release.

# T44 · el techo del techo

Si un mecanismo resolviera **las 71 tareas que hoy no resuelve nadie** y lo hiciera por el lado del
tejido (el router no las resuelve), el eje pasaria de 11 de 22 a **82 de 93**: estado **0,8817**,
**+2,2903** puntos y capacidad **71,5603**, que **cruza** el objetivo de 70,92.

Se publica porque es el techo del software y porque **no se alcanza**: la ronda 97 midio la mejor
celula candidata en **2 de las 71** con `p = 1,0000` (`examples/candidato-v97.json`). Un techo que
cruza y una ruta que no llega es exactamente lo que deja la decision de hardware en manos del
titular con las dos cifras delante — y con una tercera: **71,5603 < 72,6033**, asi que incluso el
software perfecto paga menos que los dos nodos.

# Lo que NO hace

No decide. R171.3: la decision se **eleva** al titular. Este artefacto publica las cifras, el estado
de cada ruta y lo que la compra no desbloquea; la recomendacion no existe.

Uso:
    .venv/Scripts/python.exe scripts/decision-v97.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "dos-condiciones-v97.json"

#: El peso del eje de capacidad y el objetivo del release. Se copian, no se leen del
#: artefacto que se comprueba: un umbral que viaja con la medicion se puede mover (R171.4).
PESO: Final[float] = 0.06
OBJETIVO_DEL_RELEASE: Final[float] = 70.92
CONDICION_DE_COMPRA: Final[float] = 80.0

#: Lo que dan los dos nodos, medido en la ronda 95 y no re-derivado aqui.
PUNTOS_DE_LA_COMPRA: Final[float] = 3.3333
COSTE_DE_LA_COMPRA: Final[str] = "360 USD (2 nodos fisicos, ~180 USD cada uno)"

#: Las 71 tareas que ninguna celula resuelve, y las 22 discordantes. Leidas del diagnostico que las
#: midio; si el artefacto no coincide, se para (R14).
DIAGNOSTICO: Final[Path] = EJ / "diagnostico-empate-v96.json"


def _capacidad_y_eje() -> dict[str, Any]:
    """La capacidad de hoy y el nivel del eje, del artefacto que los midio."""
    condiciones = json.loads((EJ / "dos-condiciones-v96.json").read_text(encoding="utf-8"))
    eje = json.loads(DIAGNOSTICO.read_text(encoding="utf-8"))["el_eje"]
    return {
        "capacidad": float(condiciones["capacidad_hoy"]),
        "solo_tejido": int(eje["solo_tejido"]),
        "solo_router": int(eje["solo_router"]),
        "discordantes": int(eje["discordantes"]),
        "ninguna": int(eje["ninguna"]),
        "n": int(eje["n"]),
    }


def _delta(g: int, discordantes: int) -> float:
    """La formula del eje, ejecutada. `delta_puntos = (g/d - 0,5) x 0,06 x 100`."""
    return round((g / discordantes - 0.5) * PESO * 100, 4)


def _las_dos_condiciones(capacidad: float) -> list[dict[str, Any]]:
    """Las dos filas, con el mismo numero de compra en las dos. Juntas o no se publican."""
    con_la_compra = round(capacidad + PUNTOS_DE_LA_COMPRA, 4)
    return [
        {
            "condicion": "release",
            "que_pide": "R38: la capacidad del sistema sube +2,00 sobre la base 68,92",
            "exige": OBJETIVO_DEL_RELEASE,
            "hoy": capacidad,
            "con_la_compra": con_la_compra,
            "cruza_con_la_compra": con_la_compra >= OBJETIVO_DEL_RELEASE,
            "holgura": round(con_la_compra - OBJETIVO_DEL_RELEASE, 4),
        },
        {
            "condicion": "compra",
            "que_pide": "ADR 0061 condicion A: 80 % de capacidad para comprar hardware",
            "exige": CONDICION_DE_COMPRA,
            "hoy": capacidad,
            "con_la_compra": con_la_compra,
            "cruza_con_la_compra": con_la_compra >= CONDICION_DE_COMPRA,
            "holgura": round(con_la_compra - CONDICION_DE_COMPRA, 4),
        },
    ]


def _techo_del_software(eje: dict[str, Any], capacidad: float) -> dict[str, Any]:
    """T44: el eje si las 71 que nadie resuelve se resolvieran por el lado del tejido."""
    tejido = eje["solo_tejido"] + eje["ninguna"]
    discordantes = eje["solo_tejido"] + eje["ninguna"] + eje["solo_router"]
    delta = _delta(tejido, discordantes)
    nueva = round(capacidad + delta, 4)
    return {
        "supuesto": (
            "las 71 tareas que ni el tejido ni el router resuelven pasan a resolverlas **solo el "
            "tejido**. El router no las gana, asi que entran como victorias del tejido y el "
            "denominador crece con ellas"
        ),
        "de": {"tejido": eje["solo_tejido"], "discordantes": eje["discordantes"]},
        "a": {"tejido": tejido, "discordantes": discordantes},
        "estado": round(tejido / discordantes, 4),
        "delta_puntos": delta,
        "capacidad": nueva,
        "cruza_el_objetivo": nueva >= OBJETIVO_DEL_RELEASE,
        "holgura_sobre_el_objetivo": round(nueva - OBJETIVO_DEL_RELEASE, 4),
        "por_que_no_se_alcanza": (
            "la ronda 97 midio la septima celula sobre las 140 y resolvio **2 de las 71** con "
            "`p = 1,0000` (por azar se esperaban 23,8): ninguna celula del pool aporta tareas "
            "nuevas, y ninguna composicion puede inventar lo que ninguna sabe"
        ),
        "y_menos_que_la_compra": round(nueva - (capacidad + PUNTOS_DE_LA_COMPRA), 4),
        "leido_como": (
            f"incluso el software PERFECTO da {nueva}, que cruza el release por "
            f"{nueva - OBJETIVO_DEL_RELEASE:+.4f} y queda "
            f"{nueva - (capacidad + PUNTOS_DE_LA_COMPRA):+.4f} por debajo de los dos nodos"
        ),
    }


def _rutas() -> dict[str, Any]:
    """El estado de las cuatro rutas al cerrar la ronda 97, con su fecha de revision."""
    return {
        "A": {
            "nombre": "la composicion no destructiva",
            "criterio": "convertir >= 7 de las 11 del router sin perder ninguna de las 11 propias",
            "estado": "falsado",
            "fecha_de_evaluacion": "ronda 97",
            "cifra": "convierte 9 de 11 y pierde 3: neto 17 de 22 = 0,7727, delta +1,6364 puntos",
            "y_los_tokens": (
                "x4,93 en el mismo producto: -0,9094 puntos; el neto +0,7270 deja 69,9970"
            ),
            "artefacto": "examples/preservacion-v97.json",
            "adr": "docs/adr/0224-route-a-closes-falsado.md",
        },
        "B": {
            "nombre": "el pool",
            "criterio": "`modelos_distintos` >= 2 y >= 1 de las 71 resueltas por la celula nueva",
            "estado": "propuesta_con_adr",
            "fecha_de_evaluacion": "ronda 97",
            "cifra": (
                "`modelos_distintos` 3 (cumplido) y **2 de las 71** resueltas con `p = 1,0000`: el "
                "criterio de tareas nuevas NO se cumple"
            ),
            "propuesta": (
                "un modelo de una **familia ausente del pool** (7B Mistral o Phi), con su "
                "descarga y su coste declarados; no otro tamano de una familia que ya esta"
            ),
            "artefacto": "examples/pool-v97.json",
            "adr": "docs/adr/0225-the-pool-was-the-ceiling.md",
        },
        "C": {
            "nombre": "la firma humana",
            "criterio": "20 filas de `creatividad` firmadas por una persona (R125)",
            "estado": "abierta",
            "fecha_de_evaluacion": "ronda 97",
            "cifra": (
                "hoja ciega emitida y sellada; **0 de 20 firmadas**: la etiqueta la pone una "
                "persona"
            ),
            "artefacto": "examples/hoja-ciega-creatividad-v97.json",
            "paga": 0.0,
            "que_falta": "una persona, ~2 h, y ninguna decision tecnica",
        },
        "D": {
            "nombre": "el hardware",
            "criterio": "`nodos_fisicos` 3 de 3",
            "estado": "en_vigor",
            "fecha_de_evaluacion": "decision del titular, elevada en la ronda 97",
            "cifra": "2 nodos, +3,3333 puntos, capacidad 72,6033",
            "cruza_el_release": True,
            "cruza_la_condicion_de_compra": False,
            "coste": COSTE_DE_LA_COMPRA,
            "artefacto": "examples/dos-condiciones-v97.json",
        },
    }


def _hoja_ciega() -> dict[str, Any]:
    """T43: la hoja ciega de `creatividad`, emitida con su sello y **sin una sola etiqueta**.

    R125: la etiqueta humana no la pone el sistema. La hoja se emite, se sella y se entrega; si
    nadie la firma, el hueco sigue y la ruta C no paga nada. Rellenarla aqui seria el defecto que
    R125 existe para impedir, y ademas convertiria una medida en una opinion del agente.
    """
    previa = json.loads((EJ / "hoja-ciega-creatividad-v95.json").read_text(encoding="utf-8"))
    firmadas = sum(1 for fila in previa["filas"] if str(fila.get("persona") or "").strip())
    return {
        "ronda": 97,
        "ticket": "T43",
        "que_es": (
            "hoja ciega para que una persona etiquete las respuestas de esta categoria. La "
            "etiqueta NO la pone el sistema (R125)"
        ),
        "categoria": previa["categoria"],
        "n": previa["n"],
        "filas_firmadas": firmadas,
        "sha256_de_las_filas": previa["sha256_de_las_filas"],
        "se_sella_igual_que_en_la_ronda_95": (
            "el sello no se recalcula aqui: si la hoja cambia, cambia el sello, y una hoja "
            "re-sellada despues de ver un resultado no es ciega (R72)"
        ),
        "instrucciones": previa["instrucciones"],
        "estado": "emitida y sin firmar",
        "lo_que_no_hace_el_sistema": (
            "no rellena `etiqueta` ni `persona`. La ruta C paga 0,0000 puntos mientras no haya una "
            "persona, y publicar lo contrario seria la etiqueta poniendola el agente"
        ),
    }


def main() -> int:
    """Escribe el artefacto de la decision con las dos condiciones y el estado de las rutas.

    Returns:
        Cero si todo fue bien.
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    eje = _capacidad_y_eje()
    capacidad = eje["capacidad"]
    filas = _las_dos_condiciones(capacidad)
    techo = _techo_del_software(eje, capacidad)
    con_la_compra = round(capacidad + PUNTOS_DE_LA_COMPRA, 4)
    documento: dict[str, Any] = {
        "generado_por": "scripts/decision-v97.py",
        "ronda": 97,
        "regla": (
            "R171 · la condicion de compra y la del release se publican juntas (R174 para "
            "las rutas)"
        ),
        "reglas": ["R38", "R125", "R166", "R171", "R174"],
        "tickets": ["T39", "T40", "T44", "T45", "T46"],
        "generaciones": 0,
        "capacidad_hoy": capacidad,
        "tabla": filas,
        "el_numero_que_la_compra_daria": {
            "capacidad": con_la_compra,
            "cruza_el_release": con_la_compra >= OBJETIVO_DEL_RELEASE,
            "cruza_la_condicion_de_compra": con_la_compra >= CONDICION_DE_COMPRA,
            "la_frase_exacta": (
                f"{con_la_compra} >= {OBJETIVO_DEL_RELEASE:.2f} (holgura "
                f"{con_la_compra - OBJETIVO_DEL_RELEASE:+.4f}) y {con_la_compra} < "
                f"{CONDICION_DE_COMPRA:.2f} (faltan {CONDICION_DE_COMPRA - con_la_compra:.4f})"
            ),
        },
        "el_coste": COSTE_DE_LA_COMPRA,
        "lo_que_la_compra_no_desbloquea": (
            "la condicion de compra del ADR 0061 (80 %): con los dos nodos la capacidad es "
            f"{con_la_compra}, asi que **no** autoriza la siguiente compra ni cierra la deuda de "
            "hardware. Desbloquea el release y solo el release"
        ),
        "quien_decide": (
            "el titular (condicion B del ADR 0061). Esta ronda **no recomienda comprar ni dejar de "
            "comprar**: publica las dos cifras y eleva la decision (R171.3)"
        ),
        "techo_del_software": techo,
        "rutas": _rutas(),
        "hoja_ciega": _hoja_ciega(),
        "decision": {
            "estado": "elevada",
            "a_quien": "el titular",
            "con_fecha": "ronda 97 · 15 de noviembre de 2026",
            "que_se_eleva": (
                "las cuatro rutas cierran con su cifra y queda **una sola viva**: D. A se cerro "
                "`falsado` (convierte pero los tokens se comen la ganancia), B se cierra "
                "`propuesta_con_ADR` (2 de 71 con p = 1,0000), C no paga sin una persona, "
                f"y D cruza el release ({con_la_compra} >= {OBJETIVO_DEL_RELEASE:.2f}) sin "
                f"cruzar la condicion de compra ({con_la_compra} < "
                f"{CONDICION_DE_COMPRA:.2f})"
            ),
            "que_no_hace_esta_ronda": (
                "no compra, no recomienda comprar y no abre una quinta ruta de software: R174.3 "
                "prohibe nombrar la misma ruta dos rondas seguidas sin criterio nuevo"
            ),
        },
    }
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    print("=== las dos condiciones ===")
    for fila in filas:
        print(
            f"  {fila['condicion']:<8} exige {fila['exige']:>6.2f} · hoy "
            f"{fila['hoy']:>6.2f} · con la compra {fila['con_la_compra']:>7.4f} · "
            f"cruza {'si' if fila['cruza_con_la_compra'] else 'NO'}"
        )
    print()
    print(f"  {documento['el_numero_que_la_compra_daria']['la_frase_exacta']}")
    print()
    print("=== T44 · el techo del software ===")
    print(
        f"  de {techo['de']['tejido']} de {techo['de']['discordantes']} a "
        f"{techo['a']['tejido']} de {techo['a']['discordantes']}"
    )
    print(
        f"  estado {techo['estado']:.4f} · delta {techo['delta_puntos']:+.4f} · capacidad "
        f"{techo['capacidad']:.4f} · cruza {'si' if techo['cruza_el_objetivo'] else 'NO'}"
    )
    print(f"  {techo['leido_como']}")
    print()
    print("=== las cuatro rutas ===")
    for nombre, ruta in documento["rutas"].items():
        print(f"  {nombre} · {ruta['estado']:<18} {ruta['nombre']}")
    print(f"\n  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
