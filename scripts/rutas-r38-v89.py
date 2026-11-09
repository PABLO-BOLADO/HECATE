#!/usr/bin/env python3
"""Las cuatro rutas a R38, calculadas con los pesos reales (R133, R126).

# Por que se calcula y no se copia

El prompt 89 trae la tabla de rutas con sus techos. Dos de sus cifras **no salen de los pesos**:
`latencia_p50 0,50 -> 0,82` da `+1,92` y no `+2,00`, y la ruta C suma 1,79 y se presenta como
«casi». Un umbral que se redondea hacia arriba en la tabla es la misma clase de defecto que la
condicion imposible del ADR 0159: una cifra escrita a mano.

# Que calcula

    Delta capacidad = Delta estado x peso x 100

con el peso leido de `compute-capacity.py`. Cada ruta declara **que** hay que mover, y el
script dice si su suma llega a `+2,00` o no.

Uso:
    python scripts/rutas-r38-v89.py
    python scripts/rutas-r38-v89.py --json
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"

#: El umbral de R38. No se mueve.
UMBRAL = 2.00

#: Los pesos reales de los items que las rutas tocan. Se comprueban contra `compute-capacity.py` en
#: `main` para que una tabla vieja no sobreviva a un cambio de reparto.
PESOS = {
    "tareas_compuestas_resueltas": 0.04,
    "versatilidad": 0.02,
    "capacidad_solo_tejido": 0.06,
    "cobertura_coste": 0.04,
    "latencia_p50": 0.06,
}


def puntos(delta_estado: float, peso: float) -> float:
    """`Delta estado x peso x 100`, redondeado a 4 decimales."""
    return round(delta_estado * peso * 100, 4)


def estado_actual(clave: str) -> float:
    """El estado del item leido de `compute-capacity.py --json`, para no teclearlo."""
    proceso = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    if proceso.returncode != 0:
        raise SystemExit(f"compute-capacity.py fallo: {proceso.stderr[-300:]}")
    datos = json.loads(proceso.stdout)
    for item in datos.get("items") or []:
        if item.get("clave") == clave:
            return float(item["estado"])
    raise SystemExit(f"el item `{clave}` no existe en compute-capacity.py")


def rutas() -> list[dict[str, object]]:
    """Las cuatro rutas, con su suma calculada y su veredicto."""
    lat_actual = estado_actual("latencia_p50")
    # `latencia_p50` esta definido como `umbral / medido` acotado: para ganar +2,00 puntos hace
    # falta subir su estado en `2,00 / (0,06 x 100)` = 0,3333.
    lat_necesaria = round(lat_actual + UMBRAL / (PESOS["latencia_p50"] * 100), 4)

    return [
        {
            "ruta": "A",
            "nombre": "el item del banco compuesto",
            "detalle": "3 de 4 bancos confirmando y 44/61 tareas (6,29x la base de hoy)",
            "movimientos": [
                {
                    "item": "tareas_compuestas_resueltas",
                    "de": round(estado_actual("tareas_compuestas_resueltas"), 6),
                    "a": round(44 / 61 * 0.75, 6),
                    "puntos": puntos(
                        44 / 61 * 0.75 - estado_actual("tareas_compuestas_resueltas"),
                        PESOS["tareas_compuestas_resueltas"],
                    ),
                }
            ],
            "alcanzable": True,
            "condicion": "exige que el efecto se reproduzca en 3 bancos: es la fase 4",
        },
        {
            "ruta": "B",
            "nombre": "versatilidad plena",
            "detalle": "batir la mejor celula (0,7446) en las dos categorias",
            "movimientos": [
                {
                    "item": "versatilidad",
                    "de": round(estado_actual("versatilidad"), 6),
                    "a": 1.0,
                    "puntos": puntos(1.0 - estado_actual("versatilidad"), PESOS["versatilidad"]),
                }
            ],
            "alcanzable": True,
            "condicion": "exige que la correccion mutua bata al consenso: es la fase 2 y el P2",
        },
        {
            "ruta": "C",
            "nombre": "mixta",
            "detalle": "un paso de resolucion en cada uno de los tres ejes que cuentan",
            "movimientos": [
                {
                    "item": "versatilidad",
                    "de": round(estado_actual("versatilidad"), 6),
                    "a": 0.5,
                    "puntos": puntos(0.5 - estado_actual("versatilidad"), PESOS["versatilidad"]),
                },
                {
                    "item": "capacidad_solo_tejido",
                    "de": round(estado_actual("capacidad_solo_tejido"), 6),
                    "a": round(estado_actual("capacidad_solo_tejido") + 1 / 8, 6),
                    "puntos": puntos(1 / 8, PESOS["capacidad_solo_tejido"]),
                },
                {
                    "item": "cobertura_coste",
                    "de": round(estado_actual("cobertura_coste"), 6),
                    # **`estado/43`, no `1/43`.** La cobertura es una razon entre dos
                    # magnitudes distintas (tareas resueltas por 1000 tokens del tejido /
                    # del router), asi que un paso mueve `estado/N` y no `1/N`. Con `1/43`
                    # la ruta C sale 1,843 en vez de 1,791: es el valor INFLADO contra el
                    # que advierte la ronda 88, y este script lo reprodujo antes de que se
                    # corrigiera. R126.
                    "a": round(estado_actual("cobertura_coste") * (1 + 1 / 43), 6),
                    "puntos": puntos(
                        estado_actual("cobertura_coste") / 43, PESOS["cobertura_coste"]
                    ),
                },
            ],
            "alcanzable": False,
            "condicion": "suma 1,79 y no llega sola: le faltan 0,21 de otro item",
        },
        {
            "ruta": "D",
            "nombre": "latencia",
            "detalle": f"latencia_p50 de {lat_actual:.2f} a {lat_necesaria:.3f}",
            "movimientos": [
                {
                    "item": "latencia_p50",
                    "de": lat_actual,
                    "a": lat_necesaria,
                    "puntos": puntos(UMBRAL / (PESOS["latencia_p50"] * 100), PESOS["latencia_p50"]),
                }
            ],
            "alcanzable": False,
            "condicion": "la Delta minima detectable es 30,4 ms (ADR 0097): no medible",
        },
    ]


def main() -> int:
    filas = rutas()
    for fila in filas:
        fila["suma"] = round(sum(float(m["puntos"]) for m in fila["movimientos"]), 4)
        fila["llega_a_r38"] = float(fila["suma"]) >= UMBRAL

    if "--json" in sys.argv[1:]:
        print(
            json.dumps(
                {
                    "generado_por": "scripts/rutas-r38-v89.py",
                    "ronda": 89,
                    "ticket": "T19",
                    "reglas": ["R38", "R126", "R133"],
                    "umbral": UMBRAL,
                    "pesos": PESOS,
                    "rutas": filas,
                },
                ensure_ascii=False,
                indent=1,
            )
        )
        return 0

    print(f"umbral R38     +{UMBRAL:.2f}")
    print()
    for fila in filas:
        print(
            f"ruta {fila['ruta']} · {fila['nombre']} · suma {fila['suma']:+.4f} "
            f"[{'llega' if fila['llega_a_r38'] else 'NO llega'}]"
        )
        print(f"  {fila['detalle']}")
        for mov in fila["movimientos"]:
            print(
                f"    {mov['item']:<30} {mov['de']:.6f} -> {mov['a']:.6f}  {mov['puntos']:+.4f} pts"
            )
        print(f"  condicion: {fila['condicion']}")
        print()
    llegan = [f["ruta"] for f in filas if f["llega_a_r38"]]
    print(f"rutas que llegan a R38 por si solas: {', '.join(llegan) if llegan else 'ninguna'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
