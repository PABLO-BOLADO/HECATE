"""El comparador SEMANTICO: usa la nota que el banco ya midio con EmbeddingJudge (T68).

# Por que hace falta un cuarto

Los tres comparadores anteriores son **lexicos** y el tejido **parafrasea**. En la tarea X-002 la
respuesta compuesta es:

    «En Rust, se declara una constante con la palabra clave `const` antes de la definicion del
     valor. Por ejemplo: `const MY_CONSTANT: i32 = 42;`. Jupiter es el planeta mas grande.»

Eso **resuelve la tarea compuesta**: estan las dos piezas, en prosa y con la sintaxis correcta. Y
los
tres comparadores dicen que no:

    A_publicado   False   (la ultima cifra de la respuesta no coincide con la de la referencia)
    B_contencion  False   (la referencia no aparece literal: el tejido reescribio)
    C_compuesto   False   (exige las piezas literales, y estan parafraseadas)

**Un comparador lexico no puede medir una respuesta parafraseada.** El banco ya trae la medicion
semantica hecha con `EmbeddingJudge · sentence-transformers/all-MiniLM-L6-v2`:

    nota_tejido         la nota de la respuesta compuesta, por similitud semantica
    mejor_celula_sola   la nota de la mejor celula sola sobre la misma tarea
    celula_sola_puede   si UNA celula sola resuelve la tarea (esas tareas no miden composicion)

`resuelta` = `nota_tejido >= umbral` **Y** `nota_tejido > mejor_celula_sola`. La segunda condicion
es R116: si una celula sola lo resuelve, la tarea no mide composicion.

Uso:
    .venv/Scripts/python.exe scripts/comparador-semantico-v94.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
BANCO: Final[str] = "composite-bank-v78-p1.json"
ITEM: Final[str] = "collective-intelligence-v78-p1.json"
SALIDA: Final[Path] = EJ / "comparador-semantico-v94.json"
UMBRAL: Final[float] = 0.70


def main() -> int:
    """Cuenta las tareas que el tejido resuelve con la nota semantica del banco."""
    banco = json.loads((EJ / BANCO).read_text(encoding="utf-8"))
    publicado = json.loads((EJ / ITEM).read_text(encoding="utf-8"))
    del_item = set(publicado.get("por_tarea") or {})
    tareas = [t for t in banco["tareas"] if str(t.get("id")) in del_item]

    filas: list[dict[str, Any]] = []
    for t in tareas:
        nota = t.get("nota_tejido")
        mejor = t.get("mejor_celula_sola")
        sola = bool(t.get("celula_sola_puede"))
        if nota is None or mejor is None:
            continue
        resuelta = float(nota) >= UMBRAL and float(nota) > float(mejor) and not sola
        filas.append(
            {
                "tarea": str(t.get("id")),
                "nota_tejido": round(float(nota), 4),
                "mejor_celula_sola": round(float(mejor), 4),
                "celula_sola_puede": sola,
                "gana_al_solo": float(nota) > float(mejor),
                "resuelta": resuelta,
            }
        )

    n = len(filas)
    resueltas = sum(1 for f in filas if f["resuelta"])
    ganan = sum(1 for f in filas if f["gana_al_solo"])
    solas = sum(1 for f in filas if f["celula_sola_puede"])
    artefacto = {
        "generado_por": "scripts/comparador-semantico-v94.py",
        "regla": (
            "R116 + R123 · el comparador tiene que distinguir la composicion, y uno lexico no puede"
        ),
        "generaciones": 0,
        "instrumento": (
            "EmbeddingJudge · sentence-transformers/all-MiniLM-L6-v2 (ya estaba en el banco)"
        ),
        "umbral": UMBRAL,
        "definicion": (
            "resuelta = nota_tejido >= umbral AND nota_tejido > mejor_celula_sola "
            "AND not celula_sola_puede"
        ),
        "banco": BANCO,
        "tareas_del_item": n,
        "resueltas": resueltas,
        "base": round(resueltas / n, 6) if n else 0.0,
        "base_publicada_lexica": 7 / 61,
        "tareas_que_ganan_al_solo": ganan,
        "tareas_que_una_celula_sola_resuelve": solas,
        "por_tarea": filas,
        "lectura": (
            "Con el comparador semantico el tejido resuelve "
            f"{resueltas} de {n} tareas; con el lexico publicado, 7 de 61. La diferencia no es del "
            "sistema: es que el lexico no puede leer una respuesta parafraseada."
        ),
    }
    SALIDA.write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  tareas del item           : {n}")
    print(f"  resueltas (semantico, >={UMBRAL} y gana al solo): {resueltas}")
    print(f"  base semantica            : {resueltas / n:.6f}")
    print(f"  base lexica publicada     : {7 / 61:.6f}  (7 de 61)")
    print(f"  ganan a la mejor celula   : {ganan}")
    print(f"  una celula sola resuelve  : {solas}")
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
