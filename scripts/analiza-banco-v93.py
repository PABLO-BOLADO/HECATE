"""Analiza el banco de la ronda 93: nota por brazo, truncamiento, interseccion y P2/P3.

# Lo que decide

ADR 0201 fija la regla antes de medir, y este script la ejecuta sin margen de interpretacion:

  * un brazo con mas del **20 %** de respuestas truncadas es `no_comparable`;
  * si hay dos brazos y uno es `no_comparable`, el trade se re-emite sobre la **interseccion** de
    tareas en las que **ninguna** rama trunco;
  * si esa interseccion baja de **70 tareas**, el trade **no se publica**.

# Lo que NO hace

No elige el denominador despues de ver el numerador. La interseccion se calcula por `id` de tarea
con las dos listas delante, y las tareas que salen se nombran.

# Uso

    .venv/Scripts/python.exe scripts/analiza-banco-v93.py
"""

from __future__ import annotations

import json
import pathlib
import statistics
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"

VOLCADO = EJEMPLOS / "calidad-banco-v93.json"
TAREAS = EJEMPLOS / "judge-tasks.json"
ANALISIS_92 = EJEMPLOS / "calidad-banco-v92-analisis.json"
DESTINO = EJEMPLOS / "calidad-banco-v93-analisis.json"

UMBRAL_TRUNCADO = 20.0
SUELO_INTERSECCION = 70

# La nota del brazo sin instruccion en la ronda 92, con el tope de 96. Es el «antes» del trade.
NOTA_SIN_INSTRUCCION_92 = 0.5646
NOTA_CON_INSTRUCCION_92 = 0.5049


def puntua(
    filas: list[dict], tareas: dict[str, dict], juez: object
) -> tuple[dict[str, object], set[str]]:
    """Puntua las respuestas de un brazo y devuelve su resumen y el conjunto de tareas truncadas.

    Se saca de `main` porque el bucle tiene cinco acumuladores y dejaba la funcion por encima del
    limite de sentencias de ruff. El limite no es un capricho: cuando `main` pasa de cincuenta
    sentencias, la linea que se olvida es siempre la que devuelve el numero.
    """
    notas: list[float] = []
    correcciones: list[float] = []
    razonamientos: list[float] = []
    tokens: list[float] = []
    latencias: list[float] = []
    truncadas: set[str] = set()
    for fila in filas:
        tarea = tareas[str(fila["tarea"])]
        veredicto = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=str(fila["texto"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        notas.append(veredicto.nota)
        correcciones.append(veredicto.correccion)
        razonamientos.append(veredicto.razonamiento)
        if isinstance(fila["tokens"], int):
            tokens.append(float(fila["tokens"]))
        latencias.append(float(fila["latencia_ms"]))
        if fila["truncada"]:
            truncadas.add(str(fila["tarea"]))
    n = len(filas)
    correctas = sum(1 for nota in notas if nota >= juez.umbral)
    porcentaje = 100.0 * len(truncadas) / n if n else 0.0
    return (
        {
            "n": n,
            "nota": round(statistics.fmean(notas), 4) if notas else 0.0,
            "acierto": round(correctas / n, 4) if n else 0.0,
            "correctas": correctas,
            "correccion": round(statistics.fmean(correcciones), 4) if correcciones else 0.0,
            "razonamiento": round(statistics.fmean(razonamientos), 4) if razonamientos else 0.0,
            "tokens_media": round(statistics.fmean(tokens), 2) if tokens else None,
            "latencia_p50_ms": round(statistics.median(latencias), 1) if latencias else None,
            "truncadas": len(truncadas),
            "porcentaje_truncado": round(porcentaje, 2),
            "comparable": porcentaje <= UMBRAL_TRUNCADO,
        },
        truncadas,
    )


def main() -> int:
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    sys.path.insert(0, str(RAIZ / "scripts"))
    if not VOLCADO.is_file():
        print(f"falta {VOLCADO.relative_to(RAIZ)}: lanza measure-banco-v93.py")
        return 1

    volcado = json.loads(VOLCADO.read_text(encoding="utf-8"))
    definiciones = json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    tareas = {str(t["id"]): t for t in definiciones}
    generaciones = volcado["generaciones"]
    tope = int(volcado["contrato"]["max_tokens"])

    juez = TaskJudge()
    brazos = sorted({str(g["configuracion"]) for g in generaciones})

    resumen: dict[str, dict[str, object]] = {}
    truncadas_por_brazo: dict[str, set[str]] = {}
    for brazo in brazos:
        propias = [g for g in generaciones if g["configuracion"] == brazo]
        resumen[brazo], truncadas_por_brazo[brazo] = puntua(propias, tareas, juez)

    # La interseccion: tareas en las que NINGUNA rama trunco, y que las dos midieron.
    ids_por_brazo = {
        b: {str(g["tarea"]) for g in generaciones if g["configuracion"] == b} for b in brazos
    }
    comunes = set.intersection(*ids_por_brazo.values()) if ids_por_brazo else set()
    sin_truncar = comunes - set().union(*truncadas_por_brazo.values())
    interseccion = sorted(sin_truncar)

    nota_interseccion: dict[str, dict[str, object]] = {}
    if interseccion:
        for brazo in brazos:
            propias = [
                g
                for g in generaciones
                if g["configuracion"] == brazo and str(g["tarea"]) in sin_truncar
            ]
            notas = [
                juez.puntuar_una(
                    tarea=str(g["tarea"]),
                    respuesta=str(g["texto"]),
                    referencia=str(tareas[str(g["tarea"])]["referencia"]),
                    keywords=list(tareas[str(g["tarea"])]["keywords"]),
                ).nota
                for g in propias
            ]
            tokens = [float(g["tokens"]) for g in propias if isinstance(g["tokens"], int)]
            correctas = sum(1 for nota in notas if nota >= juez.umbral)
            nota_interseccion[brazo] = {
                "n": len(notas),
                "nota": round(statistics.fmean(notas), 4) if notas else 0.0,
                "acierto": round(correctas / len(notas), 4) if notas else 0.0,
                "tokens_media": round(statistics.fmean(tokens), 2) if tokens else None,
            }

    # El trade, con las dos lecturas y su veredicto.
    comparable = all(bool(r["comparable"]) for r in resumen.values())
    dos_brazos = len(brazos) >= 2
    se_publica = dos_brazos and (comparable or len(interseccion) >= SUELO_INTERSECCION)
    trade: dict[str, object] = {
        "brazos_medidos": len(brazos),
        "umbral_de_comparabilidad_pct": UMBRAL_TRUNCADO,
        "todos_los_brazos_comparables": comparable,
        "tareas_en_la_interseccion": len(interseccion),
        "suelo_de_la_interseccion": SUELO_INTERSECCION,
        "se_publica_el_trade": se_publica,
        "por_que": (
            "falta un brazo: con uno solo no hay trade que publicar"
            if not dos_brazos
            else (
                "todos los brazos quedan por debajo del umbral de truncamiento"
                if comparable
                else (
                    f"hay brazos truncados; la interseccion tiene {len(interseccion)} tareas, "
                    + (
                        "por encima del suelo"
                        if len(interseccion) >= SUELO_INTERSECCION
                        else f"por debajo del suelo de {SUELO_INTERSECCION} (R73: no hay potencia)"
                    )
                )
            )
        ),
    }
    if se_publica and len(nota_interseccion) >= 2 and comparable:
        con = resumen.get("con_instruccion", {})
        sin = resumen.get("sin_instruccion", {})
        trade["nota_con_instruccion"] = con.get("nota")
        trade["nota_sin_instruccion"] = sin.get("nota")
        if isinstance(con.get("nota"), float) and isinstance(sin.get("nota"), float):
            trade["diferencia_de_nota"] = round(sin["nota"] - con["nota"], 4)

    # Los contrastes de las predicciones.
    sin = resumen.get("sin_instruccion", {})
    con = resumen.get("con_instruccion", {})
    nota_sin = sin.get("nota")
    predicciones = {
        "P2": {
            "enunciado": "con un tope que no corte, el brazo sin instruccion sube su nota >= +0,15",
            "antes": NOTA_SIN_INSTRUCCION_92,
            "ahora": nota_sin,
            "delta": round(nota_sin - NOTA_SIN_INSTRUCCION_92, 4)
            if isinstance(nota_sin, float)
            else None,
            "veredicto": (
                "cumplida"
                if isinstance(nota_sin, float) and (nota_sin - NOTA_SIN_INSTRUCCION_92) >= 0.15
                else "falsada"
            ),
            "_como_leerlo": (
                "Si el brazo sigue truncado, su nota es una COTA INFERIOR (R156): el delta mide "
                "cuanto sube la cota, no cuanto subiria la nota con un tope que no corte."
                if not sin.get("comparable")
                else "el brazo no trunca: el delta es una comparacion limpia"
            ),
        },
        "P3": {
            "enunciado": "el porcentaje truncado del brazo CON instruccion es <= 25 %",
            "ahora": con.get("porcentaje_truncado"),
            "veredicto": (
                "no_contrastable"
                if not con
                else (
                    "cumplida"
                    if isinstance(con.get("porcentaje_truncado"), float)
                    and con["porcentaje_truncado"] <= 25.0
                    else "falsada"
                )
            ),
            "criterio_de_falsacion": "> 40 % -> las dos notas del trade eran cotas inferiores",
            "_si_falta_el_brazo": (
                "Un brazo que no se ha medido no falsa nada: la prediccion queda sin contrastar. "
                "Declararla `falsada` por ausencia seria contar la falta de datos como un "
                "resultado, y en la direccion que menos incomoda."
            ),
        },
    }

    salida = {
        "generado_por": "scripts/analiza-banco-v93.py",
        "ronda": 93,
        "contrato": volcado["contrato"],
        "tope": tope,
        "brazos": resumen,
        "interseccion": {
            "tareas": interseccion,
            "n": len(interseccion),
            "nota_por_brazo": nota_interseccion,
            "_que_es": (
                "tareas en las que NINGUNA rama trunco y las dos midieron. Fuera de aqui, comparar "
                "es comparar un corte con una respuesta (R156)."
            ),
        },
        "trade": trade,
        "predicciones": predicciones,
        "suficiencia_del_tope": {
            "porcentaje_truncado_sin_instruccion": sin.get("porcentaje_truncado"),
            "veredicto": (
                "el tope NO basta: el brazo sin instruccion sigue truncando por encima del 20 % "
                "incluso en el techo del producto (R154.3)"
                if not sin.get("comparable")
                else "el tope basta"
            ),
        },
    }

    DESTINO.write_text(
        json.dumps(salida, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"  . {DESTINO.relative_to(RAIZ)}  (tope {tope})")
    for brazo, datos in sorted(resumen.items()):
        marca = "comparable" if datos["comparable"] else "NO COMPARABLE"
        print(
            f"  . {brazo:18s} n={datos['n']:3d} nota={datos['nota']:.4f} "
            f"acierto={datos['acierto']:.4f} truncadas={datos['truncadas']:3d} "
            f"({datos['porcentaje_truncado']:5.2f} %) -> {marca}"
        )
    print(f"  . interseccion sin truncar: {len(interseccion)} tareas (suelo {SUELO_INTERSECCION})")
    print(f"  . el trade se publica: {'si' if se_publica else 'NO'} — {trade['por_que']}")
    for nombre, datos in predicciones.items():
        print(f"  . {nombre}: {datos['veredicto']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
