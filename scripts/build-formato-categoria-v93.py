"""El diagnostico por categoria de la ronda 93 (R107, T38).

# El defecto que evita

El diagnostico por categoria que hay en `calidad-banco-v92-analisis.json` compara un brazo limpio
contra uno **truncado al 99,29 %**. Sus cifras por categoria del brazo sin instruccion son cotas
inferiores (R156), asi que no sirven para decidir si el formato corto ayuda a unas categorias y
estorba a otras.

Aqui se re-puntua **sobre las tareas comunes de la ronda 93**, que es el unico conjunto donde
los dos brazos son comparables, y se declara la potencia de cada categoria antes de concluir
(R73).

# Por que el veredicto va a ser `propuesta_con_ADR`

Con 35 tareas comunes y siete categorias salen **cinco tareas por categoria**. Con n = 5 no se
distingue un acierto del 40 % de uno del 60 %: es la misma leccion que P2 dio en la fase 3 con
n = 37. Se publica la tabla y se declara que no hay potencia, en vez de leer la direccion como
un resultado.
"""

from __future__ import annotations

import json
import math
import pathlib
import statistics
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"
DESTINO = EJEMPLOS / "formato-por-categoria-v93.json"

# Las categorias donde la referencia es un VALOR y no una explicacion (R107, T39).
CATEGORIAS_DE_VALOR = ("matematicas", "codigo", "depuracion", "uso_herramientas")


def p_binomial(exitos: int, n: int, p0: float = 0.5) -> float:
    """`P(X >= exitos)` con `X ~ Binomial(n, p0)`. La cola que importa, no `1-(1-p0)^n` (R73)."""
    if n <= 0:
        return 1.0
    return sum(math.comb(n, k) * p0**k * (1 - p0) ** (n - k) for k in range(exitos, n + 1))


def main() -> int:
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez = TaskJudge()
    volcado = json.loads((EJEMPLOS / "calidad-banco-v93.json").read_text(encoding="utf-8"))
    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    filas = volcado["generaciones"]
    ids_por_brazo = {
        b: {str(g["tarea"]) for g in filas if g["configuracion"] == b}
        for b in {str(g["configuracion"]) for g in filas}
    }
    comunes = set.intersection(*ids_por_brazo.values())

    por_brazo: dict[str, dict[str, dict[str, object]]] = {}
    for brazo in sorted(ids_por_brazo):
        propias = [g for g in filas if g["configuracion"] == brazo and str(g["tarea"]) in comunes]
        acumulado: dict[str, dict[str, list]] = {}
        for g in propias:
            definicion = tareas[str(g["tarea"])]
            veredicto = juez.puntuar_una(
                tarea=str(g["tarea"]),
                respuesta=str(g["texto"]),
                referencia=str(definicion["referencia"]),
                keywords=list(definicion["keywords"]),
            )
            categoria = str(definicion["categoria"])
            datos = acumulado.setdefault(categoria, {"notas": [], "tokens": [], "correctas": 0})
            datos["notas"].append(veredicto.nota)
            if isinstance(g["tokens"], int):
                datos["tokens"].append(float(g["tokens"]))
            if veredicto.nota >= juez.umbral:
                datos["correctas"] += 1
        por_brazo[brazo] = {
            categoria: {
                "n": len(datos["notas"]),
                "nota": round(statistics.fmean(datos["notas"]), 4),
                "correctas": datos["correctas"],
                "acierto": round(datos["correctas"] / len(datos["notas"]), 4),
                "tokens_media": (
                    round(statistics.fmean(datos["tokens"]), 2) if datos["tokens"] else None
                ),
                "p_valor_contra_la_moneda": round(
                    p_binomial(datos["correctas"], len(datos["notas"])), 4
                ),
            }
            for categoria, datos in acumulado.items()
        }

    categorias = sorted(set().union(*[set(v) for v in por_brazo.values()]))
    tabla = []
    for categoria in categorias:
        con = por_brazo.get("con_instruccion", {}).get(categoria, {})
        sin = por_brazo.get("sin_instruccion", {}).get(categoria, {})
        delta = (
            round(float(sin["nota"]) - float(con["nota"]), 4)
            if con.get("nota") is not None and sin.get("nota") is not None
            else None
        )
        tabla.append(
            {
                "categoria": categoria,
                "referencia_es_un_valor": categoria in CATEGORIAS_DE_VALOR,
                "n": con.get("n"),
                "nota_con_instruccion": con.get("nota"),
                "nota_sin_instruccion": sin.get("nota"),
                "delta_sin_menos_con": delta,
                "tokens_con": con.get("tokens_media"),
                "tokens_sin": sin.get("tokens_media"),
                "p_valor": con.get("p_valor_contra_la_moneda"),
                "hay_potencia": (con.get("n") or 0) >= 20,
            }
        )

    con_potencia = [fila for fila in tabla if fila["hay_potencia"]]
    todas = {tareas[str(t)]["categoria"] for t in comunes}
    cubiertas = {fila["categoria"] for fila in tabla}
    faltan = sorted(todas - cubiertas)
    artefacto = {
        "_que_es": (
            "El diagnostico por categoria sobre las tareas comunes de la ronda 93. R107 y T38."
        ),
        "_por_que": (
            "El diagnostico de la ronda 92 compara un brazo limpio con uno truncado al 99,29 %, "
            "asi que sus cifras por categoria no sirven para decidir el formato (R156)."
        ),
        "n_tareas_comunes": len(comunes),
        "categorias_cubiertas": sorted(cubiertas),
        "categorias_sin_medir_con_instruccion": faltan,
        "categorias": tabla,
        "categorias_con_potencia": len(con_potencia),
        "suelo_de_potencia_declarado": 20,
        "veredicto": (
            "medido" if not faltan and len(con_potencia) == len(tabla) else "propuesta_con_ADR"
        ),
        "_como_se_lee": (
            "Con cinco tareas por categoria no se distingue un acierto del 40 % de uno del 60 %. "
            "La tabla se publica y la direccion NO se lee como resultado. El `p_valor` es contra "
            "la moneda (¿acierta mas que el azar?), NO entre brazos: para eso hace falta mas n y "
            "el artefacto no lo tiene."
        ),
        "_lo_que_impide_el_diagnostico": (
            f"las 35 tareas medidas con instruccion solo cubren {len(cubiertas)} de las "
            f"{len(todas)} categorias del banco; faltan "
            f"{', '.join(faltan) if faltan else 'ninguna'}. "
            "Sin esas categorias no se puede decidir si el formato corto ayuda donde la referencia "
            "es un valor y estorba donde hay que razonar."
        ),
        "lo_que_falta": {
            "tareas_por_categoria_que_harian_falta": 20,
            "generaciones_estimadas": 140,
            "comando_literal": (
                ".venv/Scripts/python.exe scripts/measure-banco-v93.py "
                "--tareas 140 --brazos con_instruccion"
            ),
            "por_que_no_se_mide_ahora": (
                "el presupuesto de la fase 4 es 0 (R157) y las 244 de la fase 5 cierran un "
                "hueco abierto (V90-4) antes que uno nuevo (R157.3)"
            ),
        },
    }

    DESTINO.write_text(
        json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"  . {DESTINO.relative_to(RAIZ)}")
    print(
        f"  . tareas comunes: {len(comunes)} -> "
        f"{len(comunes) / max(1, len(categorias)):.1f} por categoria"
    )
    print(f"  . veredicto: {artefacto['veredicto']} ({len(con_potencia)} categorias con potencia)")
    print()
    for fila in tabla:
        marca = "valor" if fila["referencia_es_un_valor"] else "prosa"
        print(
            f"  {fila['categoria']:18s} n={fila['n']} ({marca:5s}) "
            f"con={fila['nota_con_instruccion']} sin={fila['nota_sin_instruccion']} "
            f"delta={fila['delta_sin_menos_con']:+} p={fila['p_valor']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
