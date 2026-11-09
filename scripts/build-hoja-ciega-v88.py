#!/usr/bin/env python3
"""Construye la hoja ciega del juez y verifica los sellos (R120, R125, T43).

# Por qué la hoja no lleva la nota del juez

Una hoja con la columna del juez deja etiquetar **mirándola**, y entonces la auditoría mide
**acuerdo** en vez de **corrección** — el defecto que R120 cierra, con otra ropa. Por eso el
fichero que se entrega a la persona tiene `id`, `categoria`, `enunciado` y `respuesta`, y nada más.

# Por qué 21 y no 20 ni 30

3 por categoría × 7 categorías. Tres es el mínimo que permite que una categoría discrepe sin que la
matriz 3×3 se llene de ceros; siete son las que tiene el banco de capacidad. No es un número
elegido: es el producto.

# Por qué el sorteo lleva semilla

Sin semilla declarada el reparto no se puede reproducir, y «sorteo aleatorio» pasa a ser «lo que
salga». Con semilla, cualquiera reconstruye la hoja y comprueba que no se eligieron las respuestas
que al juez le convenían.

Uso:
    python scripts/build-hoja-ciega-v88.py                # construye la hoja
    python scripts/build-hoja-ciega-v88.py --verificar    # solo comprueba la existente
"""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJEMPLOS: Final[Path] = RAIZ / "examples"
HOJA: Final[Path] = EJEMPLOS / "juez-hoja-ciega-v88.json"
VOLCADOS: Final[tuple[Path, ...]] = (
    EJEMPLOS / "emergence-raw.json",
    EJEMPLOS / "hoja-ciega-extra-v88.json",
)

#: Semilla del sorteo. Declarada en la hoja y en este fuente: sin ella el reparto no se reproduce.
SEMILLA: Final[int] = 88
#: Tres por categoría.
POR_CATEGORIA: Final[int] = 3


def _cargar_banco() -> list[object]:
    """Las tareas del banco de capacidad, con su categoría.

    Se lee con el mismo cargador que usa el medidor (`measure-emergence.py`) en vez de parsear el
    `.rs` otra vez: dos lectores del mismo banco acabarían dando dos listas.
    """
    spec = importlib.util.spec_from_file_location("_med", RAIZ / "scripts" / "measure-emergence.py")
    if spec is None or spec.loader is None:
        raise SystemExit("no se pudo cargar measure-emergence.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["_med"] = modulo
    spec.loader.exec_module(modulo)
    return list(modulo.cargar_tareas(None))


def construir() -> dict[str, object]:
    """Sortea 21 respuestas (3 × 7 categorías) y escribe la hoja sin la nota del juez.

    Returns:
        La hoja escrita.
    """
    tareas = _cargar_banco()
    por_categoria: dict[str, list[object]] = defaultdict(list)
    for tarea in tareas:
        por_categoria[str(tarea.categoria)].append(tarea)  # type: ignore[attr-defined]

    respuestas: dict[str, list[dict[str, object]]] = defaultdict(list)
    for ruta in VOLCADOS:
        if not ruta.is_file():
            continue
        volcado = json.loads(ruta.read_text(encoding="utf-8"))
        for fila in volcado["filas"]:
            respuestas[str(fila["tarea"])].append(fila)

    azar = random.Random(SEMILLA)  # noqa: S311 - reproducible, no criptografico
    elegidas: list[dict[str, object]] = []
    for categoria in sorted(por_categoria):
        candidatas = [t for t in por_categoria[categoria] if respuestas.get(t.id)]  # type: ignore[attr-defined]
        if len(candidatas) < POR_CATEGORIA:
            print(f"AVISO {categoria}: solo {len(candidatas)} tareas con respuesta")
        muestra = azar.sample(candidatas, min(POR_CATEGORIA, len(candidatas)))
        for tarea in muestra:
            filas = respuestas[tarea.id]  # type: ignore[attr-defined]
            # La célula también se sortea: si siempre se mostrara la de más confianza, la hoja
            # estaría sesgada hacia las respuestas buenas y el κ saldría alto por construcción.
            fila = azar.choice(filas)
            elegidas.append(
                {
                    "id": f"{tarea.id}::{fila['celda']}",  # type: ignore[attr-defined]
                    "tarea": tarea.id,  # type: ignore[attr-defined]
                    "categoria": categoria,
                    "enunciado": tarea.prompt,  # type: ignore[attr-defined]
                    "respuesta": fila["respuesta"],
                    "celda": fila["celda"],
                }
            )

    hoja: dict[str, object] = {
        "generado_por": "scripts/build-hoja-ciega-v88.py",
        "reglas": ["R120", "R125"],
        "proposito": (
            "auditar el juez contra una persona. La nota del juez NO viaja en este fichero: "
            "etiquetar mirandola mediria acuerdo, no correccion"
        ),
        "semilla": SEMILLA,
        "por_categoria": POR_CATEGORIA,
        "origen": [r.name for r in VOLCADOS if r.is_file()],
        "instrucciones": (
            "Para cada respuesta, marca en `juez-etiquetas-v88.json` una de: "
            "`correcta`, `parcial`, `incorrecta`. Mira SOLO el enunciado y la respuesta. "
            "No hay nota del juez que consultar, y eso es deliberado."
        ),
        "respuestas": elegidas,
    }
    HOJA.write_text(json.dumps(hoja, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return hoja


def verificar() -> int:
    """Comprueba la hoja existente: 21 respuestas, semilla y ninguna columna del juez."""
    if not HOJA.is_file():
        print(f"FALTA {HOJA.relative_to(RAIZ).as_posix()}")
        return 1
    hoja = json.loads(HOJA.read_text(encoding="utf-8"))
    respuestas = hoja.get("respuestas") or []
    problemas: list[str] = []
    if len(respuestas) != 21:
        problemas.append(f"{len(respuestas)} respuestas, se esperaban 21")
    if not hoja.get("semilla"):
        problemas.append("sin semilla")
    prohibidas = {"nota_juez", "nota", "score_juez", "veredicto_juez"}
    for entrada in respuestas:
        coladas = prohibidas & set(entrada)
        if coladas:
            problemas.append(f"{entrada.get('id')}: lleva {sorted(coladas)}")
    categorias = {str(e.get("categoria")) for e in respuestas}
    for problema in problemas:
        print(f"  x {problema}")
    if problemas:
        return 1
    print(
        f"hoja OK: {len(respuestas)} respuestas, {len(categorias)} categorías, "
        f"semilla {hoja['semilla']}"
    )
    print(f"  categorías: {', '.join(sorted(categorias))}")
    print("  ninguna lleva la nota del juez")
    return 0


def main() -> int:
    """Construye o verifica la hoja."""
    if "--verificar" in sys.argv[1:]:
        return verificar()
    hoja = construir()
    respuestas = hoja["respuestas"]
    categorias = sorted({str(e["categoria"]) for e in respuestas})  # type: ignore[index]
    print(f"escrito {HOJA.relative_to(RAIZ).as_posix()}")
    print(f"  {len(respuestas)} respuestas · {len(categorias)} categorías · semilla {SEMILLA}")
    for categoria in categorias:
        n = sum(1 for e in respuestas if e["categoria"] == categoria)  # type: ignore[index]
        print(f"    {categoria:<16} {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
