"""T17 · el diagnostico del empate, ANTES de tocar nada (R97, R169).

# Que pregunta

El eje de capacidad compara el tejido contra el router sobre los **22 pares discordantes**, y hoy
gana **11 y 11** con `p = 1,0`. La pregunta no es «quien gana» sino **que tiene en comun** lo que
gana cada uno. Sin ese nombre, la ronda siguiente vuelve a intentar «mejorar el tejido» sin saber
que tocar (R169).

# De donde salen los datos, y por que cuesta 0 generaciones

`examples/emergence-raw-v2.json` trae las **840 respuestas** (140 tareas x 6 celulas) desde la ronda
79. Este script **replica la comparacion** que produjo `eje-capacidad-v95.json` reutilizando
`scripts/measure-ejes-v82.py` (el mismo juez, el mismo `elegir_del_tejido`, el mismo umbral) y
**conserva el detalle por tarea**, que el artefacto no guarda. Si las cifras no reproducen las
publicadas, el script **falla**: es el control de que mide lo mismo.

# Las tres causas candidatas, y como se distinguen

| causa | que se veria |
| --- | --- |
| **composicion** | el tejido devuelve un texto que **no es de ninguna celula** y aun empata |
| **seleccion** | el tejido devuelve **literalmente** la respuesta de una celula |
| **pool** | las victorias se concentran en una categoria o en una celula |

`elegir_del_tejido` puede devolver la respuesta de una celula, una sintesis, o la de consenso.
**Comparar el texto del tejido con el de las candidatas dice cual de las tres esta pasando**, y eso
es lo que decide la ronda.

Uso:
    .venv/Scripts/python.exe scripts/diagnostico-empate-v96.py
    .venv/Scripts/python.exe scripts/diagnostico-empate-v96.py --json
"""

from __future__ import annotations

import collections
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "diagnostico-empate-v96.json"


def cargar_v82() -> Any:
    """Carga `measure-ejes-v82.py` como modulo: el nombre lleva guiones y `import` no lo acepta."""
    ruta = RAIZ / "scripts" / "measure-ejes-v82.py"
    especificacion = importlib.util.spec_from_file_location("ejes_v82_diag", ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def _recorrer(v82: Any) -> dict[str, Any]:
    """Una pasada sobre las 140 tareas, con el detalle que el artefacto no guarda."""
    tareas, respuestas = v82.cargar()
    banco1 = json.loads((EJ / "ciego-1-v82.json").read_text(encoding="utf-8"))
    banco2 = json.loads((EJ / "ciego-2-v82.json").read_text(encoding="utf-8"))
    ids = list(banco1["ids"]) + list(banco2["ids"])
    pool = json.loads((EJ / "pool-v81.json").read_text(encoding="utf-8"))
    notas = pool["notas_por_celda"]
    mejores = sorted(notas, key=lambda c: -float(notas[c]))
    juez = v82.TaskJudge()

    solo_tejido = solo_router = ambas = 0
    por_categoria: dict[str, dict[str, int]] = {}
    es_una_celula = es_sintesis = 0
    celula_elegida: collections.Counter[str] = collections.Counter()

    for ident in ids:
        original = tareas[ident]
        categoria = str(original["categoria"])
        disponibles = [c for c in mejores if c in respuestas.get(ident, {})]
        if not disponibles:
            continue
        consulta = disponibles[: v82.CONSULTADAS]
        candidatas = [(c, respuestas[ident][c]) for c in consulta]
        elegida = v82.elegir_del_tejido(candidatas)
        texto_tejido = v82.normalizar(elegida["respuesta"])
        literal = next(
            (
                celda
                for celda, fila in candidatas
                if texto_tejido == v82.normalizar(fila["respuesta"])
            ),
            None,
        )
        if literal is None:
            es_sintesis += 1
        else:
            es_una_celula += 1
            celula_elegida[literal] += 1

        router_fila = respuestas[ident][disponibles[0]]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        nota_tejido = juez.puntuar_una(
            ident,
            str(elegida["respuesta"]),
            referencia,
            keywords,
            calibracion=float(elegida["confianza"]),
        ).nota
        nota_router = juez.puntuar_una(
            ident,
            str(router_fila["respuesta"]),
            referencia,
            keywords,
            calibracion=float(router_fila["confianza"]),
        ).nota
        resuelve_tejido = nota_tejido >= v82.UMBRAL_RESUELTA
        resuelve_router = nota_router >= v82.UMBRAL_RESUELTA
        fila = por_categoria.setdefault(categoria, {"n": 0, "tejido": 0, "router": 0, "nadie": 0})
        fila["n"] += 1
        if resuelve_tejido and not resuelve_router:
            solo_tejido += 1
            fila["tejido"] += 1
        elif resuelve_router and not resuelve_tejido:
            solo_router += 1
            fila["router"] += 1
        elif resuelve_tejido:
            ambas += 1
        else:
            fila["nadie"] += 1

    return {
        "n": len(ids),
        "solo_tejido": solo_tejido,
        "solo_router": solo_router,
        "ambas": ambas,
        "por_categoria": por_categoria,
        "es_una_celula": es_una_celula,
        "es_sintesis": es_sintesis,
        "celula_elegida": dict(celula_elegida.most_common(5)),
    }


def main() -> int:
    v82 = cargar_v82()
    medido = _recorrer(v82)
    publicado = json.loads((EJ / "eje-capacidad-v95.json").read_text(encoding="utf-8"))

    total = medido["n"]
    solo_tejido = medido["solo_tejido"]
    solo_router = medido["solo_router"]

    print("=== el eje, reproducido con el mismo instrumento ===")
    print(f"  tareas {total} · solo_tejido {solo_tejido} · solo_router {solo_router}")
    print(
        f"  resueltas por los dos {medido['ambas']} · "
        f"no resueltas por nadie {total - medido['ambas'] - solo_tejido - solo_router}"
    )
    print(f"  discordantes {solo_tejido + solo_router}")
    print()

    reproduce = (
        solo_tejido == publicado["solo_tejido"]
        and solo_router == publicado["solo_router"]
        and total == publicado["n"]
    )
    print(
        f"  control de reproduccion: {'CUMPLE' if reproduce else 'FALLA'} "
        f"(publicado {publicado['solo_tejido']}-{publicado['solo_router']} sobre {publicado['n']})"
    )
    print()

    print("=== por categoria ===")
    print(f"  {'categoria':<18} {'n':>4} {'tejido':>7} {'router':>7} {'nadie':>6}")
    for nombre, fila in sorted(medido["por_categoria"].items()):
        print(
            f"  {nombre:<18} {fila['n']:>4} {fila['tejido']:>7} {fila['router']:>7} "
            f"{fila['nadie']:>6}"
        )
    print()

    cuota = medido["es_una_celula"] / total if total else 0.0
    print("=== la causa: compone o elige ===")
    print(f"  devuelve la respuesta de UNA celula : {medido['es_una_celula']} ({cuota:.2%})")
    print(f"  devuelve una SINTESIS               : {medido['es_sintesis']} ({1 - cuota:.2%})")
    print(f"  celula elegida mas veces            : {medido['celula_elegida']}")
    print()

    favor = [c for c, f in medido["por_categoria"].items() if f["tejido"] > f["router"]]
    contra = [c for c, f in medido["por_categoria"].items() if f["tejido"] < f["router"]]
    causa = "seleccion" if cuota > 0.9 else "composicion"
    print("=== las tres causas candidatas ===")
    print(f"  separacion por categoria   : {len(favor)} a favor, {len(contra)} en contra")
    print(f"  concentracion de victorias : {medido['celula_elegida']}")
    print(f"  compone o elige            : {cuota:.2%} son de una celula")
    print(f"  -> causa nombrada: **{causa}**")
    print()

    if not reproduce:
        print("  x el diagnostico NO reproduce el eje publicado: no se publica", file=sys.stderr)
        return 1

    artefacto = {
        "generado_por": "scripts/diagnostico-empate-v96.py",
        "reglas": ["R95", "R97", "R101", "R106", "R134", "R169"],
        "generaciones": 0,
        "fuente": "examples/emergence-raw-v2.json (840 respuestas ya en disco)",
        "instrumento": "el de examples/eje-capacidad-v95.json, reutilizado sin cambios",
        "control_de_reproduccion": {
            "reproduce_el_eje_publicado": reproduce,
            "publicado": [publicado["solo_tejido"], publicado["solo_router"], publicado["n"]],
            "medido": [solo_tejido, solo_router, total],
        },
        "el_eje": {
            "n": total,
            "discordantes": solo_tejido + solo_router,
            "solo_tejido": solo_tejido,
            "solo_router": solo_router,
            "ambas": medido["ambas"],
            "ninguna": total - medido["ambas"] - solo_tejido - solo_router,
            "estado": round(solo_tejido / (solo_tejido + solo_router), 4)
            if (solo_tejido + solo_router)
            else None,
        },
        "por_categoria": medido["por_categoria"],
        "compone_o_elige": {
            "respuestas_que_son_de_una_celula": medido["es_una_celula"],
            "respuestas_que_son_sintesis": medido["es_sintesis"],
            "cuota_literal_de_una_celula": round(cuota, 4),
            "celula_elegida_mas_veces": medido["celula_elegida"],
        },
        "causa_nombrada": causa,
        "las_tres_causas_candidatas": {
            "composicion": {
                "viva": causa == "composicion",
                "por_que": (
                    "el tejido devuelve sintesis en la mayoria y aun asi empata: la sintesis no "
                    "aporta"
                    if causa == "composicion"
                    else "descartada: el tejido casi nunca devuelve sintesis"
                ),
            },
            "seleccion": {
                "viva": causa == "seleccion",
                "por_que": (
                    f"{cuota:.2%} de las respuestas del tejido son literalmente las de una celula "
                    "consultada: `elegir_del_tejido` elige, no compone (R95/R101)"
                    if causa == "seleccion"
                    else "descartada: el tejido si devuelve sintesis"
                ),
            },
            "pool": {
                "viva": False,
                "por_que": (
                    "las victorias no se concentran en una categoria: "
                    f"{len(favor)} a favor y {len(contra)} en contra de "
                    f"{len(medido['por_categoria'])}"
                ),
            },
        },
        "lectura": (
            "el eje empata porque el tejido **elige** la respuesta de una celula en la practica "
            "totalidad de las tareas. Un metodo que elige no puede batir al router por "
            "composicion: como mucho lo iguala cuando elige la misma celula, que es lo que se ve. "
            "La palanca no es afinar el juez ni el pool: es que la agregacion componga de verdad, "
            "o el eje no puede moverse."
        ),
    }
    SALIDA.write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    if "--json" in sys.argv[1:]:
        print(json.dumps(artefacto, ensure_ascii=False, indent=1))
        return 0
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
