"""Compara el codec de subpalabras de la NCM contra `zstd -19` y `gzip -9`. Solo mide.

# Que se mide, y por que asi

El ticket 12 pide «ratio de compresion, tiempo de compresion, tiempo de descompresion y perdida de
bytes» para tres compresores sobre diez documentos. Las tres cifras solo valen si los diez
documentos son los mismos para los tres, asi que se fijan por orden alfabetico y no por muestreo: un
muestreo elegido despues de ver los resultados seria elegir el corpus que conviene.

# La fuga de datos, y como se evita

El tokenizador de subpalabras **se entrena** con un corpus. Si se entrenara con los mismos diez
documentos que luego se miden, el ratio saldria mejor de lo que sera en produccion: el vocabulario
habria visto el texto que comprime. Por eso el entrenamiento usa **todo el markdown del repositorio
menos los diez documentos de medida**, y se declara cuantos documentos quedan.

# Que significa «perdida de bytes»

Para la NCM es comprobable y se comprueba: `decode(encode(x)) == x` byte a byte, porque el
tokenizador emite los bytes que no estan fusionados uno a uno y nunca produce un token desconocido.
Para `zstd` y `gzip` es cero por construccion (son sin perdida) y se verifica descomprimiendo.

# Lo que este script NO hace

**No toca la NCM.** Ni el tokenizador, ni el codec, ni su vocabulario, ni el numero de merges. Este
es un instrumento de medida; si la NCM sale mal parada, el informe lo dice y el diseno no se cambia
aqui. Es la regla de prioridad del prompt 47.

Uso:
    python scripts/measure-ncm-vs-zstd.py
    python scripts/measure-ncm-vs-zstd.py --json examples/ncm-vs-zstd.json
"""

from __future__ import annotations

import argparse
import gzip
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "python"))

import zstandard  # noqa: E402

from hecate.ncm_tokenizer.subword import SubwordConfig, SubwordTokenizer  # noqa: E402

#: Documentos que se miden. Diez, fijos por orden alfabetico.
DOCUMENTOS: Final[int] = 10

#: Vocabulario del tokenizador. El mismo que `scripts/train-ncm-tokenizer.py` para que las cifras
#: sean comparables con el artefacto de `data/ncm-tokenizer-v2/subword.json`.
VOCABULARIO: Final[int] = 4096

#: Nivel de `zstd`. 19 es el que pide el ticket: maxima compresion sin entrenar diccionario.
NIVEL_ZSTD: Final[int] = 19

#: Nivel de `gzip`. 9 es el maximo de la libreria estandar.
NIVEL_GZIP: Final[int] = 9


def corpus() -> list[tuple[str, str]]:
    """Todo el markdown del repositorio, como `(ruta, texto)`.

    Returns:
        Los documentos, ordenados por ruta.
    """
    rutas = [RAIZ / "README.md", *sorted((RAIZ / "docs").rglob("*.md"))]
    return [
        (str(ruta.relative_to(RAIZ)).replace("\\", "/"), ruta.read_text(encoding="utf-8"))
        for ruta in rutas
    ]


def repartir() -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Separa los documentos de medida de los de entrenamiento.

    Los de medida son **los diez primeros por orden alfabetico**, no una muestra elegida a mano. El
    resto entrena el tokenizador, de forma que el vocabulario no ha visto el texto que se comprime.

    Returns:
        `(medida, entrenamiento)`.
    """
    todos = corpus()
    if len(todos) <= DOCUMENTOS:
        raise SystemExit(
            f"hacen falta mas de {DOCUMENTOS} documentos para entrenar sin fuga y hay {len(todos)}"
        )
    return todos[:DOCUMENTOS], todos[DOCUMENTOS:]


def empaquetar(ids: list[int], bits: int) -> bytes:
    """Empaqueta identificadores en un flujo de bits.

    Es la representacion que usaria la NCM: con un vocabulario de 4096 entradas cada identificador
    cabe en 12 bits, y empaquetarlos seguidos es lo que hace un codec de verdad. Guardar un `uint16`
    por identificador seria mas comodo y mediria 16 bits, que no es el vocabulario que hay.

    Args:
        ids: Identificadores, todos menores que `2 ** bits`.
        bits: Ancho de cada identificador.

    Returns:
        Los bytes empaquetados.

    Raises:
        ValueError: Si algun identificador no cabe en `bits`.
    """
    tope = 1 << bits
    acumulador = 0
    cuantos = 0
    salida = bytearray()
    for identificador in ids:
        if identificador >= tope:
            raise ValueError(f"el identificador {identificador} no cabe en {bits} bits")
        acumulador = (acumulador << bits) | identificador
        cuantos += bits
        while cuantos >= 8:
            cuantos -= 8
            salida.append((acumulador >> cuantos) & 0xFF)
    if cuantos:
        salida.append((acumulador << (8 - cuantos)) & 0xFF)
    return bytes(salida)


def desempaquetar(datos: bytes, bits: int, cuantos: int) -> list[int]:
    """Revierte [`empaquetar`].

    Args:
        datos: Bytes empaquetados.
        bits: Ancho de cada identificador.
        cuantos: Cuantos identificadores hay que extraer.

    Returns:
        Los identificadores.
    """
    mascara = (1 << bits) - 1
    acumulador = 0
    disponibles = 0
    salida: list[int] = []
    for byte in datos:
        acumulador = (acumulador << 8) | byte
        disponibles += 8
        while disponibles >= bits and len(salida) < cuantos:
            disponibles -= bits
            salida.append((acumulador >> disponibles) & mascara)
    return salida


def medir_ncm(tokenizador: SubwordTokenizer, textos: list[str]) -> dict[str, object]:
    """Mide el codec de subpalabras sobre todos los documentos.

    Args:
        tokenizador: Codec entrenado.
        textos: Documentos de medida.

    Returns:
        Bytes originales y comprimidos, tiempos y perdida.
    """
    originales = 0
    comprimidos = 0
    tokens = 0
    perdida = 0
    ms_compresion = 0.0
    ms_descompresion = 0.0

    for texto in textos:
        datos = texto.encode("utf-8")
        originales += len(datos)

        comienzo = time.perf_counter()
        ids = tokenizador.encode(texto)
        empaquetado = empaquetar(ids, 12)
        ms_compresion += (time.perf_counter() - comienzo) * 1000.0

        comienzo = time.perf_counter()
        recuperados = desempaquetar(empaquetado, 12, len(ids))
        reconstruido = tokenizador.decode(recuperados)
        ms_descompresion += (time.perf_counter() - comienzo) * 1000.0

        comprimidos += len(empaquetado)
        tokens += len(ids)
        if reconstruido != texto:
            perdida += len(reconstruido.encode("utf-8")) - len(datos)

    return {
        "compresor": "ncm-subword-12b",
        "bytes_originales": originales,
        "bytes_comprimidos": comprimidos,
        "ratio": originales / comprimidos if comprimidos else 0.0,
        "tokens": tokens,
        "bytes_por_token": originales / tokens if tokens else 0.0,
        "ms_compresion": ms_compresion,
        "ms_descompresion": ms_descompresion,
        "perdida_bytes": abs(perdida),
    }


def medir_zstd(textos: list[str]) -> dict[str, object]:
    """Mide `zstd` en el nivel pedido.

    Args:
        textos: Documentos de medida.

    Returns:
        Bytes originales y comprimidos, tiempos y perdida.
    """
    compresor = zstandard.ZstdCompressor(level=NIVEL_ZSTD)
    descompresor = zstandard.ZstdDecompressor()
    originales = 0
    comprimidos = 0
    perdida = 0
    ms_compresion = 0.0
    ms_descompresion = 0.0

    for texto in textos:
        datos = texto.encode("utf-8")
        originales += len(datos)

        comienzo = time.perf_counter()
        paquete = compresor.compress(datos)
        ms_compresion += (time.perf_counter() - comienzo) * 1000.0

        comienzo = time.perf_counter()
        vuelta = descompresor.decompress(paquete)
        ms_descompresion += (time.perf_counter() - comienzo) * 1000.0

        comprimidos += len(paquete)
        if vuelta != datos:
            perdida += abs(len(vuelta) - len(datos))

    return {
        "compresor": f"zstd-{NIVEL_ZSTD}",
        "bytes_originales": originales,
        "bytes_comprimidos": comprimidos,
        "ratio": originales / comprimidos if comprimidos else 0.0,
        "ms_compresion": ms_compresion,
        "ms_descompresion": ms_descompresion,
        "perdida_bytes": perdida,
    }


def medir_gzip(textos: list[str]) -> dict[str, object]:
    """Mide `gzip` en el nivel pedido.

    Args:
        textos: Documentos de medida.

    Returns:
        Bytes originales y comprimidos, tiempos y perdida.
    """
    originales = 0
    comprimidos = 0
    perdida = 0
    ms_compresion = 0.0
    ms_descompresion = 0.0

    for texto in textos:
        datos = texto.encode("utf-8")
        originales += len(datos)

        comienzo = time.perf_counter()
        paquete = gzip.compress(datos, compresslevel=NIVEL_GZIP)
        ms_compresion += (time.perf_counter() - comienzo) * 1000.0

        comienzo = time.perf_counter()
        vuelta = gzip.decompress(paquete)
        ms_descompresion += (time.perf_counter() - comienzo) * 1000.0

        comprimidos += len(paquete)
        if vuelta != datos:
            perdida += abs(len(vuelta) - len(datos))

    return {
        "compresor": f"gzip-{NIVEL_GZIP}",
        "bytes_originales": originales,
        "bytes_comprimidos": comprimidos,
        "ratio": originales / comprimidos if comprimidos else 0.0,
        "ms_compresion": ms_compresion,
        "ms_descompresion": ms_descompresion,
        "perdida_bytes": perdida,
    }


def main() -> int:
    """Mide los tres compresores sobre los mismos documentos y escribe el volcado.

    Returns:
        Cero si todo fue bien.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, default=RAIZ / "examples/ncm-vs-zstd.json")
    argumentos = parser.parse_args()

    medida, entrenamiento = repartir()
    textos = [texto for _, texto in medida]

    print(f"entrenamiento: {len(entrenamiento)} documentos (los de medida quedan fuera)")
    comienzo = time.perf_counter()
    tokenizador = SubwordTokenizer(SubwordConfig(vocab_size=VOCABULARIO)).train(
        [texto for _, texto in entrenamiento]
    )
    print(
        f"tokenizador entrenado en {time.perf_counter() - comienzo:.1f} s, "
        f"vocabulario {tokenizador.vocab_size}"
    )

    mediciones = [
        medir_ncm(tokenizador, textos),
        medir_zstd(textos),
        medir_gzip(textos),
    ]

    print(f"\n--- {len(textos)} documentos de docs/ ---")
    print(
        f"{'compresor':<18} {'original':>10} {'comprimido':>11} {'ratio':>7} "
        f"{'comp ms':>9} {'descomp ms':>11} {'perdida':>8}"
    )
    for medicion in mediciones:
        print(
            f"{medicion['compresor']:<18} {medicion['bytes_originales']:>10} "
            f"{medicion['bytes_comprimidos']:>11} {medicion['ratio']:>7.3f} "
            f"{medicion['ms_compresion']:>9.1f} {medicion['ms_descompresion']:>11.1f} "
            f"{medicion['perdida_bytes']:>8}"
        )

    ncm = mediciones[0]
    mejores = max(mediciones[1:], key=lambda m: m["ratio"])
    print(
        f"\nla NCM comprime {ncm['ratio']:.3f} y el mejor clasico {mejores['ratio']:.3f}: "
        f"{ncm['ratio'] / mejores['ratio'] - 1.0:+.1%} de la NCM frente a el"
    )
    perdidas = [m["ms_compresion"] for m in mediciones]
    print(
        f"tiempo de compresion: NCM {perdidas[0]:.1f} ms, "
        f"mediana de los clasicos {statistics.median(perdidas[1:]):.1f} ms"
    )

    volcado = {
        "documentos": [ruta for ruta, _ in medida],
        "documentos_entrenamiento": len(entrenamiento),
        "vocabulario": tokenizador.vocab_size,
        "fuga_de_datos": "los diez documentos medidos NO participan en el entrenamiento",
        "mediciones": mediciones,
    }
    argumentos.json.parent.mkdir(parents=True, exist_ok=True)
    argumentos.json.write_text(
        json.dumps(volcado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"escrito {argumentos.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
