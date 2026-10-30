#!/usr/bin/env python3
"""Construye el corpus externo que se anade al de los documentos (ticket 2 del prompt 46).

# Por que existe

El corpus de entrenamiento eran los documentos del repositorio: 1,1 MB. Con 41 216 parametros en el
fragmento, el prompt 45 midio sobreajuste claro (perdida de validacion tocando fondo en la epoca 8 y
subiendo despues mientras la de train seguia bajando). La conclusion fue que el cuello de botella es
el volumen, no la anchura. Esto es la prueba de esa conclusion: mas texto, mismo modelo.

# Que se anade, y por que en este orden

1. **wikitext-2-raw (Wikipedia en ingles, dominio publico).** Prosa real, de un dominio distinto al
   nuestro pero del mismo tipo: frases y parrafos. Es la fuente principal porque es la unica que
   aporta texto **narrativo** de verdad.
2. **Codigo del propio repositorio** (`crates/**/*.rs`, `python/hecate/**/*.py`). Disponible sin
   red y reproducible, pero es **otra distribucion**: identificadores, llaves y punto y coma. Se
   incluye porque el ticket lo pide, y se mide por separado para poder decir si ayuda o estorba.

# Lo que NO se anade

Nada del reparto fijo (`train` / `validacion` / `test`). El texto externo va **siempre a train**,
como exige el ticket: ampliar el corpus no puede tocar el conjunto con el que se mide, o se
vuelve al problema del holdout dinamico que cerro el ticket 1.

# Reproducibilidad

El resultado se escribe en `data/`, que **no se versiona**: es regenerable y pesa megabytes. Este
script es la definicion de como se regenera, con la semilla y los limites fijados aqui.

Uso:
    python scripts/build-corpus-externo.py                 # genera data/ncm-corpus-externo.txt
    python scripts/build-corpus-externo.py --solo-local    # sin red: solo codigo del repo
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

SALIDA: Final[Path] = RAIZ / "data" / "ncm-corpus-externo.txt"
"""Texto externo concatenado. Vive en `data/` porque es regenerable y pesa MB."""

WIKITEXT_URL: Final[str] = (
    "https://huggingface.co/datasets/Salesforce/wikitext/resolve/main/"
    "wikitext-2-raw-v1/train-00000-of-00001.parquet"
)
"""Wikitext-2 en crudo (Wikipedia en ingles). Licencia: CC BY-SA / dominio publico segun el
dataset card de `Salesforce/wikitext`."""

CACHE: Final[Path] = RAIZ / "data" / "wikitext-2-raw-train.parquet"
"""Se guarda para no volver a descargar 6,3 MB en cada corrida."""

TOPE_WIKITEXT: Final[int] = 2_000_000
"""Caracteres de Wikipedia que se conservan.

No es el dataset entero (10,8 MB) a proposito: con 467 957 tokens el entrenamiento costaba 18 s por
epoca, asi que 10 MB lo pondrian en ~7 min por epoca y el presupuesto se iria en una sola corrida.
Dos millones de caracteres multiplican el corpus por ~3,5 y mantienen las 30 epocas por debajo de
la media hora.
"""

TOPE_CODIGO: Final[int] = 1_000_000
"""Caracteres de codigo del repositorio. La mitad que la Wikipedia porque es la fuente con mas
riesgo de arrastrar la distribucion."""

CODIGO: Final[tuple[str, ...]] = ("crates/**/*.rs", "python/hecate/**/*.py")
"""Globs del codigo propio. Se incluye a proposito el codigo de `ncm_tokenizer` y `ncm_transformer`:
es texto tecnico escrito por el mismo autor que los documentos."""


def descargar(destino: Path) -> Path:
    """Descarga wikitext-2 si no esta ya en cache.

    Args:
        destino: Ruta del parquet.

    Returns:
        La ruta del fichero, exista ya o se acabe de descargar.
    """
    if destino.is_file():
        print(f"wikitext-2: ya en cache ({destino.stat().st_size:,} B)")
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    print(f"wikitext-2: descargando {WIKITEXT_URL}")
    with urllib.request.urlopen(WIKITEXT_URL, timeout=120) as respuesta:
        datos = respuesta.read()
    destino.write_bytes(datos)
    print(f"wikitext-2: {len(datos):,} B descargados")
    return destino


def texto_wikitext(ruta: Path, tope: int) -> str:
    """Extrae el texto del parquet de wikitext, recortado a `tope` caracteres.

    Args:
        ruta: Parquet descargado.
        tope: Caracteres maximos.

    Returns:
        Texto concatenado.

    Raises:
        SystemExit: Si falta `pyarrow`, con la instruccion para instalarlo.
    """
    try:
        # Import perezoso a proposito: `pyarrow` solo hace falta para regenerar el corpus, y no
        # quiero que el script falle al importarse en un entorno sin el.
        import pyarrow.parquet as pq  # noqa: PLC0415
    except ImportError:
        print(
            "error: falta pyarrow, que solo hace falta para leer el parquet de wikitext.\n"
            "  instala con: uv pip install pyarrow\n"
            "  o genera el corpus sin red con: --solo-local",
            file=sys.stderr,
        )
        raise SystemExit(2) from None
    tabla = pq.read_table(ruta, columns=["text"])
    trozos: list[str] = []
    total = 0
    for valor in tabla.column("text").to_pylist():
        if not isinstance(valor, str) or not valor.strip():
            continue
        trozos.append(valor)
        total += len(valor)
        if total >= tope:
            break
    print(f"wikitext-2: {len(trozos):,} filas · {total:,} caracteres")
    return "".join(trozos)


def texto_codigo(tope: int) -> str:
    """Concatena el codigo del repositorio, recortado a `tope` caracteres.

    Args:
        tope: Caracteres maximos.

    Returns:
        Texto concatenado, con un separador entre ficheros.
    """
    rutas: list[Path] = []
    for patron in CODIGO:
        rutas.extend(sorted(RAIZ.glob(patron)))
    trozos: list[str] = []
    total = 0
    for ruta in rutas:
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if total + len(texto) > tope:
            texto = texto[: max(0, tope - total)]
        if not texto:
            break
        trozos.append(f"\n\n// {ruta.relative_to(RAIZ)}\n{texto}")
        total += len(texto)
        if total >= tope:
            break
    print(f"codigo: {len(trozos):,} ficheros · {total:,} caracteres")
    return "".join(trozos)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--solo-local",
        action="store_true",
        help="no descarga nada: usa solo el codigo del repositorio",
    )
    parser.add_argument("--out", type=Path, default=SALIDA)
    argumentos = parser.parse_args()

    partes: list[str] = []
    if not argumentos.solo_local:
        try:
            partes.append(texto_wikitext(descargar(CACHE), TOPE_WIKITEXT))
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            print(f"aviso: wikitext no disponible ({error}); se sigue solo con codigo local")
    partes.append(texto_codigo(TOPE_CODIGO))

    total = "".join(partes)
    if not total.strip():
        print("error: el corpus externo ha salido vacio", file=sys.stderr)
        return 1
    argumentos.out.parent.mkdir(parents=True, exist_ok=True)
    argumentos.out.write_text(total, encoding="utf-8")
    print(f"\nescrito {argumentos.out.relative_to(RAIZ)}: {len(total):,} caracteres")
    print(
        "Este texto va SOLO a train. La validacion y el test siguen siendo los del manifiesto\n"
        "fijo (examples/ncm-corpus-split.json), que no se toca."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
