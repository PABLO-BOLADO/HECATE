"""El neto del formato por categoria, calculado ejecutando la formula (T60 y T61).

No estima nada: construye el banco de 140 tareas sustituyendo las 20 de la categoria medida por
las generaciones del formato, y aplica **la misma formula** que `compute-capacity.py`.

Uso:
    .venv/Scripts/python.exe scripts/formato-por-categoria-v94.py
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from typing import Any

RAIZ = Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import UMBRAL_CORRECTA, TaskJudge  # noqa: E402

EJEMPLOS = RAIZ / "examples"
JUEZ = TaskJudge()

# Las metas de la formula, copiadas de compute-capacity.py y comprobadas alli por check-rules.
META_TOKENS = 15.0
META_P50_MS = 1430.0
META_TOKENS_POR_S = 40.0
PESOS = {
    "calidad_del_banco": 0.04,
    "acierto_del_banco": 0.02,
    "cobertura_de_categorias": 0.02,
    "tokens_por_tarea": 0.03,
    "latencia_p50": 0.06,
    "throughput": 0.02,
}
#: Las categorias que se midieron con el formato nuevo y su artefacto.
MEDIDAS = {
    "codigo": "formato-codigo-v94.json",
    "matematicas": "formato-matematicas-v94.json",
    "conocimiento": "formato-conocimiento-v94.json",
}


def _tareas() -> dict[str, dict[str, Any]]:
    """Las tareas del banco, indexadas por id."""
    datos = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))
    return {str(t["id"]): t for t in datos["tareas"]}


def _banco_vigente() -> list[dict[str, Any]]:
    """Las 140 generaciones del contrato vigente, con su nota ya puesta."""
    datos = json.loads((EJEMPLOS / "calidad-banco-v94.json").read_text(encoding="utf-8"))
    tareas = _tareas()
    filas = []
    for fila in datos["generaciones"]:
        if fila["configuracion"] != "con_instruccion":
            continue
        tarea = tareas[str(fila["tarea"])]
        filas.append(
            {
                "tarea": str(fila["tarea"]),
                "categoria": str(fila["categoria"]),
                "nota": JUEZ.puntuar_una(
                    tarea=str(fila["tarea"]),
                    respuesta=str(fila["texto"]),
                    referencia=str(tarea["referencia"]),
                    keywords=list(tarea["keywords"]),
                ).nota,
                "tokens": float(fila["tokens"]),
                "latencia_ms": float(fila["latencia_ms"]),
            }
        )
    return filas


def _del_formato(categoria: str, fichero: str) -> list[dict[str, Any]]:
    """Las 20 generaciones del formato, con su nota puesta."""
    datos = json.loads((EJEMPLOS / fichero).read_text(encoding="utf-8"))
    tareas = _tareas()
    filas = []
    for fila in datos["generaciones"]:
        tarea = tareas[str(fila["tarea"])]
        filas.append(
            {
                "tarea": str(fila["tarea"]),
                "categoria": categoria,
                "nota": JUEZ.puntuar_una(
                    tarea=str(fila["tarea"]),
                    respuesta=str(fila["texto"]),
                    referencia=str(tarea["referencia"]),
                    keywords=list(tarea["keywords"]),
                ).nota,
                "tokens": float(fila["tokens"]),
                "latencia_ms": float(fila["latencia_ms"]),
            }
        )
    return filas


def resumen(filas: list[dict[str, Any]]) -> dict[str, Any]:
    """Los seis items del contrato, calculados sobre un conjunto de filas."""
    notas = [f["nota"] for f in filas]
    tokens = [f["tokens"] for f in filas]
    latencias = [f["latencia_ms"] for f in filas]
    correctas = sum(1 for n in notas if n >= UMBRAL_CORRECTA)
    categorias = {f["categoria"] for f in filas}
    cubiertas = {
        c
        for c in categorias
        if any(f["nota"] >= UMBRAL_CORRECTA for f in filas if f["categoria"] == c)
    }
    token_medio = sum(tokens) / len(tokens)
    p50 = statistics.median(latencias)
    agregado = sum(tokens) / (sum(latencias) / 1000.0)
    return {
        "n": len(filas),
        "nota": sum(notas) / len(notas),
        "correctas": correctas,
        "acierto": correctas / len(notas),
        "cobertura": len(cubiertas) / len(categorias),
        "tokens_media": token_medio,
        "p50_ms": p50,
        "throughput": agregado,
        "estados": {
            "calidad_del_banco": min(1.0, sum(notas) / len(notas)),
            "acierto_del_banco": min(1.0, correctas / len(notas)),
            "cobertura_de_categorias": len(cubiertas) / len(categorias),
            "tokens_por_tarea": min(1.0, META_TOKENS / token_medio),
            "latencia_p50": min(1.0, META_P50_MS / p50),
            "throughput": min(1.0, agregado / META_TOKENS_POR_S),
        },
    }


def aportacion(estados: dict[str, float]) -> float:
    """Los puntos que aportan los seis items del contrato."""
    return sum(estados[k] * PESOS[k] for k in PESOS)


def main() -> int:
    """Calcula el neto de aplicar el formato a cada categoria, y a las que ganan."""
    base = _banco_vigente()
    antes = resumen(base)
    print(
        f"banco vigente: n={antes['n']} nota {antes['nota']:.4f} "
        f"tokens {antes['tokens_media']:.2f} p50 {antes['p50_ms']:.1f} "
        f"thr {antes['throughput']:.4f}"
    )
    print(f"  aporta {aportacion(antes['estados']):.6f}")
    print()

    # Sustituir una categoria cada vez y medir el neto de esa sustitucion.
    detalle: dict[str, Any] = {}
    for categoria, fichero in MEDIDAS.items():
        nuevas = _del_formato(categoria, fichero)
        mezcla = [f for f in base if f["categoria"] != categoria] + nuevas
        despues = resumen(mezcla)
        delta = aportacion(despues["estados"]) - aportacion(antes["estados"])
        detalle[categoria] = {
            "nota": round(despues["nota"], 4),
            "acierto": round(despues["acierto"], 4),
            "tokens_media": round(despues["tokens_media"], 2),
            "p50_ms": round(despues["p50_ms"], 1),
            "throughput": round(despues["throughput"], 4),
            "neto_puntos": round(delta, 6),
        }
        print(
            f"  solo {categoria:<14} neto {delta:+.6f} puntos  "
            f"(nota {despues['nota']:.4f} tokens {despues['tokens_media']:.2f} "
            f"p50 {despues['p50_ms']:.1f} thr {despues['throughput']:.2f})"
        )

    # El formato se cablea SOLO donde gana: es la decision de la fase.
    ganan = [c for c in MEDIDAS if detalle[c]["neto_puntos"] > 0]
    mezcla = list(base)
    for categoria in ganan:
        mezcla = [f for f in mezcla if f["categoria"] != categoria] + _del_formato(
            categoria, MEDIDAS[categoria]
        )
    final = resumen(mezcla)
    neto = aportacion(final["estados"]) - aportacion(antes["estados"])
    print()
    print(f"  cableado en {ganan}")
    print(f"  neto total {neto:+.6f} puntos")
    print(f"  nota {antes['nota']:.4f} -> {final['nota']:.4f}")
    print(f"  tokens {antes['tokens_media']:.2f} -> {final['tokens_media']:.2f}")
    print(f"  p50 {antes['p50_ms']:.1f} -> {final['p50_ms']:.1f}")
    print(f"  throughput {antes['throughput']:.4f} -> {final['throughput']:.4f}")

    creatividad = {
        "medida": False,
        "generaciones": 0,
        "por_que_no_se_mide": (
            "su techo es 0,6000 y el umbral 0,70 (fase 6): ninguna respuesta puede ser correcta "
            "con ningun formato, asi que el acierto es 0 por construccion y el neto solo podria "
            "perder, gastando 20 generaciones en confirmar el techo del instrumento"
        ),
        "neto_puntos": None,
        "estado": "propuesta_con_ADR",
        "palanca": "hoja ciega de etiquetado humano (R125)",
        "comando_literal": (
            ".venv/Scripts/python.exe scripts/emite-hoja-ciega-v95.py --categoria creatividad"
        ),
    }

    artefacto = {
        "generado_por": "scripts/formato-por-categoria-v94.py",
        "ronda": 94,
        "que_mide": (
            "el neto de aplicar el formato razonado-breve por categoria, con la latencia MEDIDA"
        ),
        "metas_de_la_formula": {
            "tokens_por_tarea": META_TOKENS,
            "latencia_p50_ms": META_P50_MS,
            "throughput_tokens_s": META_TOKENS_POR_S,
        },
        "pesos": PESOS,
        "antes": {
            "n": antes["n"],
            "nota": round(antes["nota"], 4),
            "acierto": round(antes["acierto"], 4),
            "tokens_media": round(antes["tokens_media"], 2),
            "p50_ms": round(antes["p50_ms"], 1),
            "throughput": round(antes["throughput"], 4),
            "estados": {k: round(v, 6) for k, v in antes["estados"].items()},
            "aporta": round(aportacion(antes["estados"]), 6),
        },
        "por_categoria": detalle,
        "creatividad": creatividad,
        "cableado_en": ganan,
        "se_cablea": bool(ganan),
        "por_que_no_se_cablea": (
            None
            if ganan
            else "el neto de las tres categorias es NEGATIVO: el formato compra acierto con "
            "tokens y la meta de 15 tokens por tarea es tan dura que el intercambio sale "
            "perdiendo. Cablearlo violaria R38 (la capacidad tiene que subir) y R11"
        ),
        "despues": {
            "n": final["n"],
            "nota": round(final["nota"], 4),
            "acierto": round(final["acierto"], 4),
            "tokens_media": round(final["tokens_media"], 2),
            "p50_ms": round(final["p50_ms"], 1),
            "throughput": round(final["throughput"], 4),
            "estados": {k: round(v, 6) for k, v in final["estados"].items()},
            "aporta": round(aportacion(final["estados"]), 6),
        },
        "neto_puntos": round(neto, 6),
        "capacidad_nueva": round(68.61 + neto, 2),
        "_latencia_medida_no_estimada": (
            "el p50 y el throughput salen de `latencia_ms` de cada generacion del volcado. No se "
            "supone que los tokens tarden lo mismo: en codigo el formato gasta 2,7x tokens y 3,5x "
            "tiempo, asi que el coste por token tambien sube y estimarlo habria mentido"
        ),
    }
    (EJEMPLOS / "formato-por-categoria-v94.json").write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print()
    print("  . formato-por-categoria-v94.json escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
