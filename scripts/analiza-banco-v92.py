"""Puntua el banco entero medido por el binario y contrasta los seis items del contrato (fase 7).

# Lo que decide

* **T61** — `calidad_del_banco` con el contrato nuevo y el juez vigente.
* **T62** — `capacidad_solo_tejido`: se declara por que **no** se puede mover aqui.
* **T63** — `tareas_compuestas_resueltas`: idem, con su precio.
* **T64** — `acierto_del_banco` y `cobertura_de_categorias`.
* **T65** — la coherencia: que ningun item se quede con el contrato viejo sin decirlo (R152).
* **T67** — el delta por item y la capacidad resultante.

# Las unidades, otra vez y por escrito

La nota del banco se publica en `[0, 1]`. La capacidad pondera `calidad_del_banco` a **0,04** y
`acierto_del_banco` a **0,02**, y las dos son **estado** en `[0, 1]` con la nota directa (no hay
meta que dividir). El delta de capacidad de una nota que pasa de A a B es
`(B - A) * peso * 100` puntos porcentuales.

# Lo que NO se hace

No se comparan estos numeros con los de la ronda 91 sin declarar que son **otro banco y otro
modelo**: 140 tareas del banco canonico contra las 840 respuestas de `emergence-raw-v2.json`, y
`qwen2.5-coder-1.5b` contra `qwen2.5-3b`. La comparacion que vale es la de los dos brazos de esta
misma sesion.

Uso:
    python scripts/analiza-banco-v92.py
"""

from __future__ import annotations

import json
import pathlib
import statistics
import sys
from typing import Any

RAIZ = pathlib.Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

VOLCADO = EJEMPLOS / "calidad-banco-v92.json"
BANCO_JUEZ = EJEMPLOS / "judge-tasks.json"
SALIDA = EJEMPLOS / "calidad-banco-v92-analisis.json"

#: Las metas y los pesos de `compute-capacity.py`.
META_P50_MS = 1430.0
META_TOKENS = 15.0
META_THROUGHPUT_T_S = 40.0
PESO_LATENCIA = 0.06
PESO_TOKENS = 0.03
PESO_CALIDAD = 0.04
PESO_ACIERTO = 0.02
PESO_COBERTURA = 0.02
PESO_THROUGHPUT = 0.02

#: Los **estados publicados** de cada item antes de esta corrida, leidos de
#: `compute-capacity.py --json` (no de memoria: cuatro de los seis no coinciden con lo que uno
#: recordaria, y rellenarlos a ojo daria un delta que no es el delta).
ANTES: dict[str, float] = {
    "calidad_del_banco": 0.5645,  # policies-ab-v39.json
    "acierto_del_banco": 0.6449,  # intelligence-scaling.json
    "cobertura_de_categorias": 0.8571,  # intelligence-scaling.json
    "latencia_p50": 0.13418,  # latencia-v91.json, p50 10 657,3 ms
    "tokens_por_tarea": 0.241468,  # latencia-v91.json, 62,12 tok
    "throughput": 0.235,  # api-latency.json, 9,4 t/s de la ronda 13
}

#: La ley de latencia de la fase 4, ajustada sobre el camino de chat.
LEY_PENDIENTE_MS = 55.7081
LEY_ORDENADA_MS = 66.429
LEY_R2 = 0.9988


def percentil(valores: list[float], fraccion: float) -> float:
    """Percentil por interpolacion lineal sobre la lista ordenada."""
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    if len(ordenados) == 1:
        return ordenados[0]
    posicion = fraccion * (len(ordenados) - 1)
    bajo = int(posicion)
    alto = min(bajo + 1, len(ordenados) - 1)
    peso = posicion - bajo
    return ordenados[bajo] * (1.0 - peso) + ordenados[alto] * peso


def estado_de_latencia(p50_ms: float) -> float:
    """`min(1, META_P50_MS / p50_ms)`."""
    if p50_ms <= 0:
        return 1.0
    return min(1.0, META_P50_MS / p50_ms)


def estado_de_tokens(tokens: float) -> float:
    """`min(1, META_TOKENS / tokens)`."""
    if tokens <= 0:
        return 1.0
    return min(1.0, META_TOKENS / tokens)


def estado_de_throughput(tareas_por_s: float) -> float:
    """`min(1, tareas_por_s / META_THROUGHPUT_T_S)`."""
    if tareas_por_s <= 0:
        return 0.0
    return min(1.0, tareas_por_s / META_THROUGHPUT_T_S)


def puntuar(volcado: dict[str, Any], tareas: dict[str, Any]) -> dict[str, Any]:
    """Puntua las 280 respuestas y agrega por configuracion.

    Returns:
        `configuracion -> {nota, acierto, por_categoria, tokens, latencia, throughput, ...}`.
    """
    juez = TaskJudge()
    filas: list[dict[str, Any]] = volcado["generaciones"]
    salida: dict[str, Any] = {}
    for configuracion in volcado["configuraciones"]:
        propias = [f for f in filas if f["configuracion"] == configuracion]
        notas: list[float] = []
        correcciones: list[float] = []
        razonamientos: list[float] = []
        tokens: list[float] = []
        latencias: list[float] = []
        por_categoria: dict[str, dict[str, Any]] = {}
        for fila in propias:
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
            tokens.append(float(fila["tokens"]))
            latencias.append(float(fila["latencia_ms"]))
            categoria = str(tarea["categoria"])
            acumulado = por_categoria.setdefault(categoria, {"n": 0, "notas": [], "correctas": 0})
            acumulado["n"] += 1
            acumulado["notas"].append(veredicto.nota)
            if veredicto.nota >= juez.umbral:
                acumulado["correctas"] += 1
        resumen_categorias = {
            categoria: {
                "n": datos["n"],
                "nota": round(statistics.fmean(datos["notas"]), 4),
                "correctas": datos["correctas"],
                "acierto": round(datos["correctas"] / datos["n"], 4),
            }
            for categoria, datos in por_categoria.items()
        }
        cubiertas = sum(1 for datos in resumen_categorias.values() if datos["correctas"] > 0)
        total_ms = sum(latencias)
        salida[configuracion] = {
            "n": len(notas),
            "nota": round(statistics.fmean(notas), 4),
            "correccion": round(statistics.fmean(correcciones), 4),
            "razonamiento": round(statistics.fmean(razonamientos), 4),
            "correctas": sum(1 for n in notas if n >= juez.umbral),
            "acierto": round(
                sum(1 for n in notas if n >= juez.umbral) / len(notas) if notas else 0.0, 4
            ),
            "umbral_de_correcta": juez.umbral,
            "categorias_cubiertas": cubiertas,
            "categorias_totales": len(resumen_categorias),
            "cobertura": round(cubiertas / len(resumen_categorias), 4)
            if resumen_categorias
            else 0.0,
            "por_categoria": dict(sorted(resumen_categorias.items())),
            "tokens": {
                "media": round(statistics.fmean(tokens), 2),
                "p50": round(percentil(tokens, 0.5), 2),
                "min": min(tokens),
                "max": max(tokens),
            },
            "latencia": {
                "p50_ms": round(percentil(latencias, 0.5), 1),
                "p90_ms": round(percentil(latencias, 0.9), 1),
                "media_ms": round(statistics.fmean(latencias), 1),
                "suma_ms": round(total_ms, 1),
            },
            "throughput_tareas_por_s": round(len(latencias) / (total_ms / 1000.0), 4)
            if total_ms > 0
            else 0.0,
        }
    return salida


def contraste(agregado: dict[str, Any]) -> dict[str, Any]:
    """El delta por item, en unidades de la formula, y la capacidad resultante."""
    con = agregado["con_instruccion"]
    estado_lat = estado_de_latencia(con["latencia"]["p50_ms"])
    estado_tok = estado_de_tokens(con["tokens"]["media"])
    estado_thr = estado_de_throughput(con["throughput_tareas_por_s"])
    items = {
        "calidad_del_banco": {
            "antes": ANTES["calidad_del_banco"],
            "ahora": con["nota"],
            "peso": PESO_CALIDAD,
            "delta_puntos": round(
                (con["nota"] - ANTES["calidad_del_banco"]) * PESO_CALIDAD * 100.0, 3
            ),
        },
        "acierto_del_banco": {
            "antes": ANTES["acierto_del_banco"],
            "ahora": con["acierto"],
            "peso": PESO_ACIERTO,
            "delta_puntos": round(
                (con["acierto"] - ANTES["acierto_del_banco"]) * PESO_ACIERTO * 100.0, 3
            ),
        },
        "cobertura_de_categorias": {
            "antes": ANTES["cobertura_de_categorias"],
            "ahora": con["cobertura"],
            "peso": PESO_COBERTURA,
            "delta_puntos": round(
                (con["cobertura"] - ANTES["cobertura_de_categorias"]) * PESO_COBERTURA * 100.0, 3
            ),
        },
        "latencia_p50": {
            "antes_estado": ANTES["latencia_p50"],
            "ahora_estado": round(estado_lat, 4),
            "p50_ms": con["latencia"]["p50_ms"],
            "peso": PESO_LATENCIA,
            "delta_puntos": round((estado_lat - ANTES["latencia_p50"]) * PESO_LATENCIA * 100.0, 3),
        },
        "tokens_por_tarea": {
            "antes_estado": ANTES["tokens_por_tarea"],
            "ahora_estado": round(estado_tok, 4),
            "tokens_media": con["tokens"]["media"],
            "peso": PESO_TOKENS,
            "delta_puntos": round(
                (estado_tok - ANTES["tokens_por_tarea"]) * PESO_TOKENS * 100.0, 3
            ),
        },
        "throughput": {
            "antes_estado": ANTES["throughput"],
            "ahora_estado": round(estado_thr, 4),
            "tareas_por_s": con["throughput_tareas_por_s"],
            "meta_t_s": META_THROUGHPUT_T_S,
            "peso": PESO_THROUGHPUT,
            "delta_puntos": round((estado_thr - ANTES["throughput"]) * PESO_THROUGHPUT * 100.0, 3),
        },
    }
    suma = sum(float(item["delta_puntos"]) for item in items.values())
    return {
        "items": items,
        "suma_de_deltas": round(suma, 3),
        "nota": (
            "la suma no es la capacidad final: la capacidad se recalcula con compute-capacity.py, "
            "que aplica cada formula completa. Aqui se publica el delta por item para que se vea "
            "de donde viene"
        ),
    }


def ley_de_latencia(volcado: dict[str, Any]) -> dict[str, Any]:
    """Contrasta la ley de la fase 4 **por tarea**, no con la media.

    # Por que por tarea y no con la media

    La primera version comparaba el `p50` de latencia con la **media** de tokens y daba un cociente
    de 0,595, que parece que la ley se rompe. No se rompe: se estaba comparando la latencia de la
    tarea **mediana** con el recuento de tokens **medio**, y la media la suben las tareas que llegan
    al tope. Es el defecto de mezclar unidades, otra vez.

    Con las 140 parejas (tokens, latencia) la ley se reajusta y se compara: si la pendiente nueva
    esta cerca de la de la fase 4 y los residuos son pequenos, la ley **se sostiene** con diez veces
    mas muestra.
    """
    filas = [f for f in volcado["generaciones"] if f["configuracion"] == "con_instruccion"]
    tokens = [float(f["tokens"]) for f in filas]
    latencias = [float(f["latencia_ms"]) for f in filas]
    n = len(tokens)
    media_x = statistics.fmean(tokens)
    media_y = statistics.fmean(latencias)
    covarianza = sum((x - media_x) * (y - media_y) for x, y in zip(tokens, latencias, strict=True))
    varianza = sum((x - media_x) ** 2 for x in tokens)
    pendiente = covarianza / varianza if varianza else 0.0
    ordenada = media_y - pendiente * media_x
    varianza_y = sum((y - media_y) ** 2 for y in latencias) / n
    residuos = [y - (ordenada + pendiente * x) for x, y in zip(tokens, latencias, strict=True)]
    varianza_r = sum(r * r for r in residuos) / n
    r2 = 1.0 - varianza_r / varianza_y if varianza_y else 0.0
    # Fraccion de tareas cuya prediccion cae dentro del 15 % de su latencia medida.
    dentro = sum(
        1
        for x, y in zip(tokens, latencias, strict=True)
        if (ordenada + pendiente * x) > 0 and abs((ordenada + pendiente * x) - y) / y <= 0.15
    )
    return {
        "fase_4": {
            "pendiente_ms_por_token": LEY_PENDIENTE_MS,
            "ordenada_ms": LEY_ORDENADA_MS,
            "r2": LEY_R2,
            "muestras": 20,
        },
        "reajustada_con_140": {
            "pendiente_ms_por_token": round(pendiente, 4),
            "ordenada_ms": round(ordenada, 2),
            "r2": round(r2, 4),
            "residuo_tipico_ms": round(varianza_r**0.5, 2),
        },
        "delta_de_la_pendiente_pct": round((pendiente / LEY_PENDIENTE_MS - 1.0) * 100.0, 2),
        "tareas_dentro_del_15_pct": int(dentro),
        "tareas": n,
        "se_sostiene": bool(dentro / n >= 0.90) if n else False,
        "nota": (
            "el contraste se hace pareja a pareja. Comparar el p50 de latencia con la media de "
            "tokens da 0,595 y parece una refutacion: es un error de unidades, porque el p50 es la "
            "tarea mediana y la media la suben las que llegan al tope"
        ),
    }


def main() -> int:
    """Puntua, contrasta y escribe el analisis."""
    volcado = json.loads(VOLCADO.read_text(encoding="utf-8"))
    if not volcado.get("completo"):
        print("x el volcado esta incompleto: no se puntua", file=sys.stderr)
        return 1
    tareas = {str(t["id"]): t for t in json.loads(BANCO_JUEZ.read_text(encoding="utf-8"))["tareas"]}

    agregado = puntuar(volcado, tareas)
    delta = contraste(agregado)
    ley = ley_de_latencia(volcado)

    print(f"=== el banco entero, {agregado['con_instruccion']['n']} tareas por brazo ===")
    for configuracion, datos in agregado.items():
        print(
            f"  {configuracion:16s} nota={datos['nota']:.4f} acierto={datos['acierto']:.4f} "
            f"cobertura={datos['cobertura']:.4f} tok={datos['tokens']['media']:6.2f} "
            f"p50={datos['latencia']['p50_ms']:8.1f} t/s={datos['throughput_tareas_por_s']:.4f}"
        )

    print("\n=== el delta por item, en puntos de la formula ===")
    for nombre, item in delta["items"].items():
        print(f"  {nombre:26s} peso {item['peso']:.2f}  delta {item['delta_puntos']:+7.3f}")
    print(f"  {'suma':26s}             {delta['suma_de_deltas']:+7.3f}")

    print("\n=== la ley de latencia, contrastada por tarea con las 140 ===")
    fase4 = ley["fase_4"]
    nueva = ley["reajustada_con_140"]
    print(
        f"  fase 4: {fase4['pendiente_ms_por_token']} ms/token + {fase4['ordenada_ms']} ms "
        f"(R2 {fase4['r2']}, {fase4['muestras']} muestras)"
    )
    print(
        f"  con 140: {nueva['pendiente_ms_por_token']} ms/token + {nueva['ordenada_ms']} ms "
        f"(R2 {nueva['r2']})"
    )
    print(
        f"  delta de la pendiente {ley['delta_de_la_pendiente_pct']:+} % | "
        f"{ley['tareas_dentro_del_15_pct']}/{ley['tareas']} dentro del 15 % | "
        f"se sostiene: {ley['se_sostiene']}"
    )

    print("\n=== por categoria, con instruccion ===")
    for categoria, datos in agregado["con_instruccion"]["por_categoria"].items():
        print(
            f"  {categoria:18s} n={datos['n']:3d} nota={datos['nota']:.4f} "
            f"correctas={datos['correctas']:2d} acierto={datos['acierto']:.4f}"
        )

    salida = {
        "generado_por": "scripts/analiza-banco-v92.py",
        "ronda": 92,
        "fase": 7,
        "regla": "R138 + R152 + R8 · los seis items del mismo contrato, medidos juntos",
        "juez": "TaskJudge de tres componentes (el vigente, R138), banco canonico judge-tasks.json",
        "volcado": str(VOLCADO.relative_to(RAIZ)),
        "modelo": volcado["modelo"],
        "contrato_de_generacion": {
            "instruccion": volcado["instruccion_del_contrato"],
            "sha256": volcado["sha256_de_la_instruccion"],
            "max_tokens": volcado["max_tokens"],
            "plantilla": "chat (mensaje de sistema + enunciado) en `con_instruccion`",
        },
        "brazos": agregado,
        "delta_por_item": delta,
        "ley_de_latencia": ley,
        "no_medidos_aqui": {
            "capacidad_solo_tejido": (
                "mide el tejido contra una celula sola sobre el banco compuesto; una sola celula "
                "no puede medirlo y su `p = 0,125` sigue siendo no medible (R126)"
            ),
            "tareas_compuestas_resueltas": (
                "244 generaciones sobre el banco compuesto, fuera del presupuesto de la ronda "
                "(V90-4); conserva su valor y su contrato viejo, declarado"
            ),
        },
        "no_comparable_con_la_ronda_91": (
            "aqui 140 tareas del banco canonico con qwen2.5-coder-1.5b; la ronda 91 uso las 840 "
            "respuestas de emergence-raw-v2.json con qwen2.5-3b. Un numero que sube al cambiar de "
            "banco no es un numero que sube"
        ),
    }
    SALIDA.write_text(
        json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
