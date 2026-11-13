"""Fase 4 · T42 · el neto del banco entero, con su signo, y el bloqueo de R164.

# Que calcula, y con que supuesto

El formato se cablearia **solo en las dos categorias medidas** (R117: la categoria se elige por el
enunciado, y las otras cinco no se tocan porque no estan medidas). Ese es el supuesto, y es el que
hace que el neto del banco se pueda calcular con lo que hay:

    neto = sum(sobre las 7 categorias) de lo que cambia cada item de la formula

- `calidad_del_banco` (peso 0,04): la nota media del banco entero cambia porque cambian 40 de sus
  140 tareas. Se mide, no se estima: son las notas ya puntuadas.
- `tokens_por_tarea` (peso 0,03): igual, la media del banco entero con las 40 tareas nuevas.
- `acierto_del_banco` (peso 0,02): idem con los aciertos.

# Lo que NO calcula

`latencia_p50`, `throughput` y `cobertura_de_categorias` **no se recalculan aqui**: los tres
dependen de una corrida del banco entero con el contrato nuevo, que es la fase 5 (T48) y cuesta 140
generaciones. Y `latencia_p50` esta saturada en 1,0000 con `p50` 940,4 ms contra meta 1430, asi que
solo puede bajar: el neto publicado aqui es, por construccion, **una cota superior**.

# Por que el neto no se publica como «medido»

El artefacto lo publica como **medido sobre el banco entero con el supuesto declarado**, y
`medido_en_la_fase_5: false` deja escrito que el instrumento definitivo es T48. Si el signo
cambia en la fase 5, se publica el cambio (R11) y no se cablea hasta entonces.
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
ENTRADA = EJEMPLOS / "formatos-v95-resultados.json"
ANALISIS_BASE = EJEMPLOS / "calidad-banco-v94-analisis.json"
SALIDA = EJEMPLOS / "neto-del-banco-v95.json"

PESOS = {
    "calidad_del_banco": 0.04,
    "acierto_del_banco": 0.02,
    "tokens_por_tarea": 0.03,
}
META_TOKENS = 15.0
TAREAS_POR_CATEGORIA = 20
CATEGORIAS_DEL_BANCO = (
    "codigo",
    "conocimiento",
    "creatividad",
    "depuracion",
    "matematicas",
    "razonamiento",
    "uso_herramientas",
)
MEDIDAS = ("codigo", "depuracion")


def estado_tokens(media: float) -> float:
    """El estado del item: `meta / real`, como lo calcula la formula."""
    return META_TOKENS / media


def neto_de(palanca: dict, base: dict, celdas: dict[str, dict]) -> dict:
    """El neto del banco entero si `palanca["categorias"]` cambian a `palanca["formato"]`."""
    nota_nueva, acierto_nuevo, tokens_nuevos = 0.0, 0.0, 0.0
    detalle: dict[str, dict] = {}
    for categoria in CATEGORIAS_DEL_BANCO:
        b = base[categoria]
        if categoria in palanca["categorias"]:
            celda = celdas[palanca["formato"]][categoria]
            nota_nueva += celda["nota"] * TAREAS_POR_CATEGORIA
            acierto_nuevo += celda["acierto"] * TAREAS_POR_CATEGORIA
            tokens_nuevos += (celda["tokens_media"] or 0.0) * TAREAS_POR_CATEGORIA
            detalle[categoria] = {
                "cambia": True,
                "nota_antes": b["nota"],
                "nota_despues": celda["nota"],
                "tokens_antes": b["tokens_media"],
                "tokens_despues": celda["tokens_media"],
            }
        else:
            nota_nueva += b["nota"] * TAREAS_POR_CATEGORIA
            acierto_nuevo += b["acierto"] * TAREAS_POR_CATEGORIA
            tokens_nuevos += b["tokens_media"] * TAREAS_POR_CATEGORIA
            detalle[categoria] = {
                "cambia": False,
                "nota_antes": b["nota"],
                "nota_despues": b["nota"],
                "tokens_antes": b["tokens_media"],
                "tokens_despues": b["tokens_media"],
                "por_que_no_se_toca": "no esta medida con este formato (R117)",
            }

    n = TAREAS_POR_CATEGORIA * len(CATEGORIAS_DEL_BANCO)
    nota_media_nueva = nota_nueva / n
    acierto_medio_nuevo = acierto_nuevo / n
    tokens_medio_nuevo = tokens_nuevos / n

    nota_media_antes = sum(b["nota"] for b in base.values()) / len(base)
    acierto_medio_antes = sum(b["acierto"] for b in base.values()) / len(base)
    tokens_medio_antes = sum(b["tokens_media"] for b in base.values()) / len(base)

    delta_calidad = (nota_media_nueva - nota_media_antes) * PESOS["calidad_del_banco"] * 100
    delta_acierto = (acierto_medio_nuevo - acierto_medio_antes) * PESOS["acierto_del_banco"] * 100
    delta_tokens = (
        (estado_tokens(tokens_medio_nuevo) - estado_tokens(tokens_medio_antes))
        * PESOS["tokens_por_tarea"]
        * 100
    )

    return {
        "neto_del_banco": round(delta_calidad + delta_acierto + delta_tokens, 6),
        "desglose": {
            "calidad_del_banco": round(delta_calidad, 6),
            "acierto_del_banco": round(delta_acierto, 6),
            "tokens_por_tarea": round(delta_tokens, 6),
        },
        "no_calculado": {
            "latencia_p50": (
                "saturada en 1,0000 con p50 940,4 ms contra meta 1430: solo puede bajar, asi que "
                "el neto publicado es una cota superior"
            ),
            "throughput": "depende de la corrida del banco entero (fase 5, T48)",
            "cobertura_de_categorias": "no cambia: las 40 tareas siguen siendo de sus categorias",
        },
        "nota_del_banco": {
            "antes": round(nota_media_antes, 4),
            "despues": round(nota_media_nueva, 4),
        },
        "tokens_del_banco": {
            "antes": round(tokens_medio_antes, 2),
            "despues": round(tokens_medio_nuevo, 2),
        },
        "por_categoria": detalle,
    }


def main() -> int:
    resultados = json.loads(ENTRADA.read_text(encoding="utf-8"))
    base = json.loads(ANALISIS_BASE.read_text(encoding="utf-8"))["por_categoria"]

    celdas: dict[str, dict[str, dict]] = {}
    for fila in resultados["por_celda"]:
        celdas.setdefault(fila["formato"], {})[fila["categoria"]] = fila

    candidatas = []
    for formato, por_categoria in celdas.items():
        if not all(c in por_categoria for c in MEDIDAS):
            continue
        for etiqueta, categorias in (
            (f"{formato}-en-las-dos", list(MEDIDAS)),
            (f"{formato}-solo-codigo", ["codigo"]),
            (f"{formato}-solo-depuracion", ["depuracion"]),
        ):
            palanca = {"formato": formato, "categorias": categorias, "nombre": etiqueta}
            calculo = neto_de(palanca, base, celdas)
            fila = {
                "palanca": etiqueta,
                "formato": formato,
                "categorias": categorias,
                "n_medido": TAREAS_POR_CATEGORIA * len(categorias),
                "cableada": False,
                **calculo,
                "categorias_donde_gana": [
                    c for c in categorias if por_categoria[c]["nota"] > base[c]["nota"]
                ],
                "categorias_donde_pierde": [
                    c for c in categorias if por_categoria[c]["nota"] <= base[c]["nota"]
                ],
                "medido_en_la_fase_5": False,
            }
            candidatas.append(fila)

    # El ganador es el de mayor nota media en las dos categorias; las otras dos filas se publican
    # para que se vea que ninguna gana sola y que el signo no depende de la eleccion.
    ganador = max(
        (c for c in candidatas if len(c["categorias"]) == 2),
        key=lambda c: c["nota_del_banco"]["despues"],
    )
    for fila in candidatas:
        fila["es_el_ganador_por_nota"] = fila["palanca"] == ganador["palanca"]

    bloqueo = {
        "bloqueada": ganador["neto_del_banco"] <= 0,
        "palanca": ganador["palanca"],
        "neto_del_banco": ganador["neto_del_banco"],
        "regla": "R164: un neto <= 0 bloquea el cableado, y el bloqueo lo sujeta un test",
        "test_del_bloqueo": "tests/python/test_neto_del_banco.py",
    }

    datos = {
        "ronda": 95,
        "generado_por": "scripts/neto-del-banco-v95.py",
        "ambito": "banco_entero",
        "ambito_declarado": (
            "el neto se calcula sobre las 140 tareas de las 7 categorias; solo cambian las que "
            "estan medidas con el formato (R117), y las otras cinco entran con su valor de hoy"
        ),
        "leido_de": ENTRADA.name,
        "base_leida_de": ANALISIS_BASE.name,
        "pesos": PESOS,
        "meta_tokens_por_tarea": META_TOKENS,
        "palancas": candidatas,
        "bloqueo": bloqueo,
        "medido_en_la_fase_5": False,
        "por_que_no_esta_medido_del_todo": (
            "latencia_p50, throughput y los seis items juntos exigen la corrida del banco entero "
            "con el contrato nuevo (fase 5, T48; R152)"
        ),
    }
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"{'palanca':42s} {'neto':>10s} {'calidad':>9s} {'tokens':>9s}")
    for fila in sorted(candidatas, key=lambda c: -c["neto_del_banco"]):
        d = fila["desglose"]
        print(
            f"{fila['palanca']:42s} {fila['neto_del_banco']:+10.6f} "
            f"{d['calidad_del_banco']:+9.6f} {d['tokens_por_tarea']:+9.6f}"
        )
    print()
    print(
        f"ganador por nota: {ganador['palanca']} · neto {ganador['neto_del_banco']:+.6f} · "
        f"cableado: {'SI' if not bloqueo['bloqueada'] else 'NO (R164)'}"
    )
    print(
        f"nota del banco: {ganador['nota_del_banco']['antes']} -> "
        f"{ganador['nota_del_banco']['despues']}"
    )
    print(
        f"tokens del banco: {ganador['tokens_del_banco']['antes']} -> "
        f"{ganador['tokens_del_banco']['despues']}"
    )
    print(f"escrito {SALIDA.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
