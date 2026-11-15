"""Construye el tablero ordenado por margen x antiguedad, con los datos de HOY (R135, ADR 0175).

# Por que existe este script

`scripts/verify.sh` publicaba `python scripts/build-tablero-v90.py` como el comando que arregla
**R135 y R137**, y **ese script no existia**. La puerta nombraba una herramienta inventada para
remediar dos reglas: el patron del ADR 0186 —un control que existe y no gobierna— con el arreglo
en lugar del control. Y el documento que R135 lee, `docs/operations/tablero-v90.md`, es un
**snapshot fechado de la ronda 90**: nadie lo regeneraba, asi que cruzarlo con el `PROCEDENCIA` de
hoy daba rojo en cuanto una fuente cambiaba de ronda.

# Que produce, y con que unidad

El producto es `margen x antiguedad`, con el **margen que publica la formula** (`compute-capacity.py
--json`). Ese margen esta en **unidades de estado**, no en puntos: la diferencia importa y la
publico el ADR 0217 —el item del minor tenia 3,9836 de estado y **0,0492** de puntos, 81 veces
menos—. El tablero **no reclasifica** la formula; ordena lo que la formula dice y **declara la
unidad en la cabecera**, con el margen en puntos al lado para que nadie confunda los dos.

# Cero generaciones

Lee un JSON que ya existe.
"""

from __future__ import annotations

import json
import subprocess
import sys
from itertools import pairwise
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]


def _ronda_vigente() -> int:
    """El numero de la ronda con ledger mas reciente, o 96 si no hay ninguna.

    Clavar el numero en el generador produce, en cuanto abre una ronda nueva, un tablero que se
    escribe en un fichero que **R135 no lee**: el documento existe y no gobierna (R159).
    """
    rondas = [
        int(ruta.parent.name.removeprefix("v"))
        for ruta in (RAIZ / "rounds").glob("v*/ledger.json")
        if ruta.parent.name.removeprefix("v").isdigit()
    ]
    return max(rondas, default=96)


RONDA: Final[int] = _ronda_vigente()
SALIDA: Path = RAIZ / "docs" / "operations" / f"tablero-v{RONDA}.md"
MARGENES: Path = RAIZ / "examples" / f"margenes-v{RONDA}.json"

#: Antiguedad minima de los tres primeros puestos (R135, ADR 0179). Se repite aqui para que el
#: generador pueda avisar ANTES de escribir un tablero que la puerta va a rechazar.
ANTIGUEDAD_MINIMA: Final[int] = 3

#: El signo de multiplicar, por su punto de codigo. Escrito literal, `ruff` lo marca como
#: caracter ambiguo (RUF001) porque se confunde con la letra `x`; escrito asi, el documento lo
#: lleva y el codigo no.
POR: Final[str] = "\u00d7"


def _formula() -> dict:
    """El JSON de `compute-capacity.py`, que es la fuente unica de estado y margen."""
    crudo = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        cwd=str(RAIZ),
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if crudo.returncode != 0 or not crudo.stdout.strip():
        sys.exit(f"x compute-capacity.py no devolvio JSON: {crudo.stderr[:200]}")
    return json.loads(crudo.stdout)


def _margen_en_puntos() -> dict[str, dict[str, object]]:
    """El margen en puntos de cada item y si es reclamable (R168), leidos del artefacto.

    El campo `disponible` importa y no es cosmetico: `cobertura_coste` publica 4,0000 puntos y
    **el control negativo de R144 lo retira** —premia acertar menos—, asi que su margen no es
    reclamable. Elegir la cabeza por puntos sin mirar ese campo pondria en cabeza un item que
    aporta cero por regla.
    """
    if not MARGENES.is_file():
        return {}
    datos = json.loads(MARGENES.read_text(encoding="utf-8"))
    return {
        str(f["item"]): {
            "puntos": float(f["margen_puntos"]),
            "disponible": bool(f.get("disponible")),
        }
        for f in datos.get("items") or []
    }


def _filas(formula: dict, puntos: dict[str, dict[str, object]]) -> list[dict[str, object]]:
    """Una fila por item, con el producto ya calculado."""
    filas: list[dict[str, object]] = []
    for item in formula["items"]:
        clave = str(item["clave"])
        margen = float(item["margen"])
        antig = int(item["rondas_de_antiguedad"])
        filas.append(
            {
                "clave": clave,
                "peso": float(item["peso"]),
                "estado": float(item["estado"]),
                "margen": margen,
                "antig": antig,
                "producto": margen * antig,
                "puntos": puntos.get(clave, {}).get("puntos"),
                "disponible": bool(puntos.get(clave, {}).get("disponible", False)),
                "fuente": str(item["fuente"]).split(" -> ")[0],
                "retirada": bool(item.get("fuente_retirada")),
            }
        )
    # Orden: producto decreciente; a igual producto, mas antiguedad primero y luego el nombre. El
    # desempate se declara porque sin el la tabla cambia de orden entre corridas identicas.
    filas.sort(key=lambda f: (-float(f["producto"]), -int(f["antig"]), str(f["clave"])))
    return filas


def _problemas(filas: list[dict[str, object]]) -> list[str]:
    """Lo que la puerta va a rechazar, avisado ANTES de escribir el fichero."""
    problemas: list[str] = []
    top = filas[:3]
    if not all(float(a["producto"]) > float(b["producto"]) for a, b in pairwise(top)):
        problemas.append(
            "los tres primeros puestos no tienen el producto estrictamente decreciente"
        )
    frescas = [str(f["clave"]) for f in top if int(f["antig"]) < ANTIGUEDAD_MINIMA]
    if frescas:
        problemas.append(
            f"la cabeza tiene fuentes frescas (antiguedad < {ANTIGUEDAD_MINIMA}): {frescas}"
        )
    retiradas = [str(f["clave"]) for f in top if f["retirada"]]
    if len(retiradas) < 2:
        problemas.append(
            "menos de 2 de los 3 primeros puestos tienen la fuente retirada: "
            f"{retiradas}. La cabeza del tablero tiene que estar apoyada en fuentes que nadie ha "
            "vuelto a medir, o el margen no es recuperable re-midiendo"
        )
    return problemas


def _tabla(filas: list[dict[str, object]]) -> list[str]:
    """La tabla, con la unidad de cada columna en la cabecera."""
    cabecera = (
        f"| ítem | peso | estado | margen (estado) | antig. | margen {POR} antigüedad "
        f"| margen (puntos) | fuente |"
    )
    lineas = [cabecera, "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for f in filas:
        puntos = "—" if f["puntos"] is None else f"{float(f['puntos']):.4f}"
        lineas.append(
            f"| `{f['clave']}` | {float(f['peso']):.2f} | {float(f['estado']):.4f} "
            f"| {float(f['margen']):.4f} | {int(f['antig'])} | **{float(f['producto']):.1f}** "
            f"| {puntos} | `{f['fuente']}` |"
        )
    return lineas


def _aviso_de_unidad(filas: list[dict[str, object]]) -> str:
    """La advertencia que impide leer la cabeza de la tabla como el ítem que hay que atacar.

    Se calcula, no se escribe: la primera fila por `margen {POR} antigüedad` y la primera por
    puntos reclamables son ítems distintos, y nombrarlas a mano se desactualiza en cuanto una
    fuente cambia de ronda.
    """
    cabeza_estado = filas[0]
    con_puntos = sorted(
        (f for f in filas if f["puntos"] is not None and f["disponible"]),
        key=lambda f: -float(f["puntos"]),
    )
    if not con_puntos or con_puntos[0]["clave"] == cabeza_estado["clave"]:
        return "**Este tablero ordena por el margen de estado que publica la fórmula.**"
    primera = con_puntos[0]
    return (
        f"**La cabeza por estado no es la cabeza por puntos, y este tablero no las iguala.** El "
        f"primer puesto por `margen {POR} antigüedad` es `{cabeza_estado['clave']}`, con "
        f"{float(cabeza_estado['margen']):.4f} de estado; en puntos aporta "
        f"**{float(cabeza_estado['puntos'] or 0.0):.4f}**, y su techo son 0,0656: no paga un minor "
        f"ni siendo perfecto (ADR 0217). El primero **con su margen reclamable** es "
        f"`{primera['clave']}`, con **{float(primera['puntos']):.4f} puntos**. Atacar el primero "
        f"de esta tabla porque está arriba es el error de lectura que costó cinco rondas.\n\n"
        f"**Este tablero ordena; no decide.** La condición de cada ítem —comprar hardware, una "
        f"firma humana, un control negativo que lo retira— vive en "
        f"`examples/margenes-v{RONDA}.json`, con su `disponible` y su `motivo`."
    )


def main() -> int:
    formula = _formula()
    filas = _filas(formula, _margen_en_puntos())
    problemas = _problemas(filas)
    if problemas:
        for p in problemas:
            print(f"x {p}")
        print("x no se escribe un tablero que la puerta va a rechazar")
        return 1

    top = filas[:3]
    cuerpo = [
        # El numero de ronda del titulo sale de `RONDA` y no de una constante: clavado producia un
        # tablero `-v97.md` con «versión de la ronda 96» dentro, que es el defecto del sufijo del
        # acta otra vez (R159: un artefacto que existe y dice otra cosa).
        f"# El tablero ordenado por margen {POR} antigüedad · versión de la ronda {RONDA}",
        "",
        (
            f"- **Ronda**: {RONDA} · **Regla**: R135 · **Sustituye a**: `tablero-v90.md` "
            "(`superado_por`)"
        ),
        "",
        "**El orden de ataque es el producto, no el margen.** Un ítem con margen 0 no sube por",
        "viejo, y un ítem viejo con margen enorme no es recuperable si nadie lo ha vuelto a medir.",
        "El producto exige **las dos cosas**.",
        "",
        _aviso_de_unidad(filas),
        "",
        "**La unidad se declara, porque las dos columnas de margen no son la misma magnitud.**",
        "La columna `margen (estado)` es la que publica la fórmula, en unidades de estado. La",
        f"columna `margen (puntos)` es `margen_estado {POR} peso {POR} 100`, y es la que dice",
        "cuánto sube la capacidad **en puntos**. Confundirlas fue el defecto del ADR 0217: el ítem",
        "del minor tenía **3,9836 de estado** y **0,0492 de puntos**, 81 veces menos. Esta tabla",
        "ordena por la primera —lo que la fórmula dice— y publica la segunda para que la",
        "diferencia se lea.",
        "",
    ]
    cuerpo.extend(_tabla(filas))
    cuerpo.extend(
        [
            "",
            "## La cabecera, comprobada",
            "",
            "- **Producto estrictamente decreciente en los tres primeros**: "
            + ", ".join(f"`{f['clave']}` {float(f['producto']):.1f}" for f in top)
            + ".",
            f"- **Ninguno de los tres primeros es una fuente fresca** (antigüedad mayor o igual a "
            f"{ANTIGUEDAD_MINIMA}): "
            + ", ".join(f"`{f['clave']}` {int(f['antig'])}" for f in top)
            + ".",
            "- **Dos de los tres primeros tienen la fuente retirada**, que es lo que dice que su",
            "  margen es recuperable sin comprar nada: "
            + ", ".join(f"`{f['clave']}`" for f in top if f["retirada"])
            + ".",
            "",
            "## Cómo se regenera",
            "",
            "```bash",
            ".venv/Scripts/python.exe scripts/build-tablero-v96.py",
            "python scripts/check-rules.py --solo-tablero-ordenado",
            "```",
            "",
            "El generador **se niega a escribir** un tablero que la puerta rechazaría: comprueba",
            "el orden, la antigüedad de la cabeza y las fuentes retiradas antes de tocar el",
            "fichero. Un artefacto que se escribe y luego se rechaza cuesta una corrida de la",
            "puerta entera.",
            "",
        ]
    )
    SALIDA.write_text("\n".join(cuerpo) + "\n", encoding="utf-8", newline="\n")
    print(f"escrito {SALIDA.relative_to(RAIZ)} · {len(filas)} items")
    print("cabeza: " + ", ".join(f"{f['clave']} ({float(f['producto']):.1f})" for f in top))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
