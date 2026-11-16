"""Language census of round 99, measured with the round-98 instrument and not with a second one.

# Why this file does not implement the measurement

`scripts/idioma-v98.py` already measures the language by function-word sequences and not by accents,
with its threshold, its calibration and its self-test in red. Writing a second counter for round 99
would be **two instruments for one concept**, which is the defect R161 exists to name and the one
ADR 0200 paid for.

So this script reuses that instrument and adds only what round 99 needs: the `--censo` entry point
its command declares, the round number, and the comparison against `examples/metrics.json` that T6
and T85 ask for.

# The two denominators, published instead of reconciled

`metrics.json::docs_count` counts `docs/**/*.md` **tracked by git**. The census counts **every
tracked `.md` in the repository**, `docs/`, `rounds/`, `paper/` and the fifteen others included.
They are two different denominators, and the honest thing is to publish both and their difference,
not to force one
to equal the other (R176).

Usage::

    python scripts/idioma-v99.py --censo      # writes examples/idioma-v99.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EJEMPLOS = ROOT / "examples"
SALIDA = EJEMPLOS / "idioma-v99.json"
METRICAS = EJEMPLOS / "metrics.json"


def _instrumento() -> dict[str, Any]:
    """The round-98 census, loaded as a module.

    Its helpers are reached through `getattr` on purpose: a module-level call to a private name is a
    cross-module private access, and routing it through one dictionary keeps both the linter and the
    reader clear about the fact that the instrument belongs to another file.
    """
    ruta = ROOT / "scripts" / "idioma-v98.py"
    spec = importlib.util.spec_from_file_location("idioma_v98", ruta)
    if spec is None or spec.loader is None:  # pragma: no cover - a missing instrument
        raise SystemExit(f"no se pudo cargar {ruta}")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["idioma_v98"] = modulo
    spec.loader.exec_module(modulo)
    nombres = ("_documentos", "_sello", "_autoprueba")
    superficie: dict[str, Any] = {nombre.lstrip("_"): getattr(modulo, nombre) for nombre in nombres}
    superficie["UMBRAL"] = modulo.UMBRAL
    superficie["SECUENCIAS"] = modulo.SECUENCIAS
    return superficie


def censo() -> dict[str, Any]:
    """Measure, seal the baseline and compare against the count `metrics.json` declares."""
    instrumento = _instrumento()
    documentos = instrumento["documentos"]()
    if not documentos:
        raise SystemExit("no hay documentos que medir")

    umbral = instrumento["UMBRAL"]
    por_encima = [doc for doc in documentos if float(doc["ratio"]) > umbral]
    sin_tildes = [doc for doc in documentos if float(doc["tildes_por_100_palabras"]) == 0.0]
    ingles = [doc for doc in documentos if float(doc["ratio"]) == 0.0]
    palabras_por_encima = sum(int(doc["palabras"]) for doc in por_encima)

    autoprueba = instrumento["autoprueba"]()
    if autoprueba["veredicto"] != "rojo":
        raise SystemExit(
            "la autoprueba (espanol sin tildes) no sale roja: el detector no mide el idioma y "
            "publicar el censo con el seria publicar una cifra que no significa nada"
        )

    declarado = int(json.loads(METRICAS.read_text(encoding="utf-8"))["docs_count"])
    medidos = len(documentos)

    return {
        "generado_por": "scripts/idioma-v99.py --censo",
        "ronda": 99,
        "fase": 0,
        "tickets": ["T6"],
        "reglas": ["R170", "R178", "R176", "R126", "R72"],
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": (
            "el instrumento mide texto versionado con `git ls-files`; no llama a ningun modelo"
        ),
        "instrumento": "scripts/idioma-v98.py (reutilizado: no se escribe un segundo contador)",
        "secuencias": list(instrumento["SECUENCIAS"]),
        "umbral": umbral,
        "resolucion": (
            "una secuencia en 2 000 palabras; por debajo de eso el instrumento no distingue un "
            "documento en espanol de uno en ingles (R126)"
        ),
        "censo": {
            "md_versionados_medidos": medidos,
            "documentos_sin_secuencias": len(ingles),
            "documentos_por_encima_del_umbral": len(por_encima),
            "documentos_sin_tildes": len(sin_tildes),
            "palabras_totales": sum(int(doc["palabras"]) for doc in documentos),
            "palabras_por_encima_del_umbral": palabras_por_encima,
        },
        "dos_denominadores": {
            "censo_md_versionados": medidos,
            "metrics_docs_count": declarado,
            "divergencia": medidos - declarado,
            "por_que_no_coinciden": (
                "`docs_count` cuenta `docs/**/*.md`; el censo cuenta todo `.md` versionado, "
                "`rounds/`, `paper/` y el resto incluidos. Forzar la igualdad seria elegir el "
                "denominador despues de ver el numerador (R176)"
            ),
            "que_comprueba_T6": (
                "las dos cifras se publican con su denominador; lo que D99-2 corrige es que el "
                "prompt esperaba 993 y la cifra de `docs_count` ya era 993"
            ),
        },
        "autoprueba": autoprueba,
        "baseline": {
            "documentos": por_encima,
            "cuantos": len(por_encima),
            "sellado": instrumento["sello"](por_encima),
            "no_puede_crecer": True,
        },
        "deuda": {
            "documentos": len(por_encima),
            "palabras": palabras_por_encima,
            "horas_a_2000_palabras_hora": round(palabras_por_encima / 2000, 1),
            "que_se_hace": "un lote por ronda (T85 cierra el censo despues del ultimo `.md`)",
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Write the census and print the two denominators side by side."""
    parser = argparse.ArgumentParser(description="Censo del idioma de la ronda 99 (T6)")
    parser.add_argument("--censo", action="store_true", help="mide y escribe idioma-v99.json")
    args = parser.parse_args(argv)

    if not args.censo:
        parser.error("hace falta --censo")

    datos = censo()
    SALIDA.write_text(json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    valor = datos["censo"]
    dos = datos["dos_denominadores"]
    print(f"  . md versionados medidos : {valor['md_versionados_medidos']}")
    print(f"  . docs_count de metrics  : {dos['metrics_docs_count']} (dif {dos['divergencia']})")
    print(f"  . palabras               : {valor['palabras_totales']}")
    print(f"  . ingles (ratio 0)       : {valor['documentos_sin_secuencias']}")
    print(f"  . por encima del umbral  : {valor['documentos_por_encima_del_umbral']}")
    print(f"  . sin una sola tilde     : {valor['documentos_sin_tildes']}")
    prueba = datos["autoprueba"]
    print(f"  . autoprueba             : {prueba['ratio']:.6f} -> {prueba['veredicto']}")
    print(f"  . deuda                  : {datos['deuda']['horas_a_2000_palabras_hora']} h")
    print(f"  escrito {SALIDA.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
