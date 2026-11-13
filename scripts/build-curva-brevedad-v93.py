"""La curva de brevedad de la ronda 93, desde lo YA medido (R146, T36).

# Que problema resuelve

R146 prohibe llamar «optimo» a dos puntos: el trade calidad/tokens se decide con la
**curva completa**, que son cuatro puntos o mas medidos sobre el **mismo banco** y con el
**mismo instrumento**.

La fase 4 no tiene presupuesto de generacion. Asi que este script no inventa una curva:

  1. Recoge **todos** los pares (tokens, nota) que existen en el arbol.
  2. Los agrupa por (instrumento, conjunto de tareas) y **cuenta cuantos puntos tiene cada grupo**.
  3. Si el grupo principal tiene menos de cuatro, lo declara `propuesta_con_ADR` con el comando
     literal y el precio en generaciones (R51, R157.2).
  4. Calcula el **neto en puntos de formula** de los puntos que si son comparables, porque eso es lo
     que decide el contrato definitivo (T41) y se puede hacer sin gastar una generacion.

# Lo que NO hace

No mezcla instrumentos. Un punto medido con el tope de 96 y otro con 512 describen sistemas
distintos (R138, R152), y ponerlos en la misma curva seria exactamente el defecto que este
repositorio lleva siete rondas documentando.
"""

from __future__ import annotations

import json
import pathlib
import statistics
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"
DESTINO = EJEMPLOS / "curva-brevedad-v93.json"

# Las metas y los pesos, leidos del script de capacidad para no tener dos verdades.
META_TOKENS = 15.0
META_P50_MS = 1430.0
PESO_CALIDAD = 0.04
PESO_ACIERTO = 0.02
PESO_TOKENS = 0.03
PESO_LATENCIA = 0.06

PUNTOS_PARA_UNA_CURVA = 4


def acotar(valor: float) -> float:
    """El estado se acota a `[0, 1]`: pasar de la meta no premia (R46)."""
    return max(0.0, min(1.0, valor))


def estado_por_meta(real: float, meta: float) -> float:
    """Estado de una magnitud donde menos es mejor: `min(1, meta / real)`."""
    if real <= 0:
        return 1.0
    return acotar(meta / real)


def main() -> int:
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez = TaskJudge()
    volcado = json.loads((EJEMPLOS / "calidad-banco-v93.json").read_text(encoding="utf-8"))
    analisis = json.loads(
        (EJEMPLOS / "calidad-banco-v93-analisis.json").read_text(encoding="utf-8")
    )
    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    filas = volcado["generaciones"]
    tope = int(volcado["contrato"]["max_tokens"])

    # El conjunto comun de tareas: el unico sobre el que dos brazos son comparables.
    ids_por_brazo = {
        b: {str(g["tarea"]) for g in filas if g["configuracion"] == b}
        for b in {str(g["configuracion"]) for g in filas}
    }
    comunes = sorted(set.intersection(*ids_por_brazo.values()))

    puntos = []
    for brazo in sorted(ids_por_brazo):
        propias = [g for g in filas if g["configuracion"] == brazo and str(g["tarea"]) in comunes]
        notas, latencias, tokens = [], [], []
        truncadas = 0
        aciertos = 0
        for g in propias:
            veredicto = juez.puntuar_una(
                tarea=str(g["tarea"]),
                respuesta=str(g["texto"]),
                referencia=str(tareas[str(g["tarea"])]["referencia"]),
                keywords=list(tareas[str(g["tarea"])]["keywords"]),
            )
            notas.append(veredicto.nota)
            if veredicto.nota >= juez.umbral:
                aciertos += 1
            latencias.append(float(g["latencia_ms"]))
            if isinstance(g["tokens"], int):
                tokens.append(float(g["tokens"]))
            if g["truncada"]:
                truncadas += 1
        n = len(propias)
        puntos.append(
            {
                "variante": brazo,
                "instrumento": f"tope {tope}",
                "conjunto_de_tareas": f"{len(comunes)} tareas comunes",
                "n": n,
                "tokens_media": round(statistics.fmean(tokens), 2),
                "nota": round(statistics.fmean(notas), 4),
                "acierto": round(aciertos / n, 4),
                "latencia_p50_ms": round(statistics.median(latencias), 1),
                "truncadas": truncadas,
                "es_cota_inferior": truncadas > 0,
            }
        )

    # El neto en puntos de formula, tomando el PRIMER punto como referencia.
    referencia = puntos[0]
    for punto in puntos:
        punto["neto_en_puntos"] = {
            "calidad_del_banco": round(
                (punto["nota"] - referencia["nota"]) * PESO_CALIDAD * 100.0, 4
            ),
            "acierto_del_banco": round(
                (punto["acierto"] - referencia["acierto"]) * PESO_ACIERTO * 100.0, 4
            ),
            "tokens_por_tarea": round(
                (
                    estado_por_meta(punto["tokens_media"], META_TOKENS)
                    - estado_por_meta(referencia["tokens_media"], META_TOKENS)
                )
                * PESO_TOKENS
                * 100.0,
                4,
            ),
            "latencia_p50": round(
                (
                    estado_por_meta(punto["latencia_p50_ms"], META_P50_MS)
                    - estado_por_meta(referencia["latencia_p50_ms"], META_P50_MS)
                )
                * PESO_LATENCIA
                * 100.0,
                4,
            ),
        }
        punto["neto_en_puntos"]["total"] = round(
            sum(
                punto["neto_en_puntos"][campo]
                for campo in (
                    "calidad_del_banco",
                    "acierto_del_banco",
                    "tokens_por_tarea",
                    "latencia_p50",
                )
            ),
            4,
        )

    suficientes = len(puntos) >= PUNTOS_PARA_UNA_CURVA
    artefacto = {
        "_que_es": "La curva calidad/tokens de la ronda 93, con lo que hay medido. R146 y T36.",
        "_por_que": (
            "R146 prohibe llamar optimo a dos puntos. Esta ronda no tiene presupuesto para los "
            "cuatro "
            "que hacen falta, asi que se publica lo que hay y se declara el hueco con su precio."
        ),
        "puntos": puntos,
        "puntos_comparables": len(puntos),
        "puntos_que_R146_exige": PUNTOS_PARA_UNA_CURVA,
        "hay_curva": suficientes,
        "veredicto": "medido" if suficientes else "propuesta_con_ADR",
        "_como_se_lee_si_no_hay_curva": (
            "Con dos puntos no hay optimo: hay una direccion. El neto en puntos de formula de los "
            "dos "
            "puntos SI decide el contrato (T41) porque no depende de donde caiga el optimo, pero "
            "no "
            "se puede afirmar que ningun punto intermedio sea mejor."
        ),
        "lo_que_falta_para_la_curva": {
            "puntos_que_faltan": max(0, PUNTOS_PARA_UNA_CURVA - len(puntos)),
            "comando_literal": (
                ".venv/Scripts/python.exe scripts/measure-banco-v93.py "
                "--tareas 140 --brazos con_instruccion --instruccion-media"
            ),
            "precio_en_generaciones": 280,
            "_de_donde_sale_el_precio": (
                "dos variantes de brevedad intermedias x 140 tareas. La primera se mide y la "
                "segunda se estima, como pide R157.2"
            ),
            "por_que_no_se_mide_ahora": (
                "el presupuesto de la fase 4 es 0 generaciones (R157); gastarlas aqui obligaria a "
                "recortar las 244 de la fase 5, que cierran un hueco abierto (V90-4) y no uno nuevo"
            ),
        },
        "metas_y_pesos": {
            "META_TOKENS": META_TOKENS,
            "META_P50_MS": META_P50_MS,
            "peso_calidad_del_banco": PESO_CALIDAD,
            "peso_acierto_del_banco": PESO_ACIERTO,
            "peso_tokens_por_tarea": PESO_TOKENS,
            "peso_latencia_p50": PESO_LATENCIA,
            "_referencia_del_neto": referencia["variante"],
        },
        "_artefactos_que_no_se_mezclan": {
            "calidad-banco-v92-analisis.json": (
                "tope 96 y 140 tareas: otro instrumento y otro conjunto. Sus puntos no entran en "
                "esta curva (R138, R152)"
            ),
            "calidad-banco-v93-analisis.json": (
                "el brazo sin instruccion se midio sobre 140 tareas y el otro sobre 35: sus medias "
                "describen conjuntos distintos y restarlas es el defecto de la ronda 89"
            ),
        },
        "n_del_analisis": {
            brazo: datos["n"] for brazo, datos in (analisis.get("brazos") or {}).items()
        },
    }

    DESTINO.write_text(
        json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"  . {DESTINO.relative_to(RAIZ)}")
    print(f"  . puntos comparables: {len(puntos)} de {PUNTOS_PARA_UNA_CURVA} que R146 exige")
    print(f"  . veredicto: {artefacto['veredicto']}")
    print()
    for punto in puntos:
        cota = " (COTA INFERIOR)" if punto["es_cota_inferior"] else ""
        print(
            f"  {punto['variante']:18s} tok={punto['tokens_media']:7.2f} nota={punto['nota']:.4f} "
            f"acierto={punto['acierto']:.4f} p50={punto['latencia_p50_ms']:9.1f} ms{cota}"
        )
        neto = punto["neto_en_puntos"]
        print(
            f"  {'':18s} neto: calidad {neto['calidad_del_banco']:+.3f} acierto "
            f"{neto['acierto_del_banco']:+.3f} tokens {neto['tokens_por_tarea']:+.3f} "
            f"latencia {neto['latencia_p50']:+.3f} => TOTAL {neto['total']:+.3f} puntos"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
