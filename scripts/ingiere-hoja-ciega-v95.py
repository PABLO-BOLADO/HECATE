"""T22 · ingesta la hoja ciega: acepta **solo** etiquetas que vengan de la hoja sellada.

# Las tres negativas

1. **Se niega si el sello no reproduce.** Si alguien edita las respuestas de la hoja, el `sha256` de
   las filas cambia y el ingestor lo dice. La lección de la ronda 87: un sello que no se puede
   recalcular no sella.
2. **Se niega si una fila no tiene persona.** R125: la etiqueta la pone una persona, y una etiqueta
   sin nombre es una etiqueta del sistema disfrazada.
3. **Se niega si alguna fila sigue vacía.** Una cobertura a medias no es una cobertura: publicar
   `7 de 7` con cuatro filas sin mirar seria exactamente el defecto que esta ronda persigue.

# Uso

    .venv/Scripts/python.exe scripts/ingiere-hoja-ciega-v95.py
    .venv/Scripts/python.exe scripts/ingiere-hoja-ciega-v95.py --simular
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOJA = RAIZ / "examples" / "hoja-ciega-creatividad-v95.json"
SALIDA = RAIZ / "examples" / "etiquetas-humanas-v95.json"


def sella(objeto: object) -> str:
    """El mismo sello que el emisor: si cambia, algo se toco."""
    texto = json.dumps(objeto, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingiere la hoja ciega")
    parser.add_argument(
        "--simular", action="store_true", help="no escribe; solo dice si la hoja es aceptable"
    )
    args = parser.parse_args()

    if not HOJA.is_file():
        print(f"falta {HOJA.name}: emite la hoja primero")
        return 1
    hoja = json.loads(HOJA.read_text(encoding="utf-8"))
    filas = hoja.get("filas") or []

    problemas: list[str] = []

    esperado = str(hoja.get("sha256_de_las_filas", ""))
    recalculado = sella(filas)
    if esperado != recalculado:
        problemas.append(
            f"el sello no reproduce: la hoja dice {esperado[:16]}... y da {recalculado[:16]}..."
        )

    sin_persona = [f["tarea"] for f in filas if not str(f.get("persona", "")).strip()]
    sin_etiqueta = [
        f["tarea"]
        for f in filas
        if str(f.get("etiqueta", "")).strip() not in {"correcta", "incorrecta"}
    ]
    if sin_etiqueta:
        problemas.append(
            f"{len(sin_etiqueta)} fila(s) sin etiqueta valida ({', '.join(sin_etiqueta[:5])}...): "
            "una cobertura a medias no es una cobertura"
        )
    if sin_persona:
        problemas.append(
            f"{len(sin_persona)} fila(s) sin persona ({', '.join(sin_persona[:5])}...): "
            "la etiqueta humana no la pone el sistema (R125)"
        )

    if problemas:
        print("HOJA NO ACEPTABLE")
        for problema in problemas:
            print(f"  - {problema}")
        print()
        print("El hueco sigue declarado. No se rellena con una heuristica (R124).")
        return 1

    correctas = sum(1 for f in filas if f["etiqueta"] == "correcta")
    resumen = {
        "ronda": 95,
        "regla": "R125",
        "categoria": hoja.get("categoria"),
        "n": len(filas),
        "correctas": correctas,
        "acierto_humano": round(correctas / len(filas), 4) if filas else 0.0,
        "personas": sorted({str(f["persona"]).strip() for f in filas}),
        "sha256_de_la_hoja_ingerida": recalculado,
    }
    if args.simular:
        print(json.dumps(resumen, ensure_ascii=False, indent=1))
        return 0
    SALIDA.write_text(json.dumps(resumen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"escrito {SALIDA.relative_to(RAIZ)}: {resumen['correctas']} de {resumen['n']} correctas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
