"""T22 · emite la hoja ciega de `creatividad` para que la rellene una persona (R125).

# Por que esto no lo puede hacer el sistema

R125 es literal: **la etiqueta humana no la pone el sistema**. `creatividad` tiene techo **0,6000**
con el umbral en **0,70**, así que el instrumento no puede decir que una respuesta sea correcta
**ni respondiendo la referencia**. La única salida honesta es que una persona mire las veinte
respuestas y diga cuáles valen, y que el ingestor acepte **solo** etiquetas que vengan de esta hoja.

# Qué garantiza la hoja

- **Ciega**: no lleva la nota del juez, ni el componente de corrección, ni el de razonamiento.
- **Sellada**: lleva el `sha256` de las respuestas que contiene, calculado con
  `separators=(",", ":")` y claves ordenadas, para que se pueda recalcular (la lección del banco de
  creatividad de la ronda 87).
- **Vacía**: las veinte filas salen con `etiqueta` y `motivo` en blanco. **No se rellenan.**

# Uso

    .venv/Scripts/python.exe scripts/emite-hoja-ciega-v95.py
    .venv/Scripts/python.exe scripts/emite-hoja-ciega-v95.py --categoria creatividad

El ingestor es `scripts/ingiere-hoja-ciega-v95.py`. Se niega si el sello no reproduce o si una fila
viene sin persona.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "examples" / "judge-tasks.json"
RESPUESTAS = RAIZ / "examples" / "calidad-banco-v94.json"
SALIDA = RAIZ / "examples" / "hoja-ciega-creatividad-v95.json"


def sella(objeto: object) -> str:
    """`sha256` recalculable: compacto y con las claves ordenadas."""
    texto = json.dumps(objeto, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Emite la hoja ciega de una categoria")
    parser.add_argument("--categoria", default="creatividad")
    args = parser.parse_args()

    tareas = {str(t["id"]): t for t in json.loads(BANCO.read_text(encoding="utf-8"))["tareas"]}
    generaciones = json.loads(RESPUESTAS.read_text(encoding="utf-8"))["generaciones"]

    filas = []
    for fila in generaciones:
        if fila["configuracion"] != "con_instruccion":
            continue
        tarea = tareas[str(fila["tarea"])]
        if str(tarea["categoria"]) != args.categoria:
            continue
        filas.append(
            {
                "tarea": str(fila["tarea"]),
                "enunciado": str(tarea.get("enunciado") or ""),
                "respuesta_del_tejido": str(fila["texto"]),
                "referencia": str(tarea["referencia"]),
                "etiqueta": "",
                "motivo": "",
                "persona": "",
            }
        )

    filas.sort(key=lambda f: f["tarea"])
    hoja = {
        "ronda": 95,
        "que_es": (
            "hoja ciega para que una persona etiquete las respuestas de esta categoria. "
            "La etiqueta NO la pone el sistema (R125)."
        ),
        "categoria": args.categoria,
        "n": len(filas),
        "instrucciones": (
            "para cada fila, escribe `correcta` o `incorrecta` en `etiqueta`, el motivo en una "
            "frase, y tu nombre o iniciales en `persona`. Una fila sin `persona` no se acepta."
        ),
        "lo_que_no_lleva_a_proposito": [
            "la nota del juez",
            "el componente de correccion",
            "el componente de razonamiento",
        ],
        "sha256_de_las_filas": sella(filas),
        "filas": filas,
    }
    SALIDA.write_text(json.dumps(hoja, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    vacias = sum(1 for f in filas if not f["etiqueta"].strip())
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print(f"categoria {args.categoria} · {len(filas)} filas · {vacias} vacias (correcto)")
    print(f"sha256 de las filas: {hoja['sha256_de_las_filas']}")
    if vacias != len(filas):
        print("AVISO: la hoja deberia salir entera vacia")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
