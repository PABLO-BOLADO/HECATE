"""Puntua la curva de la fase 6 y la contrasta con P5 (ronda 92; R138, R143, R146).

# Que hace

Lee `examples/curva-calidad-tokens-v92.json`, puntua cada respuesta con el **juez vigente de tres
componentes** (`TaskJudge`, el mismo de la ronda 91: R138) y escribe
`examples/curva-calidad-tokens-v92-analisis.json` con la curva completa.

# Las unidades, que es donde se mezcla todo

La nota se convierte en puntos de **dos maneras** y el artefacto las separa a proposito:

* **unidades de la formula** — `calidad_del_banco` pesa **0,04** en `compute-capacity.py`. Es la
  cifra que decide si la palanca mueve la capacidad, y es la que usa `techo-v91.md` cuando resta
  `−0,42` por la caida de calidad.
* **sensibilidad declarada** — el neto se publica tambien con la nota a 0,10 · 0,15 · 0,20, para que
  se vea que la conclusion no depende del peso elegido. **No se elige el que conviene**: el que
  manda es 0,04, porque es el de la formula.

La ronda 91 publico su neto con la nota a 0,15 (`peso_nota_en_el_neto = 0.15`), que es un
instrumento de **decision**, no la formula. Por eso su `+4,115` y el neto de aqui no son la misma
cifra y no se comparan: se publican los dos con su unidad delante.

# Lo que contrasta

* **P5** — `calidad_del_banco` con el contrato nuevo queda en **0,46 ± 0,05**.
* **R146** — la curva completa: `tokens · nota · latencia · neto`, con el optimo marcado.
* **T59** — las tareas que pierden acierto con el formato corto.

Uso:
    python scripts/analiza-curva-v92.py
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

CURVA = EJEMPLOS / "curva-calidad-tokens-v92.json"
BANCO_JUEZ = EJEMPLOS / "judge-tasks.json"
FASE_3 = EJEMPLOS / "binario-v92.json"
SALIDA = EJEMPLOS / "curva-calidad-tokens-v92-analisis.json"

#: `META_P50_MS` y `META_TOKENS` de `compute-capacity.py`, y sus pesos en la formula.
META_P50_MS = 1430.0
META_TOKENS = 15.0
PESO_LATENCIA = 0.06
PESO_TOKENS = 0.03
PESO_CALIDAD = 0.04

#: La ley de latencia medida en la fase 4 con el contrato nuevo (`examples/latencia-v92.json`).
LEY_PENDIENTE_MS = 55.7081
LEY_ORDENADA_MS = 66.429
LEY_R2 = 0.9988

#: Los pesos con los que se publica la sensibilidad del neto. El primero es el de la formula.
PESOS_DE_LA_NOTA = (0.04, 0.10, 0.15, 0.20)

#: La banda de P5.
P5_CENTRO = 0.46
P5_RADIO = 0.05

BASE = "larga"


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
    """`min(1, META_P50_MS / p50_ms)`: la misma formula que la capacidad."""
    if p50_ms <= 0:
        return 1.0
    return min(1.0, META_P50_MS / p50_ms)


def estado_de_tokens(tokens: float) -> float:
    """`min(1, META_TOKENS / tokens)`: idem."""
    if tokens <= 0:
        return 1.0
    return min(1.0, META_TOKENS / tokens)


def puntuar(volcado: dict[str, Any], tareas: dict[str, Any]) -> dict[str, Any]:
    """Puntua cada generacion y agrega por variante.

    Returns:
        Un diccionario `variante -> {nota, correccion, razonamiento, tokens, por_tarea, ...}`.
    """
    juez = TaskJudge()
    filas: list[dict[str, Any]] = volcado["generaciones"]
    agregado: dict[str, Any] = {}
    for nombre in volcado["variantes"]:
        propias = [f for f in filas if f["variante"] == nombre]
        notas: list[float] = []
        correcciones: list[float] = []
        razonamientos: list[float] = []
        tokens: list[int] = []
        latencias: list[float] = []
        por_tarea: dict[str, dict[str, float]] = {}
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
            tokens.append(int(fila["tokens"]))
            latencias.append(float(fila["latencia_ms"]))
            por_tarea[str(fila["tarea"])] = {
                "nota": round(veredicto.nota, 4),
                "correccion": round(veredicto.correccion, 4),
                "razonamiento": round(veredicto.razonamiento, 4),
                "tokens": float(fila["tokens"]),
            }
        agregado[nombre] = {
            "n": len(notas),
            "nota": round(statistics.fmean(notas), 4),
            "correccion": round(statistics.fmean(correcciones), 4),
            "razonamiento": round(statistics.fmean(razonamientos), 4),
            "correctas": sum(1 for n in notas if n >= juez.umbral),
            "umbral_de_correcta": juez.umbral,
            "tokens": {
                "media": round(statistics.fmean(tokens), 2),
                "mediana": round(statistics.median(tokens), 2),
                "min": min(tokens),
                "max": max(tokens),
            },
            "latencia": {
                "p50_ms": round(percentil(latencias, 0.5), 1),
                "media_ms": round(statistics.fmean(latencias), 1),
                "p50_por_la_ley_ms": round(
                    LEY_PENDIENTE_MS * statistics.fmean(tokens) + LEY_ORDENADA_MS, 1
                ),
            },
            "por_tarea": por_tarea,
        }
    return agregado


def puntos(agregado: dict[str, Any], nombre: str, peso_nota: float) -> dict[str, float]:
    """Los sumandos del neto de una variante frente a la base, en unidades de la formula."""
    base = agregado[BASE]
    esta = agregado[nombre]
    d_latencia = estado_de_latencia(esta["latencia"]["p50_ms"]) - estado_de_latencia(
        base["latencia"]["p50_ms"]
    )
    d_tokens = estado_de_tokens(esta["tokens"]["media"]) - estado_de_tokens(base["tokens"]["media"])
    d_nota = float(esta["nota"]) - float(base["nota"])
    sumando_latencia = d_latencia * PESO_LATENCIA * 100.0
    sumando_tokens = d_tokens * PESO_TOKENS * 100.0
    sumando_nota = d_nota * peso_nota * 100.0
    return {
        "latencia": round(sumando_latencia, 3),
        "tokens": round(sumando_tokens, 3),
        "nota": round(sumando_nota, 3),
        "neto": round(sumando_latencia + sumando_tokens + sumando_nota, 3),
    }


def curva(agregado: dict[str, Any]) -> list[dict[str, Any]]:
    """Arma la curva ordenada por tokens medios, con el neto de cada punto."""
    filas: list[dict[str, Any]] = []
    for nombre, datos in agregado.items():
        neto = puntos(agregado, nombre, PESO_CALIDAD)
        filas.append(
            {
                "punto": nombre,
                "tokens": datos["tokens"]["media"],
                "nota": datos["nota"],
                "correccion": datos["correccion"],
                "razonamiento": datos["razonamiento"],
                "p50_ms": datos["latencia"]["p50_ms"],
                "p50_por_la_ley_ms": datos["latencia"]["p50_por_la_ley_ms"],
                "estado_latencia": round(estado_de_latencia(datos["latencia"]["p50_ms"]), 4),
                "estado_tokens": round(estado_de_tokens(datos["tokens"]["media"]), 4),
                "sumandos_del_neto": neto,
                "puntos_netos": neto["neto"],
            }
        )
    filas.sort(key=lambda f: float(f["tokens"]))
    return filas


def contraste_p5(agregado: dict[str, Any]) -> dict[str, Any]:
    """Contrasta P5: `calidad_del_banco` con el contrato nuevo, en 0,46 ± 0,05."""
    medida = float(agregado["corta"]["nota"])
    dentro = abs(medida - P5_CENTRO) <= P5_RADIO
    return {
        "prediccion": f"calidad_del_banco con el contrato nuevo en {P5_CENTRO} +/- {P5_RADIO}",
        "medido_en_la_variante": "corta",
        "medido": medida,
        "banda": [round(P5_CENTRO - P5_RADIO, 4), round(P5_CENTRO + P5_RADIO, 4)],
        "dentro_de_la_banda": dentro,
        "veredicto": "confirmada" if dentro else "falsada",
        "por_que": (
            "la banda se escribio en el prompt antes de medir. Si la nota cae fuera, la curva "
            "de la ronda 91 no se reproduce en el binario y el formato no se adopta por esa via"
        ),
    }


def pierden_acierto(agregado: dict[str, Any]) -> dict[str, Any]:
    """T59: las tareas en las que el formato corto pierde acierto frente a la base."""
    base = agregado[BASE]["por_tarea"]
    corta = agregado["corta"]["por_tarea"]
    pierden: list[dict[str, Any]] = []
    for identificador, fila in corta.items():
        antes = base[identificador]
        if fila["nota"] < antes["nota"] - 1e-9:
            pierden.append(
                {
                    "tarea": identificador,
                    "nota_base": antes["nota"],
                    "nota_corta": fila["nota"],
                    "delta": round(fila["nota"] - antes["nota"], 4),
                    "tokens_base": antes["tokens"],
                    "tokens_corta": fila["tokens"],
                }
            )
    proporcion = len(pierden) / len(corta)
    return {
        "tareas": len(corta),
        "pierden": len(pierden),
        "proporcion": round(proporcion, 4),
        "no_es_universal": proporcion > 0.30,
        "detalle": sorted(pierden, key=lambda f: float(f["delta"])),
    }


def reproducibilidad(agregado: dict[str, Any]) -> dict[str, Any]:
    """Compara los tokens de `corta` y `larga` con los de la fase 3 (mismas 20 tareas)."""
    fase_3 = json.loads(FASE_3.read_text(encoding="utf-8"))["generaciones"]
    previo: dict[str, list[int]] = {"corta": [], "larga": []}
    for fila in fase_3:
        clave = "larga" if fila["configuracion"] == "sin_instruccion" else "corta"
        previo[clave].append(int(fila["tokens"]))
    salida: dict[str, Any] = {}
    for nombre in ("corta", "larga"):
        ahora = float(agregado[nombre]["tokens"]["media"])
        antes = statistics.fmean(previo[nombre])
        salida[nombre] = {
            "media_fase_3": round(antes, 2),
            "media_fase_6": ahora,
            "delta_relativo_pct": round((ahora - antes) / antes * 100.0, 2) if antes else 0.0,
        }
    return salida


def main() -> int:
    """Puntua, contrasta P5 y escribe el analisis."""
    volcado = json.loads(CURVA.read_text(encoding="utf-8"))
    if not volcado.get("completo"):
        print("x el volcado esta incompleto: no se puntua", file=sys.stderr)
        return 1
    tareas = {str(t["id"]): t for t in json.loads(BANCO_JUEZ.read_text(encoding="utf-8"))["tareas"]}

    agregado = puntuar(volcado, tareas)
    filas = curva(agregado)
    p5 = contraste_p5(agregado)
    perdidas = pierden_acierto(agregado)
    repro = reproducibilidad(agregado)
    optimo = max(filas, key=lambda f: float(f["puntos_netos"]))

    print("=== la curva (unidades de la formula: nota a 0,04) ===")
    print(f"  {'punto':24s} {'tokens':>7} {'nota':>7} {'corr':>7} {'razon':>7} {'neto':>7}")
    for fila in filas:
        print(
            f"  {fila['punto']:24s} {fila['tokens']:7.2f} {fila['nota']:7.4f} "
            f"{fila['correccion']:7.4f} {fila['razonamiento']:7.4f} {fila['puntos_netos']:+7.3f}"
        )
    print(f"\n  optimo: {optimo['punto']} con {optimo['puntos_netos']:+.3f} puntos netos")
    print("\n=== P5 ===")
    print(f"  {p5['prediccion']} -> medido {p5['medido']} : {p5['veredicto']}")
    print("\n=== T59 · tareas que pierden acierto con el formato corto ===")
    print(f"  {perdidas['pierden']} de {perdidas['tareas']} ({perdidas['proporcion']:.1%})")
    print("\n=== reproducibilidad con la fase 3 (mismas 20 tareas) ===")
    for nombre, datos in repro.items():
        print(
            f"  {nombre:8s} fase 3 {datos['media_fase_3']:6.2f} -> fase 6 "
            f"{datos['media_fase_6']:6.2f} tok ({datos['delta_relativo_pct']:+.2f} %)"
        )

    sensibilidad = {str(peso): puntos(agregado, "corta", peso)["neto"] for peso in PESOS_DE_LA_NOTA}
    print("\n=== sensibilidad del neto de `corta` al peso de la nota ===")
    for peso, valor in sensibilidad.items():
        print(f"  peso {peso} -> neto {valor:+.3f}")

    salida = {
        "generado_por": "scripts/analiza-curva-v92.py",
        "ronda": 92,
        "fase": 6,
        "regla": "R138 + R143 + R146 + R152 · el juez es el mismo, la unidad se declara",
        "juez": "TaskJudge de tres componentes (el vigente, R138), banco canonico judge-tasks.json",
        "base": BASE,
        "volcado": str(CURVA.relative_to(RAIZ)),
        "unidades": {
            "formula": {
                "peso_latencia": PESO_LATENCIA,
                "peso_tokens": PESO_TOKENS,
                "peso_calidad": PESO_CALIDAD,
                "meta_p50_ms": META_P50_MS,
                "meta_tokens": META_TOKENS,
                "nota": "los pesos de compute-capacity.py; es la cifra que mueve la capacidad",
            },
            "sensibilidad_de_la_nota": list(PESOS_DE_LA_NOTA),
            "nota": (
                "la ronda 91 publico su neto con la nota a 0,15, que es un instrumento de decision "
                "y no el peso de la formula. Los dos numeros no son la misma cifra y no se comparan"
            ),
        },
        "ley_de_latencia": {
            "pendiente_ms_por_token": LEY_PENDIENTE_MS,
            "ordenada_ms": LEY_ORDENADA_MS,
            "r2": LEY_R2,
            "fuente": "examples/latencia-v92.json (fase 4)",
            "nota": "se publica al lado del p50 medido para que se vea si cuadran",
        },
        "curva": filas,
        "optimo": {
            "punto": optimo["punto"],
            "puntos_netos": optimo["puntos_netos"],
            "dentro_del_rango_medido": True,
        },
        "P5": p5,
        "tareas_que_pierden": perdidas,
        "reproducibilidad_con_la_fase_3": repro,
        "sensibilidad_del_neto": sensibilidad,
    }
    SALIDA.write_text(
        json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
