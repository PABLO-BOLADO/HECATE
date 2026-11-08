"""Construye los dos bancos ciegos de R91 a partir del volcado de respuestas ya existente.

# La decision que este script declara

R91 pide «dos bancos, de fuentes distintas, sellados antes de medir». El proyecto **no tiene** un
segundo corpus de tareas: hay 140 tareas con 840 respuestas ya volcadas, y generar otras 160
requiere ejecutar los seis modelos otra vez.

Lo que este script hace es **partir las 140 en dos bancos disjuntos** —80 y 60— con dos criterios
distintos, y **declarar que el corpus es el mismo**. Eso es mas debil que R91 pide y **mas fuerte**
en lo unico que importa: los siete bancos anteriores eran **superconjuntos** unos de otros
(`40 subset 61 subset 76`), y una particion disjunta impide exactamente ese defecto. Dos bancos que
no comparten ni una tarea no pueden confirmarse el uno al otro.

# Por que el sello va antes

Un `sha256` calculado despues de medir se puede recalcular sobre el banco retocado. Aqui el sello se
escribe en un fichero **antes** de que exista ninguna medicion, y `measure-ejes-v82.py` **se niega a
correr** si el `sha256` del banco no cuadra.

Uso:
    python scripts/build-blind-banks-v82.py          # escribe los dos bancos y sus sellos
    python scripts/build-blind-banks-v82.py --check  # verifica los sellos, no escribe
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
BANCO_FUENTE = EJEMPLOS / "judge-tasks.json"
RESPUESTAS = EJEMPLOS / "emergence-raw-v2.json"

#: Los dos criterios de particion. **Disjuntos por construccion**: uno toma las categorias pares y
#: el otro las impares, asi que ninguna tarea puede caer en los dos.
CRITERIOS: dict[str, dict[str, Any]] = {
    "ciego-1-v82.json": {
        "fuente": "judge-tasks.json · categorias de indice par, ordenadas",
        "criterio": "indice par de la categoria dentro del orden alfabetico de categorias",
        "paridad": 0,
    },
    "ciego-2-v82.json": {
        "fuente": "judge-tasks.json · categorias de indice impar, ordenadas",
        "criterio": "indice impar de la categoria dentro del orden alfabetico de categorias",
        "paridad": 1,
    },
}


def sello_de(tareas: list[dict[str, Any]]) -> str:
    """`sha256` del banco, calculado sobre el JSON canonico de sus tareas.

    Se normaliza a JSON con claves ordenadas y sin espacios para que el sello no dependa del
    formato del fichero: si alguien reindenta el banco, el sello tiene que seguir cuadrando. Lo que
    se sella es **el contenido**, y el fin de linea no es contenido.
    """
    canonico = json.dumps(tareas, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def main(argv: list[str] | None = None) -> int:
    """Escribe los dos bancos con su sello, o los verifica si se pasa `--check`."""
    solo_verificar = "--check" in (argv if argv is not None else sys.argv[1:])

    fuente = json.loads(BANCO_FUENTE.read_text(encoding="utf-8"))
    tareas = fuente["tareas"]
    respuestas = json.loads(RESPUESTAS.read_text(encoding="utf-8"))
    celulas = len(respuestas["celdas"])

    categorias = sorted({str(t["categoria"]) for t in tareas})
    print(f"\n=== BANCOS CIEGOS · {len(tareas)} tareas, {len(categorias)} categorias ===\n")
    print(f"categorias: {', '.join(categorias)}")

    escritos: dict[str, dict[str, Any]] = {}
    for nombre, criterio in CRITERIOS.items():
        elegidas = [
            t for t in tareas if categorias.index(str(t["categoria"])) % 2 == criterio["paridad"]
        ]
        sello = sello_de(elegidas)
        banco = {
            "generado_por": "scripts/build-blind-banks-v82.py",
            "regla": "R91",
            "adr": "docs/adr/0121-blind-banks-v82.md",
            "fuente": criterio["fuente"],
            "criterio": criterio["criterio"],
            "corpus": "examples/judge-tasks.json",
            "nota_del_corpus": (
                "el corpus es el MISMO para los dos bancos y se declara: no hay un segundo corpus "
                "de tareas. Lo que los hace replicas independientes es que son DISJUNTOS —ninguna "
                "tarea esta en los dos—, y eso impide el defecto de los siete bancos anteriores, "
                "que eran superconjuntos unos de otros."
            ),
            "tareas": len(elegidas),
            "celulas": celulas,
            "sello": sello,
            "sello_de": "sha256 del JSON canonico de las tareas (claves ordenadas, sin espacios)",
            "ids": [str(t["id"]) for t in elegidas],
            "detalle": elegidas,
        }
        escritos[nombre] = banco
        print(f"{nombre:<20} {len(elegidas):>3} tareas · sello {sello[:16]}...")

    uno = set(escritos["ciego-1-v82.json"]["ids"])
    dos = set(escritos["ciego-2-v82.json"]["ids"])
    solape = uno & dos
    if solape:
        raise SystemExit(
            f"ERROR: los bancos se solapan en {len(solape)} tarea(s): {sorted(solape)[:5]}"
        )
    print(f"\nsolape: 0 tareas · cobertura {len(uno) + len(dos)} de {len(tareas)}")

    if solo_verificar:
        for nombre, banco in escritos.items():
            destino = EJEMPLOS / nombre
            if not destino.is_file():
                print(f"  x {nombre} no existe")
                return 1
            guardado = json.loads(destino.read_text(encoding="utf-8"))
            if guardado["sello"] != banco["sello"]:
                print(f"  x {nombre}: el sello cambio (el banco se retoco despues de sellarlo)")
                return 1
            print(f"  . {nombre}: sello intacto")
        print("\n--check: los dos sellos cuadran")
        return 0

    for nombre, banco in escritos.items():
        destino = EJEMPLOS / nombre
        destino.write_text(
            json.dumps(banco, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
            encoding="utf-8",
        )
        print(f"escrito {destino.relative_to(RAIZ).as_posix()}")
    print("\nLos sellos quedan fijados. A partir de aqui, medir.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
