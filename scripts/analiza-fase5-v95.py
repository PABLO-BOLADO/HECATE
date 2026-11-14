"""Fase 5 · T49-T52 · mide el ganador sobre las 140 tareas y decide con el neto MEDIDO.

# Que calcula

Puntua las 140 respuestas de `calidad-banco-v95.json` con el juez, publica los seis items del
contrato (R152) y el neto del banco entero contra la linea base v94 sobre **las mismas 140 tareas**.

- `calidad_del_banco`: nota media de las 140
- `acierto_del_banco`: aciertos con el umbral del juez
- `cobertura_de_categorias`: 7 de 7 siguen presentes, con su `n`
- `tokens_por_tarea`: media de las 140
- `latencia_p50`: mediana de las 140, **con su p95 al lado** (R163)
- `throughput`: tokens por segundo con el mismo protocolo (R153)

# Lo que NO hace

**No cablea nada.** La decision la toma el signo del neto, y el bloqueo lo sujeta
`tests/python/test_neto_del_banco.py` (R164). Este script solo mide y publica.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
MEDIDO = EJEMPLOS / "calidad-banco-v95.json"
BASE = EJEMPLOS / "calidad-banco-v94.json"
ANALISIS_BASE = EJEMPLOS / "calidad-banco-v94-analisis.json"
SALIDA_ANALISIS = EJEMPLOS / "calidad-banco-v95-analisis.json"
SALIDA_NETO = EJEMPLOS / "neto-del-banco-v95.json"

META_TOKENS = 15.0
META_LATENCIA_MS = 1430.0
META_THROUGHPUT = 40.0
PESOS = {
    "calidad_del_banco": 0.04,
    "acierto_del_banco": 0.02,
    "tokens_por_tarea": 0.03,
}
UMBRAL_TRUNCADO = 20.0


def cargar_juez() -> tuple[Any, dict[str, dict]]:
    """El juez vigente y el banco de tareas indexado por id."""
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    return TaskJudge(), tareas


def resumir(filas: list[dict], juez: Any, tareas: dict[str, dict]) -> dict:
    """Puntua una lista de generaciones y devuelve el resumen de la celda."""
    notas, correcciones, razonamientos, tokens, latencias = [], [], [], [], []
    truncadas = 0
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
        truncadas += int(bool(fila["truncada"]))

    n = len(filas)
    porcentaje = 100.0 * truncadas / n
    total_ms = sum(latencias)
    total_tokens = sum(tokens)
    return {
        "n": n,
        "nota": round(statistics.fmean(notas), 4),
        "acierto": round(sum(1 for x in notas if x >= juez.umbral) / n, 4),
        "correctas": sum(1 for x in notas if x >= juez.umbral),
        "correccion": round(statistics.fmean(correcciones), 4),
        "razonamiento": round(statistics.fmean(razonamientos), 4),
        "tokens_media": round(statistics.fmean(tokens), 2) if tokens else None,
        "tokens_totales": round(total_tokens, 1),
        "latencia_p50_ms": round(statistics.median(latencias), 1),
        "latencia_p95_ms": round(
            statistics.quantiles(latencias, n=20)[-1] if len(latencias) > 1 else latencias[0], 1
        ),
        "throughput_tokens_s": (
            round(total_tokens / (total_ms / 1000.0), 4) if total_ms > 0 and total_tokens else None
        ),
        "truncadas": truncadas,
        "porcentaje_truncado": round(porcentaje, 2),
        "comparable": porcentaje <= UMBRAL_TRUNCADO,
    }


def estado(meta: float, real: float) -> float:
    """El estado de un item con meta y direccion «mas es mejor», acotado a 1."""
    return round(min(1.0, meta / real), 6) if real > 0 else 0.0


def main() -> int:
    juez, tareas = cargar_juez()
    medido = json.loads(MEDIDO.read_text(encoding="utf-8"))
    filas = [f for f in medido["generaciones"] if f["configuracion"] == "razonado_breve"]
    if len(filas) != 140:
        print(f"el volcado tiene {len(filas)} filas y hacen falta 140: no se analiza")
        return 1

    nuevo = resumir(filas, juez, tareas)
    por_categoria: dict[str, dict] = {}
    for categoria in sorted({f["categoria"] for f in filas}):
        de_cat = [f for f in filas if f["categoria"] == categoria]
        por_categoria[categoria] = resumir(de_cat, juez, tareas)

    base_volcado = json.loads(BASE.read_text(encoding="utf-8"))
    filas_base = [
        f for f in base_volcado["generaciones"] if f["configuracion"] == "con_instruccion"
    ]
    base = resumir(filas_base, juez, tareas)
    publicado = json.loads(ANALISIS_BASE.read_text(encoding="utf-8"))["brazos"]["con_instruccion"]
    base["nota_publicada"] = publicado["nota"]
    base["reproduce_lo_publicado"] = abs(base["nota"] - publicado["nota"]) < 5e-5

    base_por_categoria = {
        categoria: resumir([f for f in filas_base if f["categoria"] == categoria], juez, tareas)
        for categoria in sorted({f["categoria"] for f in filas_base})
    }
    gana = [
        c
        for c, v in por_categoria.items()
        if v["nota"] > base_por_categoria.get(c, {}).get("nota", 0.0)
    ]
    pierde = [
        c
        for c, v in por_categoria.items()
        if v["nota"] < base_por_categoria.get(c, {}).get("nota", 0.0)
    ]

    seis = {
        "calidad_del_banco": {
            "antes": base["nota"],
            "despues": nuevo["nota"],
            "estado_antes": round(base["nota"], 6),
            "estado_despues": round(nuevo["nota"], 6),
        },
        "acierto_del_banco": {
            "antes": base["acierto"],
            "despues": nuevo["acierto"],
            "estado_antes": round(base["acierto"], 6),
            "estado_despues": round(nuevo["acierto"], 6),
        },
        "tokens_por_tarea": {
            "antes": base["tokens_media"],
            "despues": nuevo["tokens_media"],
            "estado_antes": estado(META_TOKENS, base["tokens_media"]),
            "estado_despues": estado(META_TOKENS, nuevo["tokens_media"]),
        },
        "latencia_p50": {
            "antes": base["latencia_p50_ms"],
            "despues": nuevo["latencia_p50_ms"],
            "estado_antes": estado(META_LATENCIA_MS, base["latencia_p50_ms"]),
            "estado_despues": estado(META_LATENCIA_MS, nuevo["latencia_p50_ms"]),
            "p95_despues": nuevo["latencia_p95_ms"],
            "no_cobrado_por_el_item": nuevo["latencia_p95_ms"] > META_LATENCIA_MS,
        },
        "throughput": {
            "antes": base["throughput_tokens_s"],
            "despues": nuevo["throughput_tokens_s"],
            "estado_antes": estado(META_THROUGHPUT, base["throughput_tokens_s"] or 1.0),
            "estado_despues": estado(META_THROUGHPUT, nuevo["throughput_tokens_s"] or 1.0),
        },
        "cobertura_de_categorias": {
            "antes": round(len(base_por_categoria) / 7, 4),
            "despues": round(len(por_categoria) / 7, 4),
            "estado_antes": round(len(base_por_categoria) / 7, 6),
            "estado_despues": round(len(por_categoria) / 7, 6),
            "categorias": {k: v["n"] for k, v in por_categoria.items()},
            "nota_por_categoria_antes": {k: v["nota"] for k, v in base_por_categoria.items()},
            "nota_por_categoria_despues": {k: v["nota"] for k, v in por_categoria.items()},
        },
    }

    deltas = {
        nombre: round((fila["estado_despues"] - fila["estado_antes"]) * PESOS[nombre] * 100, 6)
        for nombre, fila in seis.items()
        if nombre in PESOS
    }
    neto = round(sum(deltas.values()), 6)

    datos_analisis = {
        "ronda": 95,
        "ronda_de_la_medicion": 95,
        "generado_por": "scripts/analiza-fase5-v95.py",
        "contrato": medido.get("contrato"),
        "n": nuevo["n"],
        "ganador": {
            "formato": "f3-codigo-sin-prosa",
            "instruccion": medido.get("contrato", {}).get("instruccion"),
        },
        "los_seis_items": seis,
        "deltas_en_puntos": deltas,
        "neto_del_banco": neto,
        "medido_sobre_el_banco_entero": True,
        "base_reproduce_lo_publicado": base["reproduce_lo_publicado"],
        "por_categoria": por_categoria,
        "por_categoria_base": base_por_categoria,
        "categorias_donde_gana": gana,
        "categorias_donde_pierde": pierde,
        "medido": nuevo,
    }
    # El contrato del producto **no** cambia si el neto no paga, y eso lo decide el signo, no una
    # linea escrita a mano: `RONDA_ACTUAL` de `compute-capacity.py` la gobierna R164 en
    # `scripts/check-rules.py`. Asi el artefacto dice, sin que nadie lo redacte, que la formula
    # sigue cobrando el contrato anterior porque el binario sigue ejecutandolo.
    datos_analisis["contrato_del_producto_cambia"] = neto > 0
    datos_analisis["contrato_del_producto"] = (
        "v95-f3-codigo-sin-prosa" if neto > 0 else "v94-con-instruccion (el neto no paga, R164)"
    )
    SALIDA_ANALISIS.write_text(
        json.dumps(datos_analisis, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    print(f"{'item':28s} {'antes':>10s} {'despues':>10s} {'delta pts':>10s}")
    for nombre, fila in seis.items():
        d = deltas.get(nombre)
        marca = f"{d:+10.6f}" if d is not None else "     (sin peso)"
        antes = fila.get("estado_antes")
        despues = fila.get("estado_despues")
        a = f"{antes:10.4f}" if antes is not None else "         -"
        b = f"{despues:10.4f}" if despues is not None else "         -"
        print(f"{nombre:28s} {a} {b} {marca}")
    print()
    print(f"neto del banco entero MEDIDO: {neto:+.6f}")
    print(
        f"truncado: {nuevo['porcentaje_truncado']} % "
        f"({'comparable' if nuevo['comparable'] else 'NO COMPARABLE, R156'})"
    )
    print(f"p50 {nuevo['latencia_p50_ms']} ms · p95 {nuevo['latencia_p95_ms']} ms (meta 1430)")
    print(f"escrito {SALIDA_ANALISIS.name}")

    # El neto medido se publica en el mismo artefacto que lee R164, con su signo.
    neto_artefacto = json.loads(SALIDA_NETO.read_text(encoding="utf-8"))
    primera = neto_artefacto["palancas"][0]
    for fila in neto_artefacto["palancas"]:
        if fila["palanca"] == "f3-codigo-sin-prosa-en-las-dos":
            fila["neto_del_banco_medido_sobre_140"] = neto
            fila["medido_en_la_fase_5"] = True
            break
    else:
        neto_artefacto["palancas"].append(
            {
                "palanca": "f3-codigo-sin-prosa-en-las-siete",
                "formato": "f3-codigo-sin-prosa",
                "categorias": list(por_categoria),
                "n_medido": 140,
                "cableada": False,
                "neto_del_banco": neto,
                "desglose": deltas,
                "categorias_donde_gana": gana,
                "categorias_donde_pierde": pierde,
                "medido_en_la_fase_5": True,
                "es_el_ganador_por_nota": True,
                **({"palanca_de_referencia": primera["palanca"]} if primera else {}),
            }
        )
    neto_artefacto["neto_medido_sobre_140"] = neto
    SALIDA_NETO.write_text(
        json.dumps(neto_artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"actualizado {SALIDA_NETO.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
