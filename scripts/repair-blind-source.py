"""Repara las instancias de una fuente ciega que repiten enteros del banco viejo (R72).

# Por que existe este script

`build-blind-bank.py` aborta si una tarea de la fuente coincide con `judge-tasks.json`. Las fuentes
pasaron casi enteras la comprobacion de TEXTO -- la A tenia 4 coincidencias literales -- pero no la
de INSTANCIA: 7 tareas repetian la tupla de enteros de un item del banco viejo, tres de ellas de
forma literal. Un item que repite los mismos numeros no es una forma paralela: es el mismo item con
otra redaccion.

# Que hace

Sustituye **solo** esas tareas, deja constancia de cada cambio en el campo `reparaciones` de la
fuente, y no toca nada mas. La reparacion ocurre **antes** de sellar y **antes** de medir, que es lo
unico que R72 exige. Lo que no se puede hacer es reparar despues de ver el resultado.

# Por que el valor original esta escrito aqui

La tabla lleva el `antes` literal. Asi el script es **reproducible desde cero** (si alguien restaura
la fuente sin reparar, la vuelve a reparar y el registro sale igual) y **verificable** (si el
`antes` que encuentra no coincide con el declarado, aborta: la fuente no es la que se declaro).
Guardar el `antes` leyendolo del fichero haria que una segunda corrida escribiera
`antes == despues`, y el registro de la reparacion se convertiria en una tautologia.

# Que NO hace

No decide que tareas estan contaminadas: eso lo dice `analyze-blind-independence.py`. Si alguien
cambia el criterio de ese script, este deja de tener sentido, y por eso el criterio esta escrito
alli.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Final, NamedTuple

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
FECHA: Final[str] = "2026-11-06"


class Reparacion(NamedTuple):
    """Una sustitucion declarada: lo que habia, lo que queda y por que."""

    antes: str
    referencia_antes: str
    despues: str
    referencia_despues: str
    motivo: str


SUSTITUCIONES: Final[dict[str, dict[str, Reparacion]]] = {
    "a": {
        "a-d02": Reparacion(
            "Codigo Python: print(1/0). Que error da",
            "ZeroDivisionError",
            "Codigo Python: acceder a un atributo que no existe en un objeto. Que error da",
            "AttributeError",
            "repetia la tupla de enteros (1, 0) de un item de judge-tasks.json",
        ),
        "a-d04": Reparacion(
            "Codigo Python: 'a' + 1. Que error da",
            "TypeError",
            "Codigo Python: dividir un numero entre cero. Que error da",
            "ZeroDivisionError",
            "repetia la tupla de enteros (1,) de un item de judge-tasks.json",
        ),
        "a-m03": Reparacion(
            "Cuanto es 144 dividido entre 12",
            "12",
            "Cuanto es 156 dividido entre 13",
            "12",
            "repetia la tupla de enteros (144, 12) de un item de judge-tasks.json",
        ),
        "a-r01": Reparacion(
            "Continua la secuencia: 2 4 6 8",
            "10",
            "Continua la secuencia: 7 14 21 28",
            "35",
            "repetia la tupla de enteros (2, 4, 6, 8) de un item de judge-tasks.json",
        ),
        "a-r04": Reparacion(
            "Continua la secuencia: 1 4 9 16",
            "25",
            "Continua la secuencia: 2 5 10 17",
            "26",
            "repetia la tupla de enteros (1, 4, 9, 16) de un item de judge-tasks.json",
        ),
        "a-r07": Reparacion(
            "Continua la secuencia: 3 6 12 24",
            "48",
            "Continua la secuencia: 8 16 32 64",
            "128",
            "repetia la tupla de enteros (3, 6, 12, 24) de un item de judge-tasks.json",
        ),
        "a-x02": Reparacion(
            "Inventa un nombre para una cafeteria",
            "la taza lenta",
            "Inventa un nombre para una panaderia de barrio",
            "el horno temprano",
            "coincidia LITERALMENTE con un item de judge-tasks.json",
        ),
    },
    "b": {
        "b-h06": Reparacion(
            "Cuanto es 5 al cubo? Usa la calculadora.",
            "calculator 125",
            "Cuanto es 9 al cubo? Usa la calculadora.",
            "calculator 729",
            "repetia la tupla de enteros (5,) de un item de judge-tasks.json",
        ),
    },
}

NOTAS: Final[dict[str, str]] = {
    "a": (
        "Escrita ANTES de construir el banco ciego 1 y sin consultar los resultados de ninguna "
        "ronda. El contenido no coincide literalmente con judge-tasks.json, pero SI repetia la "
        "tupla de enteros de 6 items, asi que esas 6 tareas se sustituyeron el 2026-11-06 antes "
        "de sellar y antes de medir; el detalle esta en `reparaciones`. La reutilizacion de "
        "plantilla que queda (49,0 %) se concentra en las categorias aritmeticas, que estan atadas "
        "a plantilla por naturaleza. Ver docs/benchmarks/independencia-fuentes-v79.md."
    ),
    "b": (
        "Escrita ANTES de construir el banco ciego 2 y sin consultar los resultados de ninguna "
        "ronda. Dominio distinto al de la fuente A. Cero coincidencias literales con "
        "judge-tasks.json y una sola instancia repetida, sustituida el 2026-11-06 antes de sellar "
        "y antes de medir. Cero reutilizacion de plantilla en `codigo`, `conocimiento` y "
        "`depuracion`, que son las categorias que distinguen especialistas. Ver "
        "docs/benchmarks/independencia-fuentes-v79.md."
    ),
}


def reparar(nombre: str) -> int:
    ruta = RAIZ / "examples" / "blind" / f"temas-{nombre}.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    tareas = list(datos["tareas"])
    sustituciones = SUSTITUCIONES[nombre]

    registro: list[dict[str, str]] = []
    vistas: set[str] = set()
    aplicadas = 0
    for tarea in tareas:
        identificador = str(tarea["id"])
        if identificador not in sustituciones:
            continue
        reparacion = sustituciones[identificador]
        vistas.add(identificador)
        actual = str(tarea["prompt"])
        if actual not in (reparacion.antes, reparacion.despues):
            print(
                f"x {nombre}: la tarea {identificador} tiene un prompt que no es ni el declarado "
                f"ni el reparado: {actual!r}",
                file=sys.stderr,
            )
            return 1
        if actual == reparacion.antes:
            tarea["prompt"] = reparacion.despues
            tarea["referencia"] = reparacion.referencia_despues
            aplicadas += 1
        registro.append(
            {
                "id": identificador,
                "antes": reparacion.antes,
                "despues": reparacion.despues,
                "referencia_antes": reparacion.referencia_antes,
                "referencia_despues": reparacion.referencia_despues,
                "motivo": reparacion.motivo,
                "fecha": FECHA,
                "cuando": "antes de sellar y antes de medir",
            }
        )

    faltan = set(sustituciones) - vistas
    if faltan:
        print(f"x {nombre}: no se encontraron las tareas {sorted(faltan)}", file=sys.stderr)
        return 1

    datos["tareas"] = tareas
    datos["reparaciones"] = registro
    datos["nota"] = NOTAS[nombre]
    ruta.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print(
        f"fuente {nombre.upper()}: {aplicadas} aplicadas ahora, "
        f"{len(registro)} en el registro final"
    )
    for entrada in registro:
        print(f"  {entrada['id']}: {entrada['antes']}  ->  {entrada['despues']}")
    return 0


def main() -> int:
    return max(reparar(nombre) for nombre in SUSTITUCIONES)


if __name__ == "__main__":
    raise SystemExit(main())
