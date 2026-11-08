#!/usr/bin/env python3
"""Comprueba que un banco es **componible** antes de sellarlo (R116, ADR 0144).

# Que comprueba, y que **no** comprueba

Comprueba la **estructura** del banco: que cada tarea trae piezas, que las piezas son suficientes y
distintas, que la particion esta ordenada, y que **ninguna pieza sola produce la referencia de la
tarea**. Eso ultimo es la definicion de componible del ADR 0144, y se puede decidir sin llamar a un
modelo.

**No comprueba que ninguna celula sola resuelva la tarea.** Esa es la comprobacion empirica, exige
generar respuestas y va en la medicion, no aqui. El script lo declara con esas palabras en su salida
para que nadie confunda una puerta estructural con una medicion.

# Por que antes del sello

R72: la construccion ciega se demuestra, no se declara. Si el auditor corre despues de medir, ya hay
un numero y la tentacion de ablandar el criterio es real. Corriendo antes, el banco se sella con un
banco que pasa o no se sella.

Uso:
    python scripts/check-banco-componible.py examples/banco-matematicas-v87.json
    python scripts/check-banco-componible.py examples/banco-*-v87.json --json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent

#: Piezas minimas por tarea. Con dos hay concatenacion; con tres hay composicion.
PIEZAS_MINIMAS = 3

#: Fraccion maxima de tareas que pueden ser resolubles por una pieza sola. Por encima, el banco no
#: distingue un tejido de una celula y no sirve para medir composicion.
FRACCION_NO_COMPONIBLE_MAXIMA = 0.20


def _plano(texto: str) -> str:
    """Normaliza para comparar referencias sin depender de espacios, mayusculas ni acentos."""
    reemplazos = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return " ".join(texto.translate(reemplazos).lower().split())


def auditar_tarea(tarea: dict[str, Any]) -> list[str]:
    """Devuelve la lista de motivos por los que la tarea **no** es componible. Vacia = compone."""
    problemas: list[str] = []
    ident = str(tarea.get("id") or "?")
    referencia = _plano(str(tarea.get("referencia") or ""))
    piezas = tarea.get("piezas")

    if not referencia:
        problemas.append(f"{ident}: sin referencia, no se puede decidir si compone")
        return problemas
    if not isinstance(piezas, list) or len(piezas) < PIEZAS_MINIMAS:
        cuantas = len(piezas) if isinstance(piezas, list) else 0
        problemas.append(f"{ident}: {cuantas} piezas, hacen falta {PIEZAS_MINIMAS}")
        return problemas

    # La particion tiene que estar ordenada desde 1: sin orden no hay ablacion de orden posible, y
    # sin ablacion de orden no se puede distinguir composicion de longitud de respuesta (ADR 0145).
    pasos = [int(p.get("paso") or 0) for p in piezas]
    if pasos != list(range(1, len(piezas) + 1)):
        problemas.append(f"{ident}: pasos {pasos}, se esperaba 1..{len(piezas)} contiguos")

    # Piezas distintas: dos copias de la misma pieza no son dos piezas.
    textos = [_plano(str(p.get("texto") or "")) for p in piezas]
    if len(set(textos)) != len(textos):
        problemas.append(f"{ident}: piezas repetidas, no aportan perspectivas distintas")

    # **La condicion central**: ninguna pieza sola produce la referencia de la tarea.
    for pieza in piezas:
        parcial = _plano(str(pieza.get("referencia") or ""))
        if not parcial:
            problemas.append(f"{ident}: pieza {pieza.get('paso')} sin `referencia` propia")
        elif parcial == referencia:
            problemas.append(
                f"{ident}: la pieza {pieza.get('paso')} sola da la referencia "
                f"('{parcial}') — una celula resuelve la tarea entera"
            )

    # Keywords obligatorias: la referencia de la tarea tiene que poder puntuarse aunque la respuesta
    # no sea numerica, y sin keywords el juez cae a coseno y mide parecido de texto.
    if not tarea.get("keywords"):
        problemas.append(f"{ident}: sin `keywords`, la referencia no se puede puntuar por terminos")

    return problemas


def auditar(banco: dict[str, Any]) -> dict[str, Any]:
    """Audita el banco entero y devuelve el informe que el gate y la documentacion consumen."""
    tareas = banco.get("tareas")
    if not isinstance(tareas, list) or not tareas:
        return {
            "componible": False,
            "motivo": "el banco no trae `tareas`",
            "auditadas": 0,
            "no_componibles": 0,
            "problemas": ["banco sin tareas"],
        }

    todos: list[str] = []
    no_componibles = 0
    for tarea in tareas:
        problemas = auditar_tarea(tarea)
        if problemas:
            no_componibles += 1
            todos.extend(problemas)

    fraccion = no_componibles / len(tareas)
    componible = fraccion <= FRACCION_NO_COMPONIBLE_MAXIMA
    return {
        "componible": componible,
        "auditadas": len(tareas),
        "no_componibles": no_componibles,
        "fraccion_no_componible": round(fraccion, 4),
        "fraccion_maxima": FRACCION_NO_COMPONIBLE_MAXIMA,
        "piezas_minimas": PIEZAS_MINIMAS,
        "problemas": todos,
        "alcance": (
            "auditoria ESTRUCTURAL: decide la particion y que ninguna pieza sola da la referencia. "
            "NO comprueba empiricamente que una celula sola no resuelva la tarea: eso exige "
            "generar "
            "respuestas y va en la medicion."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Audita los bancos que se le pasen y sale con 1 si alguno no es componible."""
    argumentos = list(sys.argv[1:] if argv is None else argv)
    como_json = "--json" in argumentos
    rutas = [Path(a) for a in argumentos if not a.startswith("--")]
    if not rutas:
        print("uso: python scripts/check-banco-componible.py examples/banco-*.json")
        return 2

    salida: dict[str, Any] = {}
    fallo = False
    for ruta in rutas:
        if not ruta.is_file():
            print(f"FALTA {ruta.as_posix()}")
            return 1
        banco = json.loads(ruta.read_text(encoding="utf-8"))
        informe = auditar(banco)
        salida[ruta.name] = informe
        if not informe["componible"]:
            fallo = True

        if not como_json:
            marca = "OK" if informe["componible"] else "NO"
            print(
                f"{marca:<3} {ruta.name:<38} {informe['auditadas']:>3} tareas · "
                f"{informe['no_componibles']} no componibles "
                f"({informe.get('fraccion_no_componible', 0):.1%})"
            )
            for problema in informe["problemas"][:12]:
                print(f"      - {problema}")

    if como_json:
        print(json.dumps(salida, ensure_ascii=False, indent=2))
    elif not fallo:
        print("\nlos bancos son componibles por su ESTRUCTURA.")
        print("que una celula sola no los resuelva es medicion, no auditoria: va aparte.")
    return 1 if fallo else 0


if __name__ == "__main__":
    raise SystemExit(main())
