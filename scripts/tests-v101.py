"""Cuenta los tests de Rust del arbol, por fichero, y los compara con `metrics.json` (T5).

# Por que existe

`examples/metrics.json` publica `rust_tests` y lo deriva de `cargo test --workspace -- --list`, que
cuenta lo que **emite el compilador**. El censo de la ronda 100 contó atributos en el texto y
publicó otra cifra. Las dos son defendibles y **la diferencia no se hereda en silencio**: se nombra.

# Las tres formas de declarar un test en este arbol

| forma | como aparece | cuenta para cargo |
| --- | --- | --- |
| `#[test]` | atributo | si |
| `#[tokio::test]` / `#[tokio::test(flavor = ...)]` | atributo | si |
| `proptest! { fn x(...) }` | **una funcion por propiedad, sin atributo** | si, una por `fn` |

La tercera es la que hizo que un censo por atributos diera menos que cargo. Este script las cuenta
por separado y publica las tres.

Usage:
    python scripts/tests-v101.py [--escribe]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "tests-v101.json"

#: Los dos atributos que declaran un test sin macro de propiedades.
ATRIBUTO_TEST: Final[re.Pattern[str]] = re.compile(r"#\[test\]")
ATRIBUTO_TOKIO: Final[re.Pattern[str]] = re.compile(r"#\[tokio::test")

#: Las propiedades de `proptest!` no llevan atributo: la macro genera un test por `fn`.
PROPTEST: Final[re.Pattern[str]] = re.compile(r"^\s*proptest!\s*\{", re.MULTILINE)
FN: Final[re.Pattern[str]] = re.compile(r"^\s*fn\s+([a-z_][a-z0-9_]*)", re.MULTILINE)


def _fuentes() -> list[Path]:
    """Every `.rs` file the workspace compiles, minus the archive the round-100 census skipped."""
    ficheros: list[Path] = []
    for raiz in (RAIZ / "crates", RAIZ / "tests"):
        if not raiz.is_dir():
            continue
        for ruta in raiz.rglob("*.rs"):
            partes = set(ruta.parts)
            if ".archive" in partes or "target" in partes:
                continue
            ficheros.append(ruta)
    return ficheros


def _propiedades(texto: str) -> list[str]:
    """The property functions inside every `proptest!` block, which generate one test each."""
    nombres: list[str] = []
    for apertura in PROPTEST.finditer(texto):
        # A block opens at its `{` and closes at the first line that is exactly `}` at column 0,
        # which is the shape every `proptest!` in this tree uses.
        resto = texto[apertura.end() :]
        cierre = re.search(r"^\}", resto, re.MULTILINE)
        cuerpo = resto[: cierre.start()] if cierre else resto
        nombres.extend(FN.findall(cuerpo))
    return nombres


def censo() -> dict[str, Any]:
    """The three counts, per file and in total, against what `metrics.json` publishes."""
    metricas = json.loads((EJ / "metrics.json").read_text(encoding="utf-8"))
    ficheros = _fuentes()
    por_fichero: list[dict[str, Any]] = []
    pruebas = tokio = 0
    propiedades: list[dict[str, str]] = []
    for ruta in sorted(ficheros):
        try:
            texto = ruta.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        n_pruebas = len(ATRIBUTO_TEST.findall(texto))
        n_tokio = len(ATRIBUTO_TOKIO.findall(texto))
        props = _propiedades(texto)
        if not (n_pruebas or n_tokio or props):
            continue
        pruebas += n_pruebas
        tokio += n_tokio
        relativa = str(ruta.relative_to(RAIZ)).replace("\\", "/")
        propiedades.extend({"fichero": relativa, "propiedad": p} for p in props)
        por_fichero.append(
            {
                "fichero": relativa,
                "test": n_pruebas,
                "tokio_test": n_tokio,
                "propiedades": len(props),
            }
        )

    atributos = pruebas + tokio
    total = atributos + len(propiedades)
    declarado = int(metricas["rust_tests"])
    return {
        "_about": (
            "T5: los tests de Rust del arbol contados por su forma, contra la cifra que publica "
            "`metrics.json`. Cargo cuenta lo que emite el compilador; un censo por atributos "
            "cuenta menos porque `proptest!` genera un test por `fn` sin atributo"
        ),
        "_generated_by": "python scripts/tests-v101.py",
        "ronda": 101,
        "tickets": ["T5"],
        "generaciones": 0,
        "ficheros_con_tests": len(por_fichero),
        "de_esos": {
            "test": pruebas,
            "tokio_test": tokio,
            "atributos_en_total": atributos,
            "propiedades_de_proptest": len(propiedades),
        },
        "tests_que_el_arbol_declara": total,
        "tests_que_cargo_lista": declarado,
        "diferencia": declarado - total,
        "coincide": declarado == total,
        "las_propiedades": propiedades,
        "lo_que_esto_no_ve": (
            "una macro propia que expanda a `#[test]` no se detecta por atributo ni por "
            "`proptest!`. Si `diferencia` no es cero despues de contar las dos formas, es eso o es "
            "`cargo` contando un target que este censo no recorre, y el comando que lo resuelve es "
            "`cargo test --workspace -- --list` comparado binary a binary"
        ),
        "por_fichero": sorted(por_fichero, key=lambda f: -(f["test"] + f["tokio_test"])),
    }


def main(argv: list[str] | None = None) -> int:
    """Count, print the three figures, and write the artefact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escribe", action="store_true")
    args = parser.parse_args(argv)
    datos = censo()
    de = datos["de_esos"]
    print(f"  . atributos `#[test]`: {de['test']}")
    print(f"  . atributos `#[tokio::test]`: {de['tokio_test']}")
    print(f"  . propiedades de `proptest!`: {de['propiedades_de_proptest']}")
    print(f"  . el arbol declara: **{datos['tests_que_el_arbol_declara']}**")
    print(f"  . `metrics.json` publica: **{datos['tests_que_cargo_lista']}**")
    print(f"  . diferencia: **{datos['diferencia']}**")
    if not datos["coincide"]:
        print(f"    {datos['lo_que_esto_no_ve']}")
    if args.escribe:
        SALIDA.write_text(
            json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
