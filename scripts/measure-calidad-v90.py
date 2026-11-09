"""Re-mide la nota del banco con el juez de TRES COMPONENTES (R84, R96, R136, R138).

# El defecto que arregla

`calidad_del_banco` lee `examples/policies-ab-v39.json -> constante_qwen2.5-3b.nota`, y ese fichero
declara en su cabecera un juez de **una** componente (`all-MiniLM-L6-v2`, coseno). R84 exige tres
(corrección 40 %, razonamiento 40 %, calibración 20 %) desde la ronda 82.

# Cero generaciones nuevas (R124)

Las 840 respuestas ya estan volcadas en `examples/emergence-raw-v2.json`: 140 tareas x 6 celdas, con
su `confianza` declarada. Este script **solo re-puntua**. No arranca ningun modelo.

# Los dos denominadores, y por que esto importa (R123)

`policies-ab-v39.json` promedia sobre **140 tareas** (las 7 categorias x 20). El `0,6404` que
publica `pool-v81.json` para la misma celda promedia sobre **las 50 primeras**, que son
`matematicas` 20 + `codigo` 20 + `conocimiento` 10: **3 categorias de 7**, y sin creatividad,
razonamiento, depuracion ni uso de herramientas.

Comparar los dos es el error que R123 prohibe. Este script usa **las 140**, que es el denominador
del item, y publica el de 50 aparte para que la diferencia quede medida y no discutida.

Uso::

    python scripts/measure-calidad-v90.py            # la tabla y el artefacto
    python scripts/measure-calidad-v90.py --json     # solo el JSON
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

#: Instrumento de la fuente actual del item, tal como lo declara `policies-ab-v39.json`.
INSTRUMENTO_ANTERIOR = "juez de 1 componente (all-MiniLM-L6-v2, coseno, corte 0,7)"

#: Instrumento vigente (R84, ADR 0113).
INSTRUMENTO_NUEVO = "juez de 3 componentes (correccion 40, razonamiento 40, calibracion 20)"

#: La celda que corre de verdad. El item es su nota, no la de la mejor.
POLITICA_ACTIVA = "qwen2.5-3b"

#: Tareas de la muestra parcial que usa `measure-specialist-v81.py` (`MUESTRA`).
MUESTRA_V81 = 50


def _cargar() -> tuple[list[dict], dict[str, dict[str, dict]]]:
    """El catalogo de tareas y las respuestas por celda y tarea."""
    crudo = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    catalogo = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    por_celda: dict[str, dict[str, dict]] = {}
    for fila in crudo["filas"]:
        por_celda.setdefault(fila["celda"], {})[fila["tarea"]] = fila
    return catalogo, por_celda


def _puntuar(
    juez: TaskJudge,
    catalogo: list[dict],
    respuestas: dict[str, dict],
) -> dict[str, object]:
    """Puntua una celda entera con la calibracion de su tanda.

    La calibracion se calcula con **las confianzas declaradas** que ya trae el volcado, y es una
    propiedad de la tanda: un ECE de una sola muestra seria `|1 - confianza|` y no mediria nada.
    """
    textos = {str(t["id"]): str(respuestas[str(t["id"])]["respuesta"]) for t in catalogo}
    confianzas = {str(t["id"]): float(respuestas[str(t["id"])]["confianza"]) for t in catalogo}
    veredictos = juez.puntuar_tanda(tareas=catalogo, respuestas=textos, confianzas=confianzas)
    notas = [v.nota for v in veredictos]
    return {
        "nota": statistics.fmean(notas),
        "n": len(notas),
        "correccion": statistics.fmean(v.correccion for v in veredictos),
        "razonamiento": statistics.fmean(v.razonamiento for v in veredictos),
        "calibracion": float(veredictos[0].calibracion or 0.0),
        "sin_calibracion": statistics.fmean(
            juez._combinar(v.correccion, v.razonamiento, None)  # noqa: SLF001
            for v in veredictos
        ),
    }


def _por_categoria(
    juez: TaskJudge, catalogo: list[dict], respuestas: dict[str, dict]
) -> dict[str, float]:
    """La nota media por categoria, con el mismo juez y la misma calibracion de tanda."""
    textos = {str(t["id"]): str(respuestas[str(t["id"])]["respuesta"]) for t in catalogo}
    confianzas = {str(t["id"]): float(respuestas[str(t["id"])]["confianza"]) for t in catalogo}
    veredictos = juez.puntuar_tanda(tareas=catalogo, respuestas=textos, confianzas=confianzas)
    por_cat: dict[str, list[float]] = {}
    for tarea, veredicto in zip(catalogo, veredictos, strict=True):
        por_cat.setdefault(str(tarea["categoria"]), []).append(veredicto.nota)
    return {cat: statistics.fmean(v) for cat, v in sorted(por_cat.items())}


def _notas_por_tarea(
    catalogo: list[dict], por_celda: dict[str, dict[str, dict]]
) -> dict[str, object]:
    """Las notas tarea a tarea, con la ganadora y el coste de cada desacuerdo.

    Este volcado es lo que permite comprobar despues, sin volver a puntuar, cuantas tareas
    cambian de ganadora al cambiar de juez (T24) y cuanto cuesta consultar dos celulas (T25).
    """
    juez = TaskJudge()
    umbral = juez.umbral
    por_tarea: dict[str, dict[str, float]] = {}
    for celda, respuestas in por_celda.items():
        veredictos = juez.puntuar_tanda(
            tareas=catalogo,
            respuestas={str(t["id"]): str(respuestas[str(t["id"])]["respuesta"]) for t in catalogo},
            confianzas={
                str(t["id"]): float(respuestas[str(t["id"])]["confianza"]) for t in catalogo
            },
        )
        por_tarea[celda] = {str(t["id"]): v.nota for t, v in zip(catalogo, veredictos, strict=True)}

    detalle: list[dict[str, object]] = []
    for tarea in catalogo:
        tid = str(tarea["id"])
        notas_tid = {celda: por_tarea[celda][tid] for celda in por_celda}
        ganadora = max(notas_tid, key=lambda c: notas_tid[c])
        detalle.append(
            {
                "id": tid,
                "categoria": str(tarea["categoria"]),
                "notas": {c: round(v, 6) for c, v in notas_tid.items()},
                "tokens": {c: int(por_celda[c][tid]["tokens"]) for c in por_celda},
                "confianzas": {c: float(por_celda[c][tid]["confianza"]) for c in por_celda},
                "ganadora": ganadora,
                "delta": round(notas_tid[ganadora] - min(notas_tid.values()), 6),
                "acierta": {c: bool(v >= umbral) for c, v in notas_tid.items()},
            }
        )
    return {
        "generado_por": "scripts/measure-calidad-v90.py",
        "nota": (
            "notas tarea a tarea con el juez de 3 componentes y la calibracion de cada tanda; "
            "sirve para auditar el orden de las celdas y el coste de la consulta adaptativa"
        ),
        "umbral_de_acierto": umbral,
        "tareas": detalle,
    }


def main(argv: list[str] | None = None) -> int:
    """Mide, compara con la fuente anterior y escribe el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="solo el artefacto, sin la tabla")
    args = parser.parse_args(argv)

    catalogo, por_celda = _cargar()
    juez = TaskJudge()

    notas: dict[str, dict[str, object]] = {}
    categorias: dict[str, dict[str, float]] = {}
    for celda, respuestas in sorted(por_celda.items()):
        notas[celda] = _puntuar(juez, catalogo, respuestas)
        categorias[celda] = _por_categoria(juez, catalogo, respuestas)

    # Las 50 primeras, que es el denominador de `pool-v81.json`. Se publican **aparte** y no se
    # comparan como si fueran la misma magnitud (R123).
    parcial = {
        celda: statistics.fmean(
            v.nota
            for v in juez.puntuar_tanda(
                tareas=catalogo[:MUESTRA_V81],
                respuestas={
                    str(t["id"]): str(por_celda[celda][str(t["id"])]["respuesta"])
                    for t in catalogo[:MUESTRA_V81]
                },
                confianzas={
                    str(t["id"]): float(por_celda[celda][str(t["id"])]["confianza"])
                    for t in catalogo[:MUESTRA_V81]
                },
            )
        )
        for celda in por_celda
    }

    # La misma muestra, puntuada como lo hace `measure-specialist-v81.py`: `puntuar_una`, sin
    # calibracion. Es la magnitud que declara `pool-v81.json` (0,6404), y **no** es la del item.
    parcial_sin_calibracion = {
        celda: statistics.fmean(
            juez.puntuar_una(
                str(t["id"]),
                str(por_celda[celda][str(t["id"])]["respuesta"]),
                str(t.get("referencia") or "") or None,
                list(t.get("keywords") or []) or None,
            ).nota
            for t in catalogo[:MUESTRA_V81]
        )
        for celda in por_celda
    }

    anterior = json.loads((EJEMPLOS / "policies-ab-v39.json").read_text(encoding="utf-8"))
    nota_anterior = next(
        float(f["nota"])
        for f in anterior["politicas"]
        if f["politica"] == f"constante_{POLITICA_ACTIVA}"
    )

    activa = notas[POLITICA_ACTIVA]
    delta_instrumento = float(activa["nota"]) - nota_anterior

    artefacto = {
        "generado_por": "scripts/measure-calidad-v90.py",
        "reglas": "R84, R96, R123, R136, R138",
        "generaciones_nuevas": 0,
        "fuente": "emergence-raw-v2.json (840 respuestas ya volcadas, 140 tareas x 6 celdas)",
        "instrumento_anterior": INSTRUMENTO_ANTERIOR,
        "instrumento_nuevo": INSTRUMENTO_NUEVO,
        "nota_con_instrumento_anterior": round(nota_anterior, 6),
        "nota_con_instrumento_nuevo": round(float(activa["nota"]), 6),
        "delta_del_instrumento": round(delta_instrumento, 6),
        "delta_del_sistema": 0.0,
        "delta_del_sistema_motivo": (
            "el sistema no cambia en la fase 2: solo el instrumento con el que se mide el mismo "
            "banco. Separarlos es lo que R138 exige"
        ),
        "politica_activa": POLITICA_ACTIVA,
        "notas_por_celda": {
            celda: {k: round(float(v), 6) for k, v in datos.items()}
            for celda, datos in notas.items()
        },
        "notas_por_categoria": {
            celda: {k: round(v, 6) for k, v in cats.items()} for celda, cats in categorias.items()
        },
        "muestra_parcial_50": {celda: round(v, 6) for celda, v in parcial.items()},
        "muestra_parcial_50_sin_calibracion": {
            celda: round(v, 6) for celda, v in parcial_sin_calibracion.items()
        },
        "denominador": {
            "tareas": len(catalogo),
            "categorias": len({str(t["categoria"]) for t in catalogo}),
            "reparto": dict(Counter(str(t["categoria"]) for t in catalogo)),
        },
        "muestra_parcial_50_categorias": dict(
            Counter(str(t["categoria"]) for t in catalogo[:MUESTRA_V81])
        ),
        "lectura": (
            "la nota del banco con el juez vigente es MENOR que con el de una componente. La "
            "prediccion P1 no se cumple y su criterio de falsacion (< 0,60) se alcanza. El "
            "0,6404 del enunciado NO es una nota sobre 140 tareas: es `puntuar_una` sobre las 50 "
            "primeras (3 categorias de 7) y SIN calibracion, que es como puntua "
            "`measure-specialist-v81.py`. Con calibracion de tanda esas mismas 50 dan "
            f"{parcial[POLITICA_ACTIVA]:.4f}. Las tres cifras no son comparables entre si (R123)"
        ),
    }

    if args.json:
        print(json.dumps(artefacto, ensure_ascii=False, indent=2))
        return 0

    print("=== nota por celda · juez de 3 componentes, 140 tareas (el denominador del item)")
    print(f"{'celda':24s} {'nota':>8s} {'corr':>8s} {'razon':>8s} {'calib':>8s} {'sin cal':>8s}")
    for celda in sorted(notas, key=lambda c: -float(notas[c]["nota"])):
        d = notas[celda]
        print(
            f"{celda:24s} {float(d['nota']):8.4f} {float(d['correccion']):8.4f} "
            f"{float(d['razonamiento']):8.4f} {float(d['calibracion']):8.4f} "
            f"{float(d['sin_calibracion']):8.4f}"
        )
    print()
    print("=== el item: calidad_del_banco")
    print(f"  con el instrumento anterior ({INSTRUMENTO_ANTERIOR[:36]}...)")
    print(f"      {nota_anterior:.4f}")
    print("  con el instrumento nuevo (3 componentes, con calibracion)")
    print(f"      {activa['nota']:.4f}")
    print(f"  delta del instrumento (R138)   {delta_instrumento:+.4f}")
    print(
        f"  puntos de capacidad: 0,04 x {delta_instrumento:+.4f} x 100 = "
        f"{0.04 * delta_instrumento * 100:+.4f}"
    )
    print()
    print("=== el 0,6404 del enunciado, explicado (R123)")
    print(
        f"  over 50 tareas, puntuar_una, SIN calibracion  "
        f"{parcial_sin_calibracion[POLITICA_ACTIVA]:.4f}   <- como mide measure-specialist-v81"
    )
    print(f"  over 50 tareas, con calibracion de tanda      {parcial[POLITICA_ACTIVA]:.4f}")
    print(f"  over 140 tareas, con calibracion (el item)    {activa['nota']:.4f}")
    print(f"  categorias en 50: {artefacto['muestra_parcial_50_categorias']}")
    print(f"  categorias en 140: {artefacto['denominador']['reparto']}")

    destino = EJEMPLOS / "calidad-v90.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # El volcado tarea a tarea (T21). Se escribe siempre: es la prueba que permite auditar el
    # resto de la fase sin volver a puntuar nada.
    volcado = _notas_por_tarea(catalogo, por_celda)
    destino_notas = EJEMPLOS / "notas-v90.json"
    destino_notas.write_text(
        json.dumps(volcado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print()
    print(f"escrito {destino.relative_to(RAIZ)}")
    print(f"escrito {destino_notas.relative_to(RAIZ)} ({len(volcado['tareas'])} tareas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
