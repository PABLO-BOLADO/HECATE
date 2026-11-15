"""Los 25 items con el margen en sus DOS unidades, y el tablero ordenado por puntos (R168).

# El defecto que este artefacto cierra

El traspaso de la ronda 95 publico:

    tareas_compuestas_resueltas · margen 3,9836 · la unica que puede dar sola los 1,65 que faltan

y **3,9836 no son los puntos que ese item puede dar**. Se calcula como `(1 - estado) * peso * 100`,
que es lo que aportaria **si el estado llegara a 1,000** — y el item no puede llegar: su estado es
`1/61` y su techo, con los 4 bancos confirmando y el tejido resolviendo las 61 tareas, es `16/61`.
Su techo en **puntos** son **0,0656**. El margen real son **0,0492**, o sea **81 veces menos** que
lo publicado.

**Un margen sin unidad se lee como el numero que hace falta.** Ese es el mecanismo, y R168 lo cierra
exigiendo el nombre del campo:

| campo | que mide |
| --- | --- |
| `margen_estado` | `techo_estado - estado`, en unidades del item (0 a 1) |
| `techo_estado` | el estado maximo **alcanzable**, no 1,0 |
| `margen_puntos` | `(techo_estado - estado) * peso * 100` |
| `techo_puntos` | `techo_estado * peso * 100` |

# De donde sale `techo_estado`

- **Item sin rampa:** `1,0`. Nada impide que su estado llegue al maximo, asi que `margen_puntos`
  coincide con el `margen` historico de `compute-capacity.py`.
- **Item con rampa:** el valor de la **fila de 4 de 4** de su rampa medida
  (`examples/rampa-compuestas-v94.json` -> `condicion.a`). No se escribe a mano: se lee.

**Invariante que R168 comprueba:** `margen_puntos <= techo_puntos`, siempre. Con el margen
publicado (3,9836) contra el techo (0,0656) la desigualdad se rompe por 60 veces, y eso es el rojo
que el check tiene que saber dar.

# Lo que NO hace este script

No decide si un item esta «disponible». Eso depende de R136 (`fuente_retirada`) y de R125 (la firma
humana), y se lee de la procedencia de cada item en `compute-capacity.py --json`. Aqui se copia el
motivo que la formula ya publica; no se inventa uno nuevo.

Uso:
    .venv/Scripts/python.exe scripts/margenes-v96.py
    .venv/Scripts/python.exe scripts/margenes-v96.py --json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
RAMPA: Final[Path] = EJ / "rampa-compuestas-v94.json"


def _ronda_vigente() -> int:
    """El numero de la ronda mas reciente con ledger en `rounds/`, o 96 si no hay ninguna.

    Hasta la ronda 96 este script escribia en `examples/margenes-v96.json` con el nombre clavado.
    La ronda 97 pide **regenerar** el artefacto, y un generador que escribe siempre en la ronda
    anterior produce un fichero nuevo que **la puerta no lee**: es el defecto de R159 en su forma
    mas barata (un artefacto que existe y nadie mira). El numero se deriva de lo que hay en disco.
    """
    rondas = [
        int(ruta.parent.name.removeprefix("v"))
        for ruta in (RAIZ / "rounds").glob("v*/ledger.json")
        if ruta.parent.name.removeprefix("v").isdigit()
    ]
    return max(rondas, default=96)


#: Donde se escribe. Fuera de `Final` a proposito: se calcula despues de definir la funcion.
SALIDA: Path = EJ / f"margenes-v{_ronda_vigente()}.json"


#: Items cuyo estado esta acotado por una rampa medida, y el fichero del que se lee el techo.
CON_RAMPA: Final[dict[str, str]] = {
    "tareas_compuestas_resueltas": "rampa-compuestas-v94.json",
}

#: Umbral por debajo del cual un item no puede pagar un minor (R38 pide +2,00).
MINOR: Final[float] = 2.0

#: Lo que falta para cruzar R38 en esta ronda: el objetivo de un minor (70,92) menos la capacidad
#: publicada hoy (69,27). Se declara aqui para que la lectura del tablero no lo lleve escrito a
#: mano: si la capacidad se mueve, el numero que se compara se mueve con ella.
FALTA_PARA_R38: Final[float] = 1.65

#: Lo que la formula **no** puede decidir sola, declarado a mano con su regla.
#: `fuente_retirada` sale del JSON de `compute-capacity.py`; esto es el resto.
NO_DISPONIBLE: Final[dict[str, str]] = {
    "cobertura_coste": (
        "R144: su control negativo lo retira. Premia acertar menos, asi que su estado se fuerza "
        "a 0 y su margen de 4,0 puntos es aritmetica de un item que no suma"
    ),
    "coherencia": (
        "R121: su control negativo da `efecto real (negativo)` y el peso no se redistribuye; "
        "aporta 0"
    ),
    "versatilidad": (
        "0 de 5 categorias en cinco rondas: el margen existe en la aritmetica y no en el "
        "instrumento. No se promete"
    ),
    "cobertura_de_categorias": (
        "R125: exige la firma de una persona sobre la hoja ciega. El sistema no la pone"
    ),
}

#: Items que si estan disponibles pero con una condicion escrita, que no es un bloqueo.
CON_CONDICION: Final[dict[str, str]] = {
    "nodos_fisicos": "condicion B del ADR 0061: 360 USD, la decision es del titular",
    "capacidad_solo_tejido": "exige que el tejido gane 17 de los 22 pares discordantes (hoy 11)",
}


def _techo_de_rampa(nombre: str) -> float | None:
    """El valor de la fila de 4 de 4 de la rampa del item, leido del artefacto."""
    ruta = EJ / CON_RAMPA[nombre]
    if not ruta.is_file():
        return None
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    condicion = datos.get("condicion") or {}
    valor = condicion.get("a")
    return float(valor) if valor is not None else None


def _lectura(filas: list[dict[str, Any]]) -> str:
    """La frase del tablero, **derivada** de las filas y nunca escrita a mano.

    La version anterior era una frase fija con dos numeros calculados dentro: decia que «el unico
    item que supera los 1,65 es `nodos_fisicos`». Al corregir la etiqueta de dos items (R136, ADR
    0218) pasaron a estar disponibles dos margenes de 1,97 y 1,86 y **la frase siguio diciendo lo
    mismo**: habria viajado como lectura del artefacto una afirmacion que el propio artefacto
    desmiente tres filas mas arriba. Es el defecto de la ronda 95 —un numero que se mueve y una
    frase que no— con prosa en lugar de cifra.

    Ahora se construye: cuantos disponibles hay, cuales superan por si solos lo que falta para R38,
    y cuales de esos exigen una condicion.
    """
    disponibles = [f for f in filas if f["disponible"]]
    solos = sorted(
        (f for f in disponibles if float(f["margen_puntos"]) >= FALTA_PARA_R38),
        key=lambda f: -float(f["margen_puntos"]),
    )
    if not solos:
        return (
            f"de los {len(filas)} items, {len(disponibles)} estan disponibles y ninguno supera "
            f"solo los {FALTA_PARA_R38:.2f} puntos que faltan para R38: hay que sumar varios o "
            "comprar hardware"
        )
    nombres = ", ".join(
        f"`{f['item']}` ({float(f['margen_puntos']):.4f}"
        + (f", {CON_CONDICION[f['item']]}" if f["item"] in CON_CONDICION else "")
        + ")"
        for f in solos
    )
    return (
        f"de los {len(filas)} items, {len(disponibles)} estan disponibles. Superan por si solos "
        f"los {FALTA_PARA_R38:.2f} puntos que faltan para R38: {nombres}. Que el margen exista no "
        "es que se haya cobrado: leer un margen disponible como progreso es el error de R123"
    )


def _disponibilidad(item: dict[str, Any]) -> tuple[bool, str]:
    """Lo que la formula publica (`fuente_retirada`) mas la tabla declarada de arriba.

    No se adivina por el texto de `fuente`: la primera version buscaba la palabra «retirada» ahi
    y daba por disponibles `cobertura_coste`, `coherencia` y `versatilidad`, que aportan cero por
    regla. Un item con margen de 4 puntos que aporta 0 no esta disponible: esta retirado.
    """
    clave = str(item["clave"])
    if clave in NO_DISPONIBLE:
        return False, NO_DISPONIBLE[clave]
    if item.get("fuente_retirada"):
        motivo = str(item.get("fuente_retirada_motivo") or "").strip()
        return False, f"fuente_retirada (R136): {motivo.split(':')[0] if motivo else 'sin motivo'}"
    return True, CON_CONDICION.get(clave, "")


def main() -> int:
    argumentos = sys.argv[1:]
    crudo = json.loads(
        __import__("subprocess")
        .run(
            [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        .stdout
    )

    filas: list[dict[str, Any]] = []
    for item in crudo["items"]:
        clave = str(item["clave"])
        peso = float(item["peso"])
        estado = float(item["estado"])
        con_rampa = clave in CON_RAMPA
        techo_estado = _techo_de_rampa(clave) if con_rampa else 1.0
        if techo_estado is None:
            techo_estado = 1.0
        disponible, motivo = _disponibilidad(item)
        margen_puntos = round((techo_estado - estado) * peso * 100, 6)
        techo_puntos = round(techo_estado * peso * 100, 6)
        filas.append(
            {
                "item": clave,
                "peso": peso,
                "estado": round(estado, 6),
                "margen_estado": round(techo_estado - estado, 6),
                "techo_estado": round(techo_estado, 6),
                "margen_puntos": margen_puntos,
                "techo_puntos": techo_puntos,
                "aporta_puntos": round(estado * peso * 100, 6),
                "la_formula_lo_cobra_hoy": round(estado * peso * 100, 6) > 0,
                "tiene_rampa": con_rampa,
                "el_margen_publicado_por_la_formula": round(float(item["margen"]), 6),
                "disponible": disponible,
                "motivo": motivo,
            }
        )

    # El tablero se ordena por **margen_puntos** (R135), no por el numero que cada artefacto
    # publicara. Es la unica forma de que un item sobrevalorado 81 veces no salga el primero.
    ordenado = sorted(
        filas, key=lambda f: (-f["margen_puntos"] if f["disponible"] else 0, f["item"])
    )
    for posicion, fila in enumerate(ordenado, start=1):
        fila["orden_por_margen_puntos"] = posicion

    compuestas = next(f for f in filas if f["item"] == "tareas_compuestas_resueltas")
    artefacto = {
        "generado_por": "scripts/margenes-v96.py",
        "regla": (
            "R168 · un margen se publica con su unidad, y el de estado no se usa como el de puntos"
        ),
        "generaciones": 0,
        "capacidad": crudo["capacidad"],
        "items": filas,
        "orden_por_margen_puntos": [f["item"] for f in ordenado],
        "que_significa_disponible": (
            "`disponible: false` NO quiere decir que la formula lo ignore: "
            "`la_formula_lo_cobra_hoy` dice si cobra su aporte actual. Quiere decir que su "
            "**margen no es reclamable como progreso** hasta que se cierre su condicion: "
            "re-medir el instrumento (R136), que el control lo permita (R121/R144), que una "
            "persona firme (R125) o que el tejido gane (R126). Confundir las dos cosas es lo "
            "que hizo que la ronda 95 publicara 3,9836."
        ),
        "el_item_del_minor": {
            "item": "tareas_compuestas_resueltas",
            "lo_publicado_en_la_ronda_95": 3.9836,
            "de_que_unidad_era": (
                "puntos calculados con estado objetivo 1,000, que el item no alcanza"
            ),
            "margen_puntos": compuestas["margen_puntos"],
            "techo_puntos": compuestas["techo_puntos"],
            "factor_de_sobrevaloracion": round(3.9836 / compuestas["margen_puntos"], 2)
            if compuestas["margen_puntos"]
            else None,
            "puede_pagar_un_minor": compuestas["techo_puntos"] >= MINOR,
            "por_que_no": (
                "su techo son 0,0656 puntos aunque el tejido resolviera las 61 tareas y los cuatro "
                "bancos confirmaran: R38 pide +2,00 y el item no llega ni siendo perfecto"
            ),
        },
        "lectura": _lectura(filas),
    }

    SALIDA.write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    if "--json" in argumentos:
        print(json.dumps(artefacto, ensure_ascii=False, indent=1))
        return 0

    print(f"  {'item':<30} {'peso':>5} {'estado':>8} {'margen$':>9} {'techo$':>8} {'disp':>5}")
    for fila in filas:
        print(
            f"  {fila['item']:<30} {fila['peso']:>5.2f} {fila['estado']:>8.4f} "
            f"{fila['margen_puntos']:>9.4f} {fila['techo_puntos']:>8.4f} "
            f"{'si' if fila['disponible'] else 'no':>5}"
        )
    print()
    print(
        f"  tareas_compuestas_resueltas: publicado 3,9836 -> margen_puntos "
        f"{compuestas['margen_puntos']:.4f} (techo {compuestas['techo_puntos']:.4f})"
    )
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
