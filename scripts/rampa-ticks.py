#!/usr/bin/env python3
"""Rampa de `tareas_compuestas_resueltas`: la tabla se GENERA ejecutando la formula (R133).

# Por que existe

El ADR 0159 pidio que `tareas_compuestas_resueltas` pasara de `0,029` a `0,53` y que eso aportara
`+2,00` puntos de capacidad. **Era imposible** y nadie lo comprobo: el item vale

    valor = (tejido_resuelve / tareas) x (confirman / 4)

y con `base <= 1` por construccion, con 1 o 2 bancos el techo es `0,25` y `0,50`. La condicion se
escribio de memoria, sin ejecutar la funcion.

# Que publica

1. El **valor del item** con la base de hoy y con la base de cada escenario.
2. El **techo** del item si la base fuera 1 (el maximo fisico de `tejido_resuelve / tareas`).
3. La **base necesaria** para llegar al objetivo, resuelta de la ecuacion, y el minimo de tareas
   resueltas sobre el banco base que la satisface (un entero, no una fraccion de tarea).
4. Los **puntos de capacidad** que aporta cada escenario, con el peso real del item.

# Lo que NO hace

No decide. No elige. Publica la tabla y, si el objetivo es inalcanzable, lo dice con la aritmetica
al lado. La decision va en el ADR.

Uso:
    python scripts/rampa-ticks.py
    python scripts/rampa-ticks.py --objetivo 0.53 --json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"

#: El peso del item en la formula. Se lee del codigo, no se teclea: si cambia, la tabla lo sigue.
PESO = 0.04

#: El numero de bancos declarados en `BANCOS_COMPUESTOS`. Es el denominador de la confirmacion.
BANCOS = 4

#: El objetivo que el ADR 0159 publico sin comprobar.
OBJETIVO = 0.53

#: El primer banco declarado, que es el que da la base del item.
BANCO_BASE = "collective-intelligence-v78-p1.json"


def leer_base() -> tuple[int, int]:
    """`(tejido_resuelve, tareas)` del PRIMER banco declarado."""
    ruta = EJEMPLOS / BANCO_BASE
    if not ruta.is_file():
        raise SystemExit(f"falta {ruta}: sin banco base no hay rampa que calcular")
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return int(datos["tejido_resuelve"]), int(datos["tareas"])


def tareas_necesarias(base: float, total: int) -> int | None:
    """Tareas que hay que resolver para que `tareas/total >= base`. `None` si exige base > 1."""
    if base > 1.0:
        return None
    return math.ceil(base * total - 1e-12)


def tabla(objetivo: float) -> list[dict[str, object]]:
    """Las cuatro filas, calculadas. `k` es el numero de bancos que confirman."""
    resueltas, total = leer_base()
    base_hoy = resueltas / total
    filas: list[dict[str, object]] = []
    for k in range(1, BANCOS + 1):
        fraccion = k / BANCOS
        valor_hoy = base_hoy * fraccion
        base_necesaria = objetivo / fraccion
        tareas = tareas_necesarias(base_necesaria, total)
        filas.append(
            {
                "bancos_que_confirman": k,
                "fraccion": round(fraccion, 6),
                "valor_con_base_actual": round(valor_hoy, 6),
                "techo_si_base_1": round(fraccion, 6),
                "puntos_con_base_actual": round(valor_hoy * PESO * 100, 4),
                "puntos_en_el_techo": round(fraccion * PESO * 100, 4),
                "base_necesaria_para_objetivo": (
                    None if tareas is None else round(base_necesaria, 6)
                ),
                "tareas_necesarias": tareas,
                "alcanzable": tareas is not None,
            }
        )
    return filas


def _celda(valor: object) -> str:
    """`-` si es `None`: una celda vacia se lee como un cero y no lo es."""
    return "-" if valor is None else str(valor)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--objetivo", type=float, default=OBJETIVO, help="el valor al que se quiere llegar"
    )
    parser.add_argument("--json", action="store_true", help="imprime la tabla en JSON")
    args = parser.parse_args()

    resueltas, total = leer_base()
    filas = tabla(args.objetivo)

    if args.json:
        print(
            json.dumps(
                {
                    "banco_base": f"examples/{BANCO_BASE}",
                    "tejido_resuelve": resueltas,
                    "tareas": total,
                    "base_actual": round(resueltas / total, 6),
                    "banco_compuestos_declarados": BANCOS,
                    "peso_del_item": PESO,
                    "objetivo": args.objetivo,
                    "filas": filas,
                },
                ensure_ascii=False,
                indent=1,
            )
        )
        return 0

    print(f"banco base      examples/{BANCO_BASE}")
    print(f"base actual     {resueltas}/{total} = {resueltas / total:.6f}")
    print(f"bancos          {BANCOS} declarados en BANCOS_COMPUESTOS")
    print(f"peso del item   {PESO}  (1 punto de estado = {PESO * 100:.1f} puntos de capacidad)")
    print(f"objetivo        {args.objetivo}")
    print()
    cabecera = (
        f"{'k':>3} {'fraccion':>9} {'valor hoy':>10} {'techo b=1':>10} "
        f"{'pts hoy':>8} {'pts techo':>10} {'base nec.':>10} {'tareas':>7}  ?"
    )
    print(cabecera)
    for fila in filas:
        base_nec = _celda(
            None
            if fila["base_necesaria_para_objetivo"] is None
            else f"{fila['base_necesaria_para_objetivo']:.4f}"
        )
        marca = "si" if fila["alcanzable"] else "IMPOSIBLE"
        print(
            f"{fila['bancos_que_confirman']:>3} {fila['fraccion']:>9.4f} "
            f"{fila['valor_con_base_actual']:>10.6f} {fila['techo_si_base_1']:>10.4f} "
            f"{fila['puntos_con_base_actual']:>8.4f} {fila['puntos_en_el_techo']:>10.4f} "
            f"{base_nec:>10} {_celda(fila['tareas_necesarias']):>7}  {marca}"
        )
    print()
    imposibles = [str(f["bancos_que_confirman"]) for f in filas if not f["alcanzable"]]
    if imposibles:
        print(
            f"con {', '.join(imposibles)} banco(s) confirmando el objetivo {args.objetivo} es "
            "INALCANZABLE: exige base > 1 y la base es tejido_resuelve/tareas <= 1"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
