#!/usr/bin/env python3
"""Analiza el volcado de creatividad: célula sola, tejido y contraste de P4 (R114, R119).

# Qué mide

**No genera nada.** Lee `examples/creatividad-raw-v87.json` (120 generaciones ya hechas) y aplica
las mismas estrategias de `hecate.runtime.agregacion` con el mismo juez de tres componentes.

# La pregunta de P4

> ¿Alguna **célula sola** llega a 0,70 en alguna de las 20 tareas, o el tejido llega a 0,70 en ≥3?

El banco de creatividad es el que más fácil deja una célula sola: cada tarea pide **una respuesta
corta** (un nombre, una frase). Si `smollm2-135m` acierta 3 de 20 por su cuenta, el eje de
creatividad no mide el tejido: mide el modelo.

# El criterio de P4, que se declara antes de mirar

| resultado | lectura |
| --- | --- |
| tejido ≥0,70 en **≥3 de 20** | P4 cumplida |
| tejido ≥0,70 en 1–2 de 20 | P4 no cumplida, parcial |
| tejido ≥0,70 en **0 de 20** | **el cero no era del banco**: el cuello es el tejido |

Uso:
    python scripts/measure-creatividad-v88.py --json examples/creatividad-medida-v88.json
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime import agregacion as ag  # noqa: E402
from hecate.runtime.task_judge import TaskJudge  # noqa: E402

UMBRAL: Final[float] = 0.70
CONSULTADAS: Final[int] = 3
VOLCADO: Final[Path] = RAIZ / "examples" / "creatividad-raw-v87.json"
BANCO: Final[Path] = RAIZ / "examples" / "banco-creatividad-v86.json"


def cargar() -> tuple[dict[str, dict[str, object]], dict[str, list[dict[str, object]]]]:
    """Carga el banco y el volcado, agrupando las respuestas por tarea.

    Returns:
        `(tareas por id, respuestas por tarea ordenadas por confianza)`.
    """
    if not VOLCADO.is_file():
        print(f"FALTA {VOLCADO.relative_to(RAIZ).as_posix()}: no hay generaciones que analizar")
        raise SystemExit(1)
    banco = json.loads(BANCO.read_text(encoding="utf-8"))
    items = banco.get("items") or banco.get("tareas") or []
    tareas = {str(t["id"]): t for t in items}
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    por_tarea: dict[str, list[dict[str, object]]] = defaultdict(list)
    for fila in datos["filas"]:
        por_tarea[str(fila["tarea"])].append(fila)
    for filas in por_tarea.values():
        filas.sort(key=lambda f: -float(str(f.get("confianza") or 0.0)))
    return tareas, dict(por_tarea)


def main() -> int:  # noqa: PLR0915 - analisis lineal; partirlo esconde el orden
    """Analiza y escribe el artefacto."""
    argumentos = sys.argv[1:]
    destino = RAIZ / "examples" / "creatividad-medida-v88.json"
    if "--json" in argumentos:
        destino = Path(argumentos[argumentos.index("--json") + 1])

    tareas, volcado = cargar()
    juez = TaskJudge()
    print(f"creatividad · {len(tareas)} tareas, {sum(len(v) for v in volcado.values())} filas")

    # 1 · ¿alguna célula sola llega a 0,70? (T38)
    por_celda: dict[str, list[float]] = defaultdict(list)
    aciertos_celda: dict[str, list[str]] = defaultdict(list)
    for ident, filas in volcado.items():
        tarea = tareas.get(ident)
        if tarea is None:
            continue
        for fila in filas:
            nota = juez.puntuar_una(
                ident,
                str(fila.get("respuesta") or ""),
                str(tarea.get("referencia") or ""),
                [str(k) for k in (tarea.get("keywords") or [])],
                calibracion=float(str(fila.get("confianza") or 0.0)),
            ).nota
            por_celda[str(fila["celda"])].append(nota)
            if nota >= UMBRAL:
                aciertos_celda[str(fila["celda"])].append(ident)

    print("\ncélula sola (T38):")
    for celda in sorted(por_celda, key=lambda c: -sum(por_celda[c]) / len(por_celda[c])):
        notas = por_celda[celda]
        print(
            f"  {celda:<22} media={sum(notas) / len(notas):.4f} "
            f"aciertos={len(aciertos_celda[celda])}/{len(notas)}"
        )

    # 2 · El tejido, con las cuatro estrategias (T39)
    print("\ntejido (T39):")
    estrategias: dict[str, dict[str, object]] = {}
    for nombre, funcion in (
        ("seleccion", ag.seleccion),
        ("consenso_numerico", ag.consenso_numerico),
        ("consenso_textual", ag.consenso_textual),
        ("union_corroborada", ag.union_corroborada),
    ):
        notas_tejido: list[float] = []
        detalle: list[dict[str, object]] = []
        for ident, filas in volcado.items():
            tarea = tareas.get(ident)
            if tarea is None or not filas:
                continue
            grupo = filas[:CONSULTADAS]
            comp = funcion(grupo)
            nota = juez.puntuar_una(
                ident,
                comp.respuesta,
                str(tarea.get("referencia") or ""),
                [str(k) for k in (tarea.get("keywords") or [])],
                calibracion=max(float(str(f.get("confianza") or 0.0)) for f in grupo),
            ).nota
            notas_tejido.append(nota)
            detalle.append(
                {
                    "tarea": ident,
                    "nota": round(nota, 4),
                    "resuelta": nota >= UMBRAL,
                    "supervivientes": comp.supervivientes,
                    "metodo": comp.metodo,
                }
            )
        media = sum(notas_tejido) / len(notas_tejido) if notas_tejido else 0.0
        aciertos = sum(1 for n in notas_tejido if n >= UMBRAL)
        estrategias[nombre] = {
            "media": round(media, 4),
            "aciertos": aciertos,
            "n": len(notas_tejido),
            "detalle": detalle,
        }
        print(f"  {nombre:<20} media={media:.4f}  aciertos={aciertos}/{len(notas_tejido)}")

    # 3 · Contraste de P4 (T40), con la estrategia declarada: consenso_textual.
    declarada = estrategias["consenso_textual"]
    aciertos_declarada = int(str(declarada["aciertos"]))
    cumple = aciertos_declarada >= 3
    veredicto = (
        "cumple"
        if cumple
        else ("parcial" if aciertos_declarada >= 1 else "no cumple: el cero no era del banco")
    )
    print("\nP4 (T40):")
    print("  declarada en el baseline: tejido >=0,70 en >=3 de 20")
    print(f"  medido: {aciertos_declarada} de 20  ->  {veredicto}")

    # 4 · Comparación por tarea (T41)
    tabla: list[dict[str, object]] = []
    for ident in sorted(tareas):
        filas = volcado.get(ident, [])
        if not filas:
            continue
        tarea = tareas[ident]
        mejor = max(
            juez.puntuar_una(
                ident,
                str(f.get("respuesta") or ""),
                str(tarea.get("referencia") or ""),
                [str(k) for k in (tarea.get("keywords") or [])],
                calibracion=float(str(f.get("confianza") or 0.0)),
            ).nota
            for f in filas
        )
        tejido = next(
            (d["nota"] for d in declarada["detalle"] if d["tarea"] == ident),  # type: ignore[union-attr]
            0.0,
        )
        tabla.append(
            {
                "tarea": ident,
                "mejor_celula": round(mejor, 4),
                "tejido": tejido,
                "delta": round(float(tejido) - mejor, 4),  # type: ignore[arg-type]
            }
        )
    gana = sum(1 for f in tabla if float(f["delta"]) > 0)  # type: ignore[arg-type]
    print(f"\npor tarea (T41): el tejido gana a la mejor célula en {gana} de {len(tabla)}")

    resultado = {
        "generado_por": "scripts/measure-creatividad-v88.py",
        "ronda": 88,
        "reglas": ["R114", "R119", "R124", "R126"],
        "banco": BANCO.name,
        "sello_banco": json.loads(BANCO.read_text(encoding="utf-8")).get("hash"),
        "volcado": VOLCADO.name,
        "generaciones": sum(len(v) for v in volcado.values()),
        "tareas": len(tareas),
        "umbral": UMBRAL,
        "consultadas": CONSULTADAS,
        "celula_sola": {
            celda: {
                "media": round(sum(notas) / len(notas), 4),
                "aciertos": len(aciertos_celda[celda]),
                "n": len(notas),
                "tareas_ganadas": aciertos_celda[celda],
            }
            for celda, notas in por_celda.items()
        },
        "tejido": {
            nombre: {k: v for k, v in datos.items() if k != "detalle"}
            for nombre, datos in estrategias.items()
        },
        "prediccion_p4": {
            "declarada": "el tejido llega a >=0,70 en >=3 de 20 tareas",
            "medido_aciertos": aciertos_declarada,
            "de": 20,
            "veredicto": veredicto,
        },
        "por_tarea": tabla,
        "tejido_gana_a_mejor_celula": gana,
    }
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nescrito {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
