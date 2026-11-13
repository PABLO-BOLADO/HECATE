"""Fase 4 · analiza las seis celdas (2 categorias x 3 formatos) y contrasta P2, P3 y P4.

# Lo que mide

Para cada celda (categoria, formato) puntua las 20 respuestas con el juez y publica nota, acierto,
`razonamiento`, tokens y `p50`.

**La linea base se re-puntua, no se lee.** `calidad-banco-v94-analisis.json` publica, por
categoria, `n | nota | acierto | tokens_media | latencia_p50_ms` — **no publica `razonamiento` ni
el truncamiento**, asi que contrastar P4 contra ese artefacto seria comparar contra un cero
inventado. El volcado canonico `calidad-banco-v94.json` si trae cada generacion con su `categoria`,
de modo que se puntua con **el mismo juez y las mismas 20 tareas** sin gastar una generacion
(R3, R58: las mismas tareas, otro contrato). Y se comprueba que reproduce el `nota` publicado.

# Lo que NO mide

- **No mide el neto del banco entero**: eso es la fase 5 y cuesta 140 generaciones. Aqui solo se
  estima, y se publica como estimacion (R60, T42).
- **No cablea nada.** La decision de cablear es T54 y exige el neto medido (R164).
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "formatos-v95-resultados.json"
VOLCADO_BASE = EJEMPLOS / "calidad-banco-v94.json"
ANALISIS_BASE = EJEMPLOS / "calidad-banco-v94-analisis.json"

CATEGORIAS = ("codigo", "depuracion")
FORMATOS = {
    "f1-breve-estructurado": (
        "Responde en dos líneas: primero el paso que decide, después el resultado."
    ),
    "f2-solo-resultado": "Responde solo con el resultado final, sin explicación.",
    "f3-codigo-sin-prosa": (
        "Responde solo el código o el fragmento corregido, sin explicación ni comentarios."
    ),
}
UMBRAL_TRUNCADO = 20.0
TOLERANCIA = 5e-5


def cargar_juez() -> tuple[Any, dict[str, dict]]:
    """El juez vigente y el banco de tareas indexado por id."""
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    return TaskJudge(), tareas


def resumir(filas: list[dict], juez: Any, tareas: dict[str, dict]) -> dict:
    """Puntua una lista de generaciones con el juez y devuelve el resumen de la celda."""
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
    return {
        "n": n,
        "nota": round(statistics.fmean(notas), 4),
        "acierto": round(sum(1 for x in notas if x >= juez.umbral) / n, 4),
        "correctas": sum(1 for x in notas if x >= juez.umbral),
        "correccion": round(statistics.fmean(correcciones), 4),
        "razonamiento": round(statistics.fmean(razonamientos), 4),
        "tokens_media": round(statistics.fmean(tokens), 2) if tokens else None,
        "latencia_p50_ms": round(statistics.median(latencias), 1),
        "truncadas": truncadas,
        "porcentaje_truncado": round(porcentaje, 2),
        "comparable": porcentaje <= UMBRAL_TRUNCADO,
        "tokens_totales": round(sum(tokens), 1),
    }


def base_por_categoria(juez: Any, tareas: dict[str, dict]) -> dict[str, dict]:
    """La linea base del contrato v94, **re-puntuada** por categoria desde el volcado canonico."""
    volcado = json.loads(VOLCADO_BASE.read_text(encoding="utf-8"))
    publicado = json.loads(ANALISIS_BASE.read_text(encoding="utf-8"))["por_categoria"]
    base: dict[str, dict] = {}
    for categoria in CATEGORIAS:
        filas = [
            g
            for g in volcado["generaciones"]
            if g["categoria"] == categoria and g["configuracion"] == "con_instruccion"
        ]
        resumen = resumir(filas, juez, tareas)
        resumen["nota_publicada"] = publicado[categoria]["nota"]
        resumen["reproduce_lo_publicado"] = (
            abs(resumen["nota"] - publicado[categoria]["nota"]) < TOLERANCIA
        )
        base[categoria] = resumen
    return base


def puntuar_celda(categoria: str, formato: str, juez: Any, tareas: dict[str, dict]) -> dict | None:
    """Puntua una celda del volcado de la fase 4, o `None` si el volcado no esta completo."""
    ruta = EJEMPLOS / f"formato-{categoria}-{formato}-v95.json"
    if not ruta.is_file():
        return None
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    filas = [f for f in datos["generaciones"] if f["configuracion"] == "razonado_breve"]
    if not filas:
        return None
    resumen = resumir(filas, juez, tareas)
    resumen.update({"categoria": categoria, "formato": formato})
    return resumen


def contrastar(base: dict[str, dict], celdas: list[dict]) -> dict[str, dict]:
    """Por categoria, el mejor formato por nota y su contraste contra la base."""
    contraste: dict[str, dict] = {}
    for categoria in CATEGORIAS:
        de_categoria = [c for c in celdas if c["categoria"] == categoria]
        if not de_categoria:
            continue
        b = base[categoria]
        mejor = max(de_categoria, key=lambda c: c["nota"])
        corte = 1.0 - (mejor["tokens_media"] or 0.0) / b["tokens_media"]
        contraste[categoria] = {
            "base_nota": b["nota"],
            "base_correccion": b["correccion"],
            "base_razonamiento": b["razonamiento"],
            "base_tokens_media": b["tokens_media"],
            "ganador": mejor["formato"],
            "ganador_nota": mejor["nota"],
            "ganador_razonamiento": mejor["razonamiento"],
            "ganador_tokens_media": mejor["tokens_media"],
            "corte_de_tokens": round(corte, 4),
            "delta_nota": round(mejor["nota"] - b["nota"], 4),
            "delta_razonamiento": round(mejor["razonamiento"] - b["razonamiento"], 4),
            "delta_tokens": round((mejor["tokens_media"] or 0.0) - b["tokens_media"], 2),
        }
    return contraste


def evaluar(contraste: dict[str, dict]) -> tuple[dict, dict]:
    """Los extremos del contraste y el veredicto de P2, P3 y P4."""
    cortes = [c["corte_de_tokens"] for c in contraste.values()]
    deltas_nota = [c["delta_nota"] for c in contraste.values()]
    deltas_raz = [c["delta_razonamiento"] for c in contraste.values()]
    deltas_tok = [c["delta_tokens"] for c in contraste.values()]
    extremos = {
        "corte_medio": round(statistics.fmean(cortes), 4),
        "corte_minimo": round(min(cortes), 4),
        "delta_nota_peor": round(min(deltas_nota), 4),
        "delta_razonamiento_mejor": round(max(deltas_raz), 4),
        "delta_tokens_peor": round(max(deltas_tok), 2),
    }
    predicciones = {
        "P2": {
            "enunciado": "el mejor formato corta >= 35 % de los tokens de las dos categorias",
            "medido": extremos["corte_medio"],
            "criterio_de_falsacion": "< 0,15",
            "veredicto": "cumplida" if extremos["corte_medio"] >= 0.35 else "falsada",
        },
        "P3": {
            "enunciado": "ese formato cuesta <= 0,04 de nota",
            "medido": extremos["delta_nota_peor"],
            "criterio_de_falsacion": "> 0,08",
            "veredicto": "cumplida" if extremos["delta_nota_peor"] >= -0.04 else "falsada",
        },
        "P4": {
            "enunciado": "razonamiento sube >= +0,06 con <= +15 tokens",
            "medido_razonamiento": extremos["delta_razonamiento_mejor"],
            "medido_tokens": extremos["delta_tokens_peor"],
            "criterio_de_falsacion": "< +0,03 o > +30 tokens",
            "veredicto": (
                "cumplida"
                if extremos["delta_razonamiento_mejor"] >= 0.06
                and extremos["delta_tokens_peor"] <= 15
                else "falsada"
            ),
        },
    }
    return extremos, predicciones


def main() -> int:
    juez, tareas = cargar_juez()
    base = base_por_categoria(juez, tareas)

    cabecera = (
        f"{'celda':40s} {'n':>3s} {'nota':>7s} {'corr':>7s} {'raz':>7s} "
        f"{'tok':>8s} {'trunc':>6s} {'comp':>5s}"
    )
    print(cabecera)
    celdas: list[dict] = []
    for categoria in CATEGORIAS:
        b = base[categoria]
        marca = "=" if b["reproduce_lo_publicado"] else "!"
        print(
            f"{categoria + ' · base v94':40s} {b['n']:3d} {b['nota']:7.4f} "
            f"{b['correccion']:7.4f} {b['razonamiento']:7.4f} "
            f"{b['tokens_media']:8.2f} {b['porcentaje_truncado']:6.2f} {marca:>5s}"
        )
        for formato in FORMATOS:
            fila = puntuar_celda(categoria, formato, juez, tareas)
            if fila is None:
                print(f"{categoria + ' · ' + formato:40s}  (falta el volcado)")
                continue
            celdas.append(fila)
            print(
                f"{categoria + ' · ' + formato:40s} {fila['n']:3d} {fila['nota']:7.4f} "
                f"{fila['correccion']:7.4f} {fila['razonamiento']:7.4f} "
                f"{fila['tokens_media']:8.2f} {fila['porcentaje_truncado']:6.2f} "
                f"{fila['comparable']!s:>5s}"
            )

    contraste = contrastar(base, celdas)
    if not contraste:
        print("no hay ninguna celda completa: no se contrasta nada")
        return 1

    extremos, predicciones = evaluar(contraste)
    for clave, fila in predicciones.items():
        print()
        print(f"{clave}: {json.dumps(fila, ensure_ascii=False)}")
        print(f"  -> {fila['veredicto'].upper()}")

    datos = {
        "ronda": 95,
        "generado_por": "scripts/analiza-fase4-v95.py",
        "generaciones_gastadas": sum(c["n"] for c in celdas),
        "generaciones_declaradas": 120,
        "reutilizacion_de_la_base": {
            "generaciones_gastadas": 0,
            "fuente": VOLCADO_BASE.name,
            "por_que_es_valida": (
                "mismas 20 tareas por categoria, mismo juez, otro contrato: la comparacion es "
                "sobre la interseccion (R3, R58)"
            ),
            "reproduce_lo_publicado": {k: v["reproduce_lo_publicado"] for k, v in base.items()},
            "nota_recalculada": {k: v["nota"] for k, v in base.items()},
            "nota_publicada": {k: v["nota_publicada"] for k, v in base.items()},
        },
        "contrato_de_los_formatos": {
            "tope": 512,
            "plantilla": "completion-crudo",
            "lo_unico_que_cambia": "la instruccion de sistema",
            "formatos": FORMATOS,
        },
        "base_por_categoria": base,
        "por_celda": celdas,
        "contraste_contra_la_base_v94": contraste,
        "extremos": extremos,
        "predicciones": predicciones,
        "neto_del_banco": {
            "medido": False,
            "por_que": (
                "el neto del banco entero exige medir las 140 tareas con el formato ganador; es la "
                "fase 5 (T48). Aqui no se publica un neto sin medirlo (R164)"
            ),
        },
    }
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print()
    print(f"escrito {SALIDA.name} con {len(celdas)} celdas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
