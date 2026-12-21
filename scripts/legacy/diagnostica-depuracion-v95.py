"""T19 · la contradiccion de `depuracion`: el modelo acierta 8 y la referencia acierta 0.

# La contradiccion, tal cual la publica el arbol

`examples/cobertura-v94.json` dice dos cosas sobre `depuracion`:

- en `por_categoria`: `acierto 0,40`, `correctas 8` — el modelo acierta ocho de veinte;
- en `techo_del_instrumento`: `correctas_si_se_responde_la_referencia: 0` y `legible: false` — **la
  respuesta de oro no acierta ninguna**.

Las dos no pueden ser ciertas si «acertar» significa lo mismo en las dos. Este script mide **que
componente** las separa, con el juez de tres componentes y sin generar nada.

# La hipotesis que se contrasta

`nota = (correccion + razonamiento) / 2`. La referencia tiene `correccion` alta por construccion
(es la respuesta correcta), asi que si su nota queda por debajo del umbral es porque **su
`razonamiento` es bajo**. Y el modelo, con `correccion` imperfecta, podria pasar el umbral con
`razonamiento` alto. Si eso es asi, **el juez premia estructura y longitud**, que es exactamente lo
que P4 de la ronda pone a prueba.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "examples" / "judge-tasks.json"
RESPUESTAS = RAIZ / "examples" / "calidad-banco-v94.json"
SALIDA = RAIZ / "examples" / "juez-v95.json"
CATEGORIA = "depuracion"


def main() -> int:
    tareas = {str(t["id"]): t for t in json.loads(BANCO.read_text(encoding="utf-8"))["tareas"]}
    generaciones = json.loads(RESPUESTAS.read_text(encoding="utf-8"))["generaciones"]
    respuestas = {
        str(f["tarea"]): f for f in generaciones if f["configuracion"] == "con_instruccion"
    }

    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez = TaskJudge()

    filas = []
    for identificador, tarea in tareas.items():
        if str(tarea["categoria"]) != CATEGORIA:
            continue
        referencia = str(tarea["referencia"])
        del_modelo = str(respuestas[identificador]["texto"])

        de_referencia = juez.puntuar_una(
            tarea=identificador,
            respuesta=referencia,
            referencia=referencia,
            keywords=list(tarea["keywords"]),
        )
        del_modelo_veredicto = juez.puntuar_una(
            tarea=identificador,
            respuesta=del_modelo,
            referencia=referencia,
            keywords=list(tarea["keywords"]),
        )
        filas.append(
            {
                "tarea": identificador,
                "referencia": {
                    "nota": round(de_referencia.nota, 4),
                    "correccion": round(de_referencia.correccion, 4),
                    "razonamiento": round(de_referencia.razonamiento, 4),
                    "chars": len(referencia),
                    "correcta": de_referencia.nota >= juez.umbral,
                },
                "modelo": {
                    "nota": round(del_modelo_veredicto.nota, 4),
                    "correccion": round(del_modelo_veredicto.correccion, 4),
                    "razonamiento": round(del_modelo_veredicto.razonamiento, 4),
                    "chars": len(del_modelo),
                    "correcta": del_modelo_veredicto.nota >= juez.umbral,
                },
            }
        )

    def media(campo: str, quien: str) -> float:
        return statistics.fmean(f[quien][campo] for f in filas)

    resumen = {
        "n": len(filas),
        "umbral": juez.umbral,
        "referencia": {
            campo: round(media(campo, "referencia"), 4)
            for campo in ("nota", "correccion", "razonamiento", "chars")
        },
        "modelo": {
            campo: round(media(campo, "modelo"), 4)
            for campo in ("nota", "correccion", "razonamiento", "chars")
        },
        "correctas_referencia": sum(1 for f in filas if f["referencia"]["correcta"]),
        "correctas_modelo": sum(1 for f in filas if f["modelo"]["correcta"]),
    }

    print(f"categoria {CATEGORIA} · n {resumen['n']} · umbral {resumen['umbral']}")
    for quien in ("referencia", "modelo"):
        r = resumen[quien]
        print(
            f"  {quien:11s} nota={r['nota']:.4f} correccion={r['correccion']:.4f} "
            f"razonamiento={r['razonamiento']:.4f} chars={r['chars']:.0f}"
        )
    print(
        f"  correctas: referencia {resumen['correctas_referencia']} · "
        f"modelo {resumen['correctas_modelo']}"
    )

    veredicto = (
        "el juez premia estructura: la referencia falla por razonamiento, no por correccion"
        if resumen["referencia"]["correccion"] >= 0.9
        and resumen["referencia"]["razonamiento"] < resumen["modelo"]["razonamiento"]
        else "la hipotesis no se sostiene: hay que buscar la causa en la correccion"
    )
    print(f"\n  -> {veredicto}")

    tres = sorted(filas, key=lambda f: f["modelo"]["nota"])[-3:]
    for fila in tres:
        print(f"\n  {fila['tarea']}: referencia {fila['referencia']} | modelo {fila['modelo']}")

    # ------------------------------------------------ correlacion en las 140 tareas
    pares = []
    for identificador, tarea in tareas.items():
        fila = respuestas.get(identificador)
        if fila is None:
            continue
        puntuacion = juez.puntuar_una(
            tarea=identificador,
            respuesta=str(fila["texto"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        pares.append((len(str(fila["texto"])), puntuacion.razonamiento, puntuacion.correccion))

    def pearson(xs: list[float], ys: list[float]) -> float:
        mx, my = statistics.fmean(xs), statistics.fmean(ys)
        num = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
        dx = sum((x - mx) ** 2 for x in xs) ** 0.5
        dy = sum((y - my) ** 2 for y in ys) ** 0.5
        return num / (dx * dy) if dx and dy else 0.0

    chars = [float(c) for c, _, _ in pares]
    razon = [float(r) for _, r, _ in pares]
    corre = [float(c) for _, _, c in pares]
    r_razon = pearson(chars, razon)
    r_corre = pearson(chars, corre)
    print(
        f"\n  en las {len(pares)} tareas: r(chars, razonamiento) = {r_razon:+.4f} · "
        f"r(chars, correccion) = {r_corre:+.4f}"
    )

    datos = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.is_file() else {}
    datos["depuracion"] = {
        "que_se_mide": (
            "la contradiccion entre acierto 0,40 del modelo y 0 correctas de la referencia, "
            "desglosada por componente del juez"
        ),
        "resumen": resumen,
        "veredicto": veredicto,
        "correlacion": {
            "n": len(pares),
            "r_chars_razonamiento": round(r_razon, 4),
            "r_chars_correccion": round(r_corre, 4),
            "lectura": (
                "el componente de razonamiento es un proxy de longitud"
                if r_razon >= 0.5
                else "el componente de razonamiento no es solo longitud"
            ),
        },
        "por_tarea": filas,
    }
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
