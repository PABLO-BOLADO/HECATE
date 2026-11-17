#!/usr/bin/env python
"""Round 100 · the debt, ordered by margin per hour with the criterion written first (R176).

# Why the order is written before the table

An alphabetical list of debts is the most expensive way of paying none of them. But a list ordered
by `margin / cost` is only honest if the criterion is fixed **before** the numbers arrive, otherwise
the order is chosen and the arithmetic is decoration. The criterion is:

    margin in points / cost in hours

and it is published in the artefact itself, above the table, with the date it was fixed.

# What each row owes (the five fields of R174)

``criterio`` · ``fecha`` · ``que_pasa_si_falla`` · ``coste`` — plus the owner from R26. A debt row
without all five is a wish, and this file refuses to write one.

# The two ceilings, kept apart

`techo_total` is 100 − capacity. It is not the same as what the round can collect: two of the three
zeros cannot move at all, and the collectable ceiling is the one that belongs in a plan. Publishing
only the gross one flatters the target.

# Commands

    python scripts/deuda-v100.py --tabla      # writes examples/deuda-v100.json
    python scripts/deuda-v100.py --queda      # what is left against R38
    python scripts/deuda-v100.py --objetivo   # the target, and how far it is
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "deuda-v100.json"
PY: Final[str] = str(RAIZ / ".venv/Scripts/python.exe")

#: Written once, before the numbers, and published with them.
CRITERIO_DEL_ORDEN: Final[str] = (
    "margen en puntos / coste en horas. Se fija el 2026-11-17, antes de construir la tabla, y "
    "no se retoca despues de ver el orden que produce"
)

#: The debts, with the five fields of R174 and the owner of R26. The margins come from the live
#: formula, not from this table: the numbers are filled in by `--tabla`.
DEUDAS: Final[list[dict[str, Any]]] = [
    {
        "deuda": "el contrato de confianza",
        "item": "capacidad_solo_tejido",
        "detalle": (
            "CompletionResponse no lleva `confianza`, asi que la composicion por umbral de "
            "confianza no se puede cablear: la estrategia esta medida y el campo no existe. El "
            "margen del item es 3,0000; la ganancia medida de la estrategia de composicion es "
            "2,1453, que es otra cantidad y no se usa en esta tabla"
        ),
        "coste_h": 24.0,
        "criterio": "el campo viaja por PromptResponse y los 2389 tests siguen verdes",
        "fecha": "ronda 101",
        "que_pasa_si_falla": (
            "la composicion sigue sin cablearse y su margen de 2,1453 puntos queda intacto"
        ),
        "dueno": "T43 · el contrato de generacion",
        "pide": "software",
    },
    {
        "deuda": "`versatilidad`: el segundo especialista",
        "item": "versatilidad",
        "detalle": (
            "0 de 2 categorias en siete rondas con un solo `Specialist`. R85 pide un segundo con "
            "nicho distinto"
        ),
        "coste_h": 8.0,
        "criterio": "2 de 2 categorias cubiertas con dos especialistas de nicho distinto",
        "fecha": "ronda 100, fase 3",
        "que_pasa_si_falla": "el unico cero cobrable se queda en cero y el minor no se paga",
        "dueno": "T74 · versatilidad-v100.py --mide",
        "pide": "software",
    },
    {
        "deuda": "los nodos fisicos",
        "item": "nodos_fisicos",
        "detalle": "3,3333 puntos sobre 5 de peso, con una sola maquina y ARM64 sin compilar",
        "coste_h": 16.0,
        "criterio": "una segunda maquina fisica responde a la puerta y el pool la declara",
        "fecha": "bloqueada: sin fecha hasta que haya hardware",
        "que_pasa_si_falla": (
            "el item se queda en 0,3333 y su margen en 3,3333, publicado como bloqueado"
        ),
        "dueno": "T82 · plan-v100.py --jetson",
        "pide": "maquina",
    },
    {
        "deuda": "`tokens_por_tarea`",
        "item": "tokens_por_tarea",
        "detalle": "1,8590 puntos, y compite con la calidad: bajar tokens puede bajar el acierto",
        "coste_h": 12.0,
        "criterio": "los tokens bajan sin que `calidad_del_banco` ni `robustez_en_dificil` bajen",
        "fecha": "ronda 100, fase 3",
        "que_pasa_si_falla": "se publica la bajada de calidad y el item no se toca",
        "dueno": "T72 · eficiencia-v100.py --tokens",
        "pide": "software",
    },
    {
        "deuda": "el banco compuesto",
        "item": "tareas_compuestas_resueltas",
        "detalle": (
            "3,9836 puntos de margen y 0,0041 de estado: el tejido acierta 1 de 244 tareas "
            "compuestas"
        ),
        "coste_h": 40.0,
        "criterio": (
            "un banco nuevo con piezas que ninguna celula sola resuelve, sellado antes de medir "
            "(R72, R116)"
        ),
        "fecha": "rondas 101 a 102",
        "que_pasa_si_falla": "el item nominal del minor sigue sin cobrarse y se publica el reparto",
        "dueno": "T75 · eficiencia-v100.py --compuesto",
        "pide": "banco",
    },
    {
        "deuda": "`ttft_p50` y `streaming_first`",
        "item": "ttft_p50",
        "detalle": (
            "el item `ttft_p50` vale 0,3571 por si solo; `streaming_first` vale 0,2313 aparte y "
            "suman 0,5884. Esta fila declara solo el margen de `ttft_p50`, que es el que su "
            "comando mueve"
        ),
        "coste_h": 6.0,
        "criterio": "el primer token baja por debajo de la delta minima detectable, con su backend",
        "fecha": "ronda 100, fase 3",
        "que_pasa_si_falla": "un movimiento menor que 30,4 ms no se afirma (R126)",
        "dueno": "T73 · eficiencia-v100.py --ttft",
        "pide": "software",
    },
    {
        "deuda": "el banco de cobertura y coste",
        "item": "cobertura_coste",
        "detalle": (
            "4,0000 puntos de margen que **no existen**: ninguna categoria del banco paga el coste "
            "de componer"
        ),
        "coste_h": 60.0,
        "criterio": "una categoria del banco donde componer salga mas barato que no componer",
        "fecha": "sin fecha: es un cero por construccion",
        "que_pasa_si_falla": "sigue en cero y el techo alcanzable no lo cuenta",
        "dueno": "T56 · la deuda en un solo sitio",
        "pide": "banco",
    },
    {
        "deuda": "el arnes de medida",
        "item": None,
        "detalle": "no puntua: es el instrumento con el que se medira el despliegue multi-nodo",
        "coste_h": 8.0,
        "criterio": "el arnes publica su cuello con la utilizacion al lado (R191)",
        "fecha": "ronda 100, fase 3",
        "que_pasa_si_falla": "se sigue llamando cuello a lo que no se ha medido",
        "dueno": "T46 · arnes-v100.py --mide",
        "pide": "software",
    },
]


def _formula() -> dict[str, Any]:
    """The live formula: one execution, no cache, no table of remembered numbers."""
    hecho = subprocess.run(
        [PY, "-X", "utf8", "scripts/compute-capacity.py", "--json"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if hecho.returncode != 0:
        raise SystemExit(f"compute-capacity fallo: {hecho.stderr[:300]}")
    return json.loads(hecho.stdout)


def tabla() -> dict[str, Any]:
    """The debt, ordered by the criterion fixed above, with the five fields of R174."""
    datos = _formula()
    margenes = {str(i["clave"]): round(float(i["margen"]), 4) for i in datos["items"]}
    filas: list[dict[str, Any]] = []
    for deuda in DEUDAS:
        margen = margenes.get(str(deuda["item"]), 0.0) if deuda["item"] else 0.0
        coste = float(deuda["coste_h"])
        filas.append(
            {
                **deuda,
                "margen_puntos": margen,
                "margen_por_hora": round(margen / coste, 4) if coste else 0.0,
            }
        )
    filas.sort(key=lambda f: -float(f["margen_por_hora"]))
    ceros = json.loads((EJ / "ceros-v100.json").read_text(encoding="utf-8"))
    alcanzable = float(ceros["techo_alcanzable"])
    return {
        "_about": (
            "R176 y R174: la deuda ordenada por margen por hora, con el criterio escrito antes, y "
            "cada fila con sus cinco campos. El techo alcanzable va aparte del bruto"
        ),
        "_generated_by": "python scripts/deuda-v100.py --tabla",
        "ronda": 100,
        "tickets": ["T52", "T57"],
        "generaciones": 0,
        "criterio_del_orden": CRITERIO_DEL_ORDEN,
        "capacidad_actual": datos["capacidad"],
        "techo_bruto": ceros["techo_total"],
        "techo_alcanzable": alcanzable,
        "por_que_dos_techos": (
            "el bruto es 100 menos la capacidad; el alcanzable descuenta los ceros que no pueden "
            "moverse. Publicar solo el bruto engorda el objetivo (R190)"
        ),
        "filas": filas,
        "cuantas": len(filas),
        "la_primera_por_margen_por_hora": filas[0]["deuda"] if filas else None,
        "la_que_mas_puntos_vale": max(filas, key=lambda f: f["margen_puntos"])["deuda"],
        "lo_que_el_orden_dice_y_lo_que_no": (
            "el orden dice por donde empezar con el coste declarado; no dice que el primero baste "
            "para pagar el minor. Sumar los margenes de las filas no da el techo: los items "
            "comparten banco y tocar uno mueve otro"
        ),
    }


def queda() -> int:
    """What is left against R38, with both ceilings named."""
    datos = _formula()
    capacidad = float(datos["capacidad"])
    objetivo = 70.92
    base = 68.92
    alcanzado = round(capacidad - base, 4)
    falta_para_r38 = round(2.0 - alcanzado, 4)
    falta_para_objetivo = round(objetivo - capacidad, 4)
    print(f"  . capacidad actual {capacidad}")
    print(f"  . cobrado sobre la base de R38 ({base}): {alcanzado} de los 2,00 que pide R38")
    print(f"  . falta para R38: {falta_para_r38} puntos")
    print(f"  . falta para el objetivo {objetivo}: {falta_para_objetivo} puntos")
    if falta_para_r38 > 0:
        print("  . R38 NO se ha pagado: no hay minor, y el release de esta ronda es parche")
    else:
        print("  . R38 pagado: el minor esta justificado")
    return 0


def objetivo() -> int:
    """The target and the item that names it, printed with its own arithmetic."""
    datos = _formula()
    capacidad = float(datos["capacidad"])
    margenes = {str(i["clave"]): round(float(i["margen"]), 4) for i in datos["items"]}
    falta = round(70.92 - capacidad, 4)
    print(f"  . capacidad {capacidad} · objetivo 70,92 · faltan {falta}")
    print(
        f"  . el item nombrado para llegar: `versatilidad`, margen {margenes.get('versatilidad')}"
    )
    if margenes.get("versatilidad", 0) >= falta:
        print("  . y su margen alcanza: un solo item paga el objetivo")
    else:
        print("  . y su margen NO alcanza: hacen falta dos")
    return 0


def main(argv: list[str] | None = None) -> int:
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tabla", action="store_true")
    parser.add_argument("--queda", action="store_true")
    parser.add_argument("--objetivo", action="store_true")
    args = parser.parse_args(argv)
    if args.queda:
        return queda()
    if args.objetivo:
        return objetivo()
    if args.tabla:
        documento = tabla()
        SALIDA.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        for fila in documento["filas"]:
            print(
                f"  . {fila['margen_por_hora']:>7.4f} pts/h  "
                f"{fila['margen_puntos']:>7.4f} pts  {fila['coste_h']:>5.1f} h  "
                f"{fila['deuda']}"
            )
        print(f"  . {documento['cuantas']} deudas · escrito {SALIDA.relative_to(RAIZ)}")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
