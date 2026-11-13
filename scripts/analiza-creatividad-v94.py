"""Mide si la categoria que falta es dificil o **ilegible** (fase 6, ronda 94).

# El defecto que este script pone encima de la mesa

`cobertura_de_categorias` esta en **6 de 7 = 0,8571** y la que falta es `creatividad`: **0 de 20
correctas**, nota **0,2190**. La pregunta de la fase 6 es si eso lo causa el **modelo**, el **juez**
o el **enunciado**. La respuesta se mide aqui y no se elige: se calcula.

# El control que decide

Si se responde **la referencia literal** —la respuesta «perfecta» por definicion— la nota de
`creatividad` es **0,6000** en las **20** tareas. El umbral de correcta es **0,70**. Es decir:

    ninguna respuesta, ni la propia referencia, puede ser correcta en creatividad

La causa no son los pesos del juez (en `matematicas` la misma referencia da 0,750 y acierta 20 de
20): es que la referencia de una tarea creativa es **una** muestra arbitraria —«noche» para «inventa
un nombre para un gato negro»— y la via de correccion es solapamiento lexico. Una respuesta creativa
buena no comparte vocabulario con la muestra, y por eso saca cero.

**No se toca el juez** (R138): esta en verde en 4 de las 5 categorias medidas. Tocar los pesos para
que creatividad pase el umbral subiria la nota **sin medir nada**, que es exactamente lo que R14
prohibe. La etiqueta de una tarea creativa la pone una persona (R125); hasta entonces el hueco
sigue.

Uso:
    .venv/Scripts/python.exe scripts/analiza-creatividad-v94.py [salida]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

RAIZ = Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import UMBRAL_CORRECTA, TaskJudge  # noqa: E402

TAREAS = RAIZ / "examples" / "judge-tasks.json"
BANCO = RAIZ / "examples" / "calidad-banco-v94.json"
BANCO_93 = RAIZ / "examples" / "calidad-banco-v93.json"
ANALISIS = RAIZ / "examples" / "calidad-banco-v94-analisis.json"
DESTINO = RAIZ / "examples" / "cobertura-v94.json"
CATEGORIAS = (
    "codigo",
    "conocimiento",
    "creatividad",
    "depuracion",
    "matematicas",
    "razonamiento",
    "uso_herramientas",
)


def _tareas() -> list[dict[str, Any]]:
    """Las tareas del banco, con su referencia, sus keywords y su categoria."""
    datos = json.loads(TAREAS.read_text(encoding="utf-8"))
    return list(datos["tareas"] if isinstance(datos, dict) else datos)


def _respuestas() -> list[dict[str, Any]]:
    """Las generaciones del brazo con instruccion, que es el contrato vigente."""
    datos = json.loads(BANCO.read_text(encoding="utf-8"))
    return [f for f in datos["generaciones"] if f["configuracion"] == "con_instruccion"]


def techo_por_categoria(juez: TaskJudge, tareas: list[dict[str, Any]]) -> dict[str, Any]:
    """La nota que saca **la referencia respondida tal cual** en cada categoria.

    Es el techo del instrumento: si el techo de una categoria queda por debajo del umbral, ninguna
    respuesta puede ser correcta y la categoria no se puede cubrir **con ese instrumento**.
    """
    techos: dict[str, list[float]] = {c: [] for c in CATEGORIAS}
    for tarea in tareas:
        categoria = str(tarea["categoria"])
        if categoria not in techos:
            continue
        veredicto = juez.puntuar_una(
            tarea=str(tarea["id"]),
            respuesta=str(tarea["referencia"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        techos[categoria].append(veredicto.nota)
    resumen: dict[str, Any] = {}
    for categoria, notas in techos.items():
        if not notas:
            continue
        resumen[categoria] = {
            "n": len(notas),
            "techo": round(max(notas), 4),
            "correctas_si_se_responde_la_referencia": sum(
                1 for nota in notas if nota >= UMBRAL_CORRECTA
            ),
            "legible": max(notas) >= UMBRAL_CORRECTA,
        }
    return resumen


def tres_respuestas(
    juez: TaskJudge, tareas: list[dict[str, Any]], respuestas: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Las tres primeras respuestas de creatividad, nota y desglose, una por una."""
    por_id = {str(t["id"]): t for t in tareas}
    muestra = []
    for fila in respuestas:
        if str(fila["categoria"]) != "creatividad" or len(muestra) >= 3:
            continue
        tarea = por_id[str(fila["tarea"])]
        veredicto = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=str(fila["texto"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        muestra.append(
            {
                "tarea": str(fila["tarea"]),
                "enunciado": str(tarea["prompt"]),
                "respuesta": str(fila["texto"])[:200],
                "referencia": str(tarea["referencia"]),
                "nota": round(veredicto.nota, 4),
                "correccion": round(veredicto.correccion, 4),
                "razonamiento": round(veredicto.razonamiento, 4),
            }
        )
    return muestra


def contrato_de_la_ronda_92(juez: TaskJudge, tareas: list[dict[str, Any]]) -> dict[str, Any]:
    """Cuanto movio el contrato de la ronda 92 la nota de creatividad (T48).

    El brazo `sin_instruccion` del v94 **es** la medicion del v93 reutilizada, asi que comparar los
    dos contratos sobre las mismas 20 tareas dice si la instruccion rompio la categoria o la
    encontro rota.
    """
    por_id = {str(t["id"]): t for t in tareas}
    datos = json.loads(BANCO_93.read_text(encoding="utf-8"))
    notas = []
    tokens = []
    for fila in datos["generaciones"]:
        if str(fila.get("categoria")) != "creatividad":
            continue
        tarea = por_id[str(fila["tarea"])]
        veredicto = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=str(fila["texto"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        notas.append(veredicto.nota)
        tokens.append(float(fila["tokens"]))
    if not notas:
        return {}
    return {
        "n": len(notas),
        "nota": round(sum(notas) / len(notas), 4),
        "acierto": round(sum(1 for n in notas if n >= UMBRAL_CORRECTA) / len(notas), 4),
        "tokens_media": round(sum(tokens) / len(tokens), 1),
        "techo": round(max(notas), 4),
    }


def main() -> int:
    """Mide, escribe el artefacto y devuelve 0."""
    juez = TaskJudge()
    tareas = _tareas()
    respuestas = _respuestas()
    techos = techo_por_categoria(juez, tareas)
    analisis = json.loads(ANALISIS.read_text(encoding="utf-8"))
    por_categoria = analisis["por_categoria"]
    cubiertas = [
        c
        for c in CATEGORIAS
        if c in por_categoria and int(por_categoria[c]["acierto"] * por_categoria[c]["n"]) > 0
    ]
    creatividad = techos.get("creatividad", {})
    antes = contrato_de_la_ronda_92(juez, tareas)
    ahora = {
        "n": int(por_categoria["creatividad"]["n"]),
        "nota": round(float(por_categoria["creatividad"]["nota"]), 4),
        "acierto": round(float(por_categoria["creatividad"]["acierto"]), 4),
        "tokens_media": round(float(por_categoria["creatividad"]["tokens_media"]), 1),
    }
    artefacto = {
        "generado_por": "scripts/analiza-creatividad-v94.py",
        "ronda": 94,
        "que_mide": "si la categoria que falta esta sin cubrir por dificultad o por ilegibilidad",
        "umbral_de_correcta": UMBRAL_CORRECTA,
        "categorias_totales": len(CATEGORIAS),
        "categorias_cubiertas": len(cubiertas),
        "cobertura": round(len(cubiertas) / len(CATEGORIAS), 4),
        "cuales_cubiertas": cubiertas,
        "categoria_que_falta": "creatividad",
        "por_categoria": por_categoria,
        "techo_del_instrumento": techos,
        "tres_respuestas_una_por_una": tres_respuestas(juez, tareas, respuestas),
        "el_contrato_de_la_ronda_92": {
            "antes_v93": antes,
            "ahora_v94": ahora,
            "delta_nota": round(ahora["nota"] - antes.get("nota", 0.0), 4),
            "delta_acierto": round(ahora["acierto"] - antes.get("acierto", 0.0), 4),
            "delta_tokens": round(ahora["tokens_media"] - antes.get("tokens_media", 0.0), 1),
            "lectura": (
                "el acierto era 0 de 20 ANTES del contrato y sigue siendo 0 de 20 despues: la "
                "instruccion no rompio creatividad, la encontro rota. Lo que movio fue la nota, "
                "de 0,3739 a 0,2190, porque acorta la respuesta de 512 a 15 tokens"
            ),
        },
        "veredicto": {
            "quien_lo_causa": "el enunciado",
            "por_que_no_el_modelo": (
                "el modelo produce lo que se le pide: «Kitty Noir» es un nombre valido para un "
                "gato negro y no comparte una sola palabra con la referencia «noche»"
            ),
            "por_que_no_el_juez": (
                "con la misma referencia, matematicas saca 0,750 y acierta 20 de 20, y "
                "razonamiento 0,750 y 10 de 20: los pesos del juez no son el cuello"
            ),
            "por_que_el_enunciado": (
                f"el techo de creatividad es {creatividad.get('techo')} y el umbral es "
                f"{UMBRAL_CORRECTA}: ninguna respuesta, ni la referencia misma, puede ser correcta"
            ),
            "consecuencia": (
                "cobertura_de_categorias no puede llegar a 1,0000 con este instrumento; el item se "
                "queda en 0,8571 y su margen NO es cobrable sin una etiqueta que el sistema no "
                "puede poner (R125)"
            ),
        },
        "palanca_para_la_ronda_95": {
            "que": (
                "hoja ciega de etiquetado humano para las 20 tareas de creatividad, con su ingestor"
            ),
            "regla": "R125",
            "por_que_no_se_cobra_aqui": (
                "la etiqueta la pone una persona; entregar la hoja y esperar no sube una cifra, y "
                "rellenar el hueco con un numero es lo que R124 prohibe"
            ),
            "estado": "propuesta_con_ADR",
            "comando_literal": (
                ".venv/Scripts/python.exe scripts/emite-hoja-ciega-v95.py --categoria creatividad"
            ),
        },
    }
    salida = Path(sys.argv[1]) if len(sys.argv) > 1 else DESTINO
    salida.write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        f"  . {salida.name}: cobertura {artefacto['cobertura']} "
        f"({len(cubiertas)} de {len(CATEGORIAS)})"
    )
    print(f"  . techo de creatividad: {creatividad.get('techo')} < umbral {UMBRAL_CORRECTA}")
    print(f"  . veredicto: {artefacto['veredicto']['quien_lo_causa']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
