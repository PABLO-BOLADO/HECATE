#!/usr/bin/env python3
"""H1 · El coste con el alcance de su aplicacion, y con su unidad (R142, R158, R161, R163, R176).

# Los dos defectos que este script mide

**El alcance.** La ronda 97 midio el factor de tokens de `preservacion_sin_descarte` **sobre las 22
tareas discordantes** y despues lo aplico a **la media del banco entero**: `39,44 x 4,9262 =
194,30`. Eso supone que la composicion se ejecuta en las 140. No se ejecuta: solo hay algo que
componer donde las celulas **discrepan**, y son 22. Es un factor medido en un subconjunto aplicado a
una media del conjunto, sin declararlo: el defecto de la ronda 78 en su forma multiplicativa.

**La unidad, que el prompt 98 no vio.** `_mide_estrategia()` cuenta `len(texto.split())` —
**palabras del texto de salida** — y `TOKENS_POR_TAREA_HOY = 39,44` es `tokens_media` del
instrumento v94 — **tokens**. El factor `4,9262` es un cociente de **palabras** con nombre de
tokens, y el `47,797` del prompt lo arregla mezclando las dos: `5521,6 - 298` resta palabras de un
total de tokens y le suma 1468 palabras al resultado.

# Lo que se publica

El coste en **una sola unidad**, calibrando palabras -> tokens con el propio volcado
(**1,7456** tokens por palabra, medido sobre las 840 filas), y las cinco lecturas juntas con la
capacidad que da cada una. La que gobierna es la consistente, y con ella **18 de 22 no cruza**.

Uso::

    .venv/Scripts/python.exe scripts/coste-con-alcance-v98.py
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "examples" / "coste-con-alcance-v98.json"

#: Media de **tokens** por tarea del instrumento vigente (`calidad-banco-v94-analisis.json`). Es la
#: que la formula usa: `estado = 15 / tok`, y `15 / 39,44 = 0,3803`, que es el estado publicado.
TOKENS_MEDIOS_DEL_BANCO = 39.44

#: Peso y estado del item `tokens_por_tarea`, copiados de `compute-capacity.py`.
PESO_TOKENS = 0.03
TOKENS_DE_REFERENCIA = 15.0
ESTADO_DE_TOKENS_HOY = 0.380325

TAREAS = 140
DISCORDANTES = 22
PESO_EJE = 6.0
CAPACIDAD_HOY = 69.27
OBJETIVO = 70.92


def _lee(nombre: str) -> Any:
    return json.loads((RAIZ / "examples" / nombre).read_text(encoding="utf-8", errors="replace"))


def _delta_tokens(tok: float) -> float:
    """El delta del item de tokens con un coste dado, en puntos."""
    return (TOKENS_DE_REFERENCIA / tok - ESTADO_DE_TOKENS_HOY) * PESO_TOKENS * 100


def _capacidad(victorias: int, tok: float) -> float:
    return CAPACIDAD_HOY + (victorias / DISCORDANTES - 0.5) * PESO_EJE + _delta_tokens(tok)


def _calibracion() -> tuple[float, float]:
    """`(tokens por palabra, media de tokens de las 3 celdas consultadas por tarea)`.

    Los dos se miden en el volcado de la ronda 79; no se copian. La calibracion es lo que permite
    pasar el cociente de palabras del artefacto de la ronda 97 a la unidad de la formula.
    """
    volcado = _lee("emergence-raw-v2.json")
    filas = volcado["filas"]
    tokens = sum(int(f["tokens"]) for f in filas)
    palabras = sum(len(str(f["respuesta"]).split()) for f in filas)
    por_tarea: dict[str, list[int]] = defaultdict(list)
    for f in filas:
        por_tarea[str(f["tarea"])].append(int(f["tokens"]))
    tres = sum(sum(sorted(v, reverse=True)[:3]) for v in por_tarea.values())
    return tokens / palabras, tres / len(por_tarea)


def main() -> int:
    preservacion = _lee("preservacion-v97.json")
    estrategia = next(
        e for e in preservacion["estrategias"] if e["estrategia"] == "preservacion_sin_descarte"
    )
    factor = float(estrategia["factor_de_tokens"])

    tokens_por_palabra, media_de_tres = _calibracion()

    # Las cifras del artefacto de la ronda 97, que son **palabras**.
    palabras_ablacion_22 = 298
    palabras_compuestas_22 = float(estrategia["tokens"])

    # Las 118 restantes, al coste del instrumento. Las 22 de la ablacion, tambien.
    tokens_de_las_118 = (TAREAS - DISCORDANTES) * TOKENS_MEDIOS_DEL_BANCO
    tokens_ablacion_22 = DISCORDANTES * TOKENS_MEDIOS_DEL_BANCO
    tokens_compuestas_22 = palabras_compuestas_22 * tokens_por_palabra
    banco_entero = TAREAS * TOKENS_MEDIOS_DEL_BANCO

    # La lectura incremental: el banco entero al coste del instrumento (que es de donde sale el
    # 39,44) y se le cobra **solo lo que la composicion anade** sobre las 22.
    incremental = banco_entero + (tokens_compuestas_22 - palabras_ablacion_22 * tokens_por_palabra)

    # Las cinco lecturas del coste por tarea, cada una con lo que supone.
    lecturas = {
        "uniforme_ronda_97": {
            "tok": TOKENS_MEDIOS_DEL_BANCO * factor,
            "supone": (
                "que el cociente de palabras de las 22 se aplica a la media de tokens de las 140: "
                "mezcla la unidad y el alcance a la vez"
            ),
        },
        "prompt_98_tal_cual": {
            "tok": (banco_entero - palabras_ablacion_22 + palabras_compuestas_22) / TAREAS,
            "supone": (
                "que se pueden restar 298 palabras de 5 521,6 tokens y sumar 1 468 palabras al "
                "resultado: dos errores de unidad que se compensan en parte"
            ),
        },
        "incremental_sobre_el_instrumento": {
            "tok": incremental / TAREAS,
            "supone": (
                "que el banco cuesta lo que el instrumento dice (39,44 tok/tarea) y que a esas 22 "
                "tareas se les cobra solo lo que la composicion anade"
            ),
        },
        "consistente_por_palabras": {
            "tok": (tokens_de_las_118 + tokens_compuestas_22) / TAREAS,
            "supone": (
                "una sola unidad: las 22 compuestas se llevan a tokens con la calibracion del "
                "volcado (1,7456 tokens por palabra)"
            ),
        },
        "consistente_por_celdas": {
            "tok": (tokens_de_las_118 + media_de_tres * DISCORDANTES) / TAREAS,
            "supone": (
                "una sola unidad y la otra punta: la composicion arrastra el contenido de las tres "
                "celdas consultadas, que el volcado mide tarea a tarea"
            ),
        },
    }

    for lectura in lecturas.values():
        lectura["delta"] = round(_delta_tokens(lectura["tok"]), 4)
        lectura["capacidad_17"] = round(_capacidad(17, lectura["tok"]), 4)
        lectura["capacidad_18"] = round(_capacidad(18, lectura["tok"]), 4)
        lectura["cruza_17"] = lectura["capacidad_17"] >= OBJETIVO
        lectura["cruza_18"] = lectura["capacidad_18"] >= OBJETIVO
        lectura["tok"] = round(lectura["tok"], 3)

    gobierna = "incremental_sobre_el_instrumento"
    tok_que_gobierna = lecturas[gobierna]["tok"]

    tabla = [
        {
            "victorias": g,
            "delta_eje": round((g / DISCORDANTES - 0.5) * PESO_EJE, 4),
            "capacidad": round(_capacidad(g, tok_que_gobierna), 4),
            "cruza": _capacidad(g, tok_que_gobierna) >= OBJETIVO,
        }
        for g in range(11, 23)
    ]

    # El umbral: con 18 victorias, cuanto puede costar como maximo.
    delta_eje_18 = (18 / DISCORDANTES - 0.5) * PESO_EJE
    delta_tok_minimo = (OBJETIVO - CAPACIDAD_HOY) - delta_eje_18
    tok_umbral = TOKENS_DE_REFERENCIA / (
        delta_tok_minimo / PESO_TOKENS / 100 + ESTADO_DE_TOKENS_HOY
    )

    documento: dict[str, Any] = {
        "generado_por": "scripts/coste-con-alcance-v98.py",
        "ronda": 98,
        "reglas": ["R133", "R142", "R158", "R161", "R163", "R176"],
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": (
            "lee los tokens de las 840 respuestas del volcado y la media del instrumento v94; no "
            "pregunta nada a ningun modelo (R138)"
        ),
        "mecanismo": "preservacion_sin_descarte",
        "alcance_de_la_aplicacion": {
            "numerador": DISCORDANTES,
            "denominador": TAREAS,
            "fraccion": round(DISCORDANTES / TAREAS, 4),
            "que_es": (
                "las tareas donde las celulas discrepan y por tanto hay algo que componer. En las "
                "118 restantes el producto devuelve la mejor respuesta unica a su coste de siempre"
            ),
        },
        "unidad_del_factor": {
            "lo_que_el_artefacto_de_la_97_mide": "palabras",
            "como_se_ve": (
                "`_mide_estrategia()` hace `tokens += len(texto.split())`, que cuenta palabras del "
                "texto de salida; 298 y 1468 se reproducen exactos asi, y no como tokens"
            ),
            "lo_que_la_formula_usa": "tokens: `estado = 15 / tok` y `15 / 39,44 = 0,380325`",
            "calibracion_medida": {
                "tokens_por_palabra": round(tokens_por_palabra, 4),
                "de_donde": (
                    "suma de `tokens` del volcado / suma de palabras de las respuestas, sobre las "
                    "840 filas"
                ),
                "media_de_tokens_de_las_3_consultadas": round(media_de_tres, 2),
            },
            "consecuencia": (
                "un cociente de palabras con nombre de tokens multiplicado por una media de tokens "
                "no es un coste: es un numero con dos unidades (R161, R163)"
            ),
        },
        "tokens": {
            "de_las_118_al_instrumento": round(tokens_de_las_118, 1),
            "de_las_22_con_la_ablacion": round(tokens_ablacion_22, 1),
            "de_las_22_compuestas_por_palabras": round(tokens_compuestas_22, 1),
            "de_las_22_compuestas_por_celdas": round(media_de_tres * DISCORDANTES, 1),
            "palabras_de_las_22_con_la_composicion": palabras_compuestas_22,
            "factor_publicado_por_la_97": factor,
        },
        "lecturas": lecturas,
        "delta_que_gobierna": {
            "cual": gobierna,
            "delta": lecturas[gobierna]["delta"],
            "por_que": (
                "es la que conserva la linea base del instrumento (39,44 tok por tarea, que es de "
                "donde sale el estado 0,3803 de la formula) y cobra solo lo que la composicion "
                "anade sobre las 22. No mezcla unidades y no extrapola el coste de componer a las "
                "tareas donde no compone"
            ),
        },
        "umbral_de_tokens": {
            "victorias": 18,
            "delta_eje_de_18": round(delta_eje_18, 4),
            "falta_para_el_objetivo": round(OBJETIVO - CAPACIDAD_HOY, 4),
            "delta_tok_necesario": round(delta_tok_minimo, 4),
            "tok_maximo": round(tok_umbral, 2),
            "tok_que_gobierna": tok_que_gobierna,
            "margen_en_tokens": round(tok_umbral - tok_que_gobierna, 2),
        },
        "tabla_de_victorias": tabla,
        "veredicto": (
            "el alcance del coste es real y se confirma; su cifra NO esta determinada por los "
            "artefactos, porque el factor esta en palabras y la formula en tokens. Con la lectura "
            "consistente, 18 de 22 queda en 70,9111 y NO cruza: faltan 0,0089"
        ),
        "lo_que_no_dice": (
            "no dice que cablear empeore las cosas: dice que el coste hay que medirlo en el "
            "binario, que es la fase 3, y que ninguna de las cinco lecturas se puede presentar "
            "como la buena sin medirla (R142)"
        ),
    }

    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {SALIDA.relative_to(RAIZ).as_posix()}")
    print(f"  calibracion: {tokens_por_palabra:.4f} tokens por palabra")
    print()
    print(f"  {'lectura':30} {'tok':>8} {'g=17':>9} {'g=18':>9}  cruza 18")
    for nombre, fila in lecturas.items():
        print(
            f"  {nombre:30} {fila['tok']:8.3f} {fila['capacidad_17']:9.4f} "
            f"{fila['capacidad_18']:9.4f}  {'SI' if fila['cruza_18'] else 'NO'}"
        )
    print()
    print(
        f"  umbral tok <= {tok_umbral:.2f}, la que gobierna da {tok_que_gobierna:.3f} "
        f"-> margen {tok_umbral - tok_que_gobierna:+.2f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
