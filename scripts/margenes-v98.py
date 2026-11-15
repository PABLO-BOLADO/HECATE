#!/usr/bin/env python3
"""Los 25 items de la formula con su margen, su techo, su unidad y su disponibilidad (R135, R168).

# Por que existe

El T16 del prompt 98 pide `margenes-v98.json` con **los 25 items, su margen y su disponibilidad**.
El motor de capacidad ya calcula el margen de cada item; lo que falta es la columna que decide: **si
el margen esta disponible o no**, y por que.

# La distincion que este artefacto publica, y que la ronda 95 confundio

| columna | que significa |
| --- | --- |
| `margen_puntos` | lo que el item puede subir hasta **su techo**, en puntos de capacidad |
| `techo_puntos` | el maximo alcanzable del item, en puntos |
| `margen_estado` | `techo_estado - estado`, en unidades de estado (0 a 1) |
| `techo_estado` | el maximo alcanzable del item, en estado |

**Un margen sin su unidad se lee como el numero que hace falta.** La ronda 95 publico `3,9836` para
`tareas_compuestas_resueltas` donde su techo real eran `0,0656` puntos: el 3,9836 suponia un estado
objetivo de 1,000 que ese item no alcanza porque tiene rampa. R168 existe por eso, y este artefacto
publica **las cuatro** columnas y `tiene_rampa` para que la confusion no se pueda repetir.

Uso::

    .venv/Scripts/python.exe scripts/margenes-v98.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "examples" / "margenes-v98.json"

#: El techo de estado de los items con rampa. Se copia del artefacto de la ronda 96 y se contrasta
#: contra `compute-capacity.py`: un item con rampa no llega a 1,00, asi que su techo en puntos no
#: es `peso x 100`. Sin esto, el margen se calcula contra 1,00 y sale 81 veces mas grande.
TECHOS_DE_RAMPA: dict[str, float] = {
    "tareas_compuestas_resueltas": 0.016393,
}

#: Lo que el sistema NO puede cobrar esta ronda, con el motivo. Se declara **aqui** y el script
#: aborta si un item retirado aparece disponible: un motivo inventado es una promesa sin medir.
NO_DISPONIBLE: dict[str, str] = {
    "nodos_fisicos": "360 USD y la decision del titular (ADR 0061, condicion B)",
    "versatilidad": "0 de 2 categorias ganadas en ocho rondas",
    "cobertura_de_categorias": "exige la firma de una persona (R125)",
    "tareas_compuestas_resueltas": (
        "techo 0,0656 puntos: no paga un minor ni siendo perfecto (R168)"
    ),
    "latencia_p50": "saturado en 1,00: no le queda margen",
    "cobertura_coste": "fuera de la formula por su control (R144)",
    "coherencia": "fuera de la formula por su control (R121)",
    "capacidad_solo_tejido": "necesita 19 de 22, no 18, tras la errata de T13",
    "acierto_del_banco": "su control negativo no lo sostiene: el banco lo resuelve la celula sola",
    "robustez_en_dificil": "su fuente no se ha vuelto a medir y el margen puede no ser real",
    "calibracion": "exige 140 generaciones que el presupuesto reserva a la fase 6",
}


def _capacidad() -> dict[str, Any]:
    """El JSON del motor de capacidad, ejecutado sobre el arbol."""
    salida = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(RAIZ),
        check=True,
    ).stdout
    return json.loads(salida)


def _fila(item: dict[str, Any]) -> dict[str, Any]:
    """Una fila del artefacto, con el techo y la unidad de cada margen."""
    clave = str(item.get("clave") or "?")
    peso = float(item.get("peso") or 0)
    estado = float(item.get("estado") or 0)
    retirado = bool(item.get("fuente_retirada"))
    motivo = NO_DISPONIBLE.get(clave, "")

    techo_estado = TECHOS_DE_RAMPA.get(clave, 1.0)
    tiene_rampa = clave in TECHOS_DE_RAMPA
    # El margen se mide contra el techo, no contra 1,00. Es la diferencia entre 3,9836 y 0,0492.
    margen_estado = max(0.0, techo_estado - estado)

    return {
        "item": clave,
        "dimension": item.get("dimension"),
        "unidad": item.get("unidad"),
        "peso": peso,
        "estado": estado,
        "margen_estado": round(margen_estado, 6),
        "techo_estado": techo_estado,
        "margen_puntos": round(peso * margen_estado * 100, 6),
        "techo_puntos": round(peso * techo_estado * 100, 6),
        "aporta_puntos": round(peso * estado * 100, 4),
        "la_formula_lo_cobra_hoy": not retirado,
        "tiene_rampa": tiene_rampa,
        "el_margen_publicado_por_la_formula": round(float(item.get("margen") or 0), 4),
        "fuente": item.get("fuente"),
        "rondas_de_antiguedad": item.get("rondas_de_antiguedad"),
        "fuente_retirada": retirado,
        "disponible": not motivo and not retirado,
        "motivo": motivo or (str(item.get("fuente_retirada_motivo") or "") if retirado else ""),
    }


def main() -> int:
    datos = _capacidad()
    filas = [_fila(item) for item in datos["items"]]

    problemas = [
        f"{f['item']}: retirado y marcado disponible a la vez"
        for f in filas
        if f["fuente_retirada"] and f["disponible"]
    ]
    problemas.extend(
        f"{f['item']}: margen_puntos {f['margen_puntos']} > techo_puntos {f['techo_puntos']}"
        for f in filas
        if float(f["margen_puntos"]) > float(f["techo_puntos"])
    )
    if problemas:
        for p in problemas:
            print(f"  x {p}", file=sys.stderr)
        return 1

    ordenadas = sorted(filas, key=lambda f: -float(f["margen_puntos"]))
    for posicion, fila in enumerate(ordenadas, start=1):
        fila["orden_por_margen_puntos"] = posicion

    disponibles = [f for f in filas if f["disponible"]]
    margen_disponible = round(sum(float(f["margen_puntos"]) for f in disponibles), 4)
    documento: dict[str, Any] = {
        "generado_por": "scripts/margenes-v98.py",
        "ronda": 98,
        "regla": "R135, R147, R168 · el margen con su unidad y contra su techo",
        "generaciones": 0,
        "medido": True,
        "capacidad": float(datos["capacidad"]),
        "items": filas,
        "orden_por_margen_puntos": [f["item"] for f in ordenadas],
        "recuento": {
            "items": len(filas),
            "disponibles": len(disponibles),
            "no_disponibles": len(filas) - len(disponibles),
            "margen_puntos_disponible": margen_disponible,
        },
        "que_significa_disponible": (
            "que el sistema puede cobrarlo esta ronda con lo que tiene. Un item retirado de la "
            "formula, uno saturado en su techo y uno que exige una persona o una compra no lo son, "
            "y su motivo va escrito en cada fila"
        ),
        "unidad": (
            "`margen_puntos` es lo que el item aportaria si su estado llegara a **su techo**, en "
            "puntos. `margen_estado` es `techo_estado - estado` y **no** se puede usar como el de "
            "puntos: confundirlos es el defecto de la ronda 95, donde 3,9836 se leyo donde el "
            "techo era 0,0656 (R168). `el_margen_publicado_por_la_formula` va al lado para que la "
            "diferencia se vea"
        ),
        "el_item_del_minor": (
            "`capacidad_solo_tejido`: con la errata de T13 necesita 19 de 22, no 18. Su margen son "
            "3,0000 puntos y su resolucion 0,2727 por paso, asi que necesitan once pasos"
        ),
        "lo_que_no_dice": (
            "no dice que cobrar todos los disponibles cruce R38: el margen disponible son "
            f"{margen_disponible} puntos brutos y varios de esos items no se pueden mover a la vez"
        ),
    }

    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {SALIDA.relative_to(RAIZ).as_posix()}")
    print(f"  {len(filas)} items · {len(disponibles)} disponibles · capacidad {datos['capacidad']}")
    print(f"  margen disponible: {margen_disponible:.4f} puntos")
    for fila in ordenadas[:8]:
        marca = "si" if fila["disponible"] else "no"
        print(
            f"  {marca:>2} {fila['item']:32} {fila['margen_puntos']:>8.4f} puntos "
            f"(techo {fila['techo_puntos']:>7.4f})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
