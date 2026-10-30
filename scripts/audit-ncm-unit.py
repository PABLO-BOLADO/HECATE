#!/usr/bin/env python3
"""Auditoria de la unidad de cuantizacion de la NCM.

Responde a la pregunta que la auditoria `docs/audit/ncm-vs-spec.md` dejo abierta: **por que la
recuperacion de bytes en texto no visto es del orden del 6-10 % y no del 80 %, y que palanca la
mueve.**

Mide cuatro cosas, todas sobre el mismo corpus partido en entrenamiento y no visto:

1. Cuantas tramas distintas hay: si el objetivo se repite o no.
2. Techo del codec por capacidad, y la estructura del error: si el codec se equivoca de caracter
   o de vecino numerico de ASCII.
3. **Novedad del objetivo**: que proporcion de tramas no vistas tienen un tuplo de codigos que ya
   aparecio al entrenar. Ese porcentaje es el techo de cualquier clasificador, incluida la cabeza,
   y es la medida que decide el diagnostico.
4. La misma cuenta con unidades de subpalabra, que es el encuadre alternativo.

No toca pesos del transformador ni entrena la cabeza: solo libros de codigos. Asi lo medido es el
techo del **codec**, que es una cota superior para cualquier cabeza futura.

Uso:
    python scripts/audit-ncm-unit.py [--bytes-holdout 128000] [--epochs 20]
"""

from __future__ import annotations

import argparse
import gc
import itertools
import statistics
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

import torch  # noqa: E402

from hecate.ncm_tokenizer.tokenizer_wrapper import (  # noqa: E402
    NcmTokenizer,
    TokenizerConfig,
)

#: Proporcion del corpus que va a entrenamiento. El resto es el holdout.
FRACCION_TRAIN = 0.7

#: Configuraciones del barrido de capacidad. `(2048, 6)` y superiores los rechaza la propia
#: validacion de `TokenizerConfig` (`codebook_size ** num_stages > 2**63`), asi que la lista se
#: queda por debajo de ese borde y lo documenta.
CAPACIDADES: list[tuple[int, int]] = [(32, 3), (128, 3), (512, 4), (2048, 4), (4096, 4)]

#: Vocabularios del encuadre con subpalabras.
VOCABULARIOS: list[int] = [1024, 2048]

#: Palabras distintas que entran al entrenar el BPE. Las de menor frecuencia no cambian ninguna
#: de las tres cifras que se publican (bytes por token, frecuencia mediana, cobertura) y sí
#: cambian el tiempo y la memoria: sin el tope, 2048 fusiones sobre 50 000 palabras acababan en
#: un fallo nativo del intérprete en esta máquina.
MAX_PALABRAS = 20_000

#: Tramas por trozo al codificar. `VectorQuantizer.nearest` hace un `cdist` completo y con
#: libros grandes y muchas tramas no cabe en memoria.
TROZO = 256

#: Tramas de entrenamiento por omision y epochs. No se usan todas las del corpus a proposito:
#: `VectorQuantizer.update` recorre en Python cada codigo unico de cada trozo, y con 44 000
#: tramas y 20 epochs una sola configuracion de 4096 centroides tarda horas. Con esta
#: configuracion el barrido entero termina en minutos y sigue siendo un entrenamiento real
#: (40 000 actualizaciones de trama, del orden del corpus completo una vez).
TRAMAS_TRAIN = 4_000

#: Epochs por omision.
EPOCHS = 10

#: Presupuesto aparte para la prueba de memorizacion. Necesita mas epochs que el barrido: con
#: 10 el codec no llega a ajustar ni el texto que se le da, el contraste «mismo texto / no
#: visto» se colapsa y la comparacion deja de decir nada. Es lento porque `update` recorre en
#: Python cada codigo unico, y por eso se hace sobre una rebanada corta.
TRAMAS_MEMORIA = 2_000
EPOCHS_MEMORIA = 20


def corpus() -> str:
    """Todo el markdown de `docs/`, en orden estable."""
    return "\n".join(
        ruta.read_text(encoding="utf-8", errors="ignore")
        for ruta in sorted((RAIZ / "docs").rglob("*.md"))
    )


def partir(texto: str) -> tuple[str, str]:
    """Parte en entrenamiento y no visto."""
    corte = int(len(texto) * FRACCION_TRAIN)
    return texto[:corte], texto[corte:]


def codificar(tok: NcmTokenizer, frames: torch.Tensor) -> torch.Tensor:
    """`encode_frames` por trozos: cada trama es independiente, el `cdist` entero no."""
    salidas = [
        tok.encode_frames(frames[inicio : inicio + TROZO])
        for inicio in range(0, frames.shape[0], TROZO)
    ]
    return torch.cat(salidas, dim=0)


def entrenar(tok: NcmTokenizer, frames: torch.Tensor, epochs: int) -> None:
    """Entrena el libro **en una sola llamada**, como haria produccion.

    No se trocea a proposito, y esto costo un rato descubrirlo: `VectorQuantizer.update`
    re-siembra los codigos muertos hacia muestras del lote con una intensidad de
    `commitment` **en cada llamada**. Trocear en 8 trozos por epoca multiplica esos reinicios
    por 8 y destruye la convergencia: medido, `mismo texto` daba 6,69 % troceado frente a
    91,89 % en una llamada. El troceo de `codificar` si es correcto porque `encode_frames` no
    tiene estado.
    """
    tok.train_codebooks(frames, epochs=epochs)


def recuperacion(tok: NcmTokenizer, texto: str) -> tuple[float, list[int]]:
    """Recuperacion byte a byte y la lista de errores ``|original - reconstruido|``."""
    original = texto.encode("utf-8")
    valores = (tok.decode_codes(codificar(tok, tok.text_to_frames(texto))) * 127.5 + 127.5).round()
    reconstruido = bytes(int(valor) for valor in valores.flatten().to(torch.int64).clamp(0, 255))[
        : len(original)
    ]
    errores = [abs(a - b) for a, b in zip(original, reconstruido, strict=False)]
    aciertos = sum(1 for error in errores if error == 0)
    return 100.0 * aciertos / max(1, len(original)), errores


def tuplos(tok: NcmTokenizer, texto: str) -> list[tuple[int, ...]]:
    """El tuplo de codigos de cada trama: el objetivo que tendria que predecir la cabeza."""
    codigos = codificar(tok, tok.text_to_frames(texto))
    return [tuple(int(valor) for valor in fila) for fila in codigos]


def bpe(texto: str, vocab_size: int) -> list[tuple[bytes, bytes]]:
    """BPE por bytes, minimo y suficiente para medir repeticion y cobertura.

    Los simbolos son ``bytes`` y no enteros a proposito: con enteros, ``a + b`` los **sumaria**
    en vez de concatenarlos y las fusiones saldrian sin sentido.
    """
    corpus_palabras: dict[tuple[bytes, ...], int] = {}
    for palabra, veces in Counter(texto.split()).most_common(MAX_PALABRAS):
        clave = tuple(bytes([byte]) for byte in palabra.encode("utf-8"))
        corpus_palabras[clave] = corpus_palabras.get(clave, 0) + veces

    fusiones: list[tuple[bytes, bytes]] = []
    while len(fusiones) < vocab_size - 256:
        pares: Counter[tuple[bytes, bytes]] = Counter()
        for simbolos, veces in corpus_palabras.items():
            for par in itertools.pairwise(simbolos):
                pares[par] += veces
        if not pares:
            break
        (izquierda, derecha), veces = pares.most_common(1)[0]
        if veces < 2:
            break
        reemplazado: dict[tuple[bytes, ...], int] = {}
        for simbolos, cuenta in corpus_palabras.items():
            salida: list[bytes] = []
            posicion = 0
            while posicion < len(simbolos):
                if (
                    posicion < len(simbolos) - 1
                    and simbolos[posicion] == izquierda
                    and simbolos[posicion + 1] == derecha
                ):
                    salida.append(izquierda + derecha)
                    posicion += 2
                else:
                    salida.append(simbolos[posicion])
                    posicion += 1
            clave = tuple(salida)
            reemplazado[clave] = reemplazado.get(clave, 0) + cuenta
        corpus_palabras = reemplazado
        fusiones.append((izquierda, derecha))
    return fusiones


def tokenizar(palabra: str, fusiones: list[tuple[bytes, bytes]]) -> list[bytes]:
    """Aplica las fusiones a una palabra, en el orden en que se aprendieron."""
    simbolos = [bytes([byte]) for byte in palabra.encode("utf-8")]
    for izquierda, derecha in fusiones:
        salida: list[bytes] = []
        posicion = 0
        while posicion < len(simbolos):
            if (
                posicion < len(simbolos) - 1
                and simbolos[posicion] == izquierda
                and simbolos[posicion + 1] == derecha
            ):
                salida.append(izquierda + derecha)
                posicion += 2
            else:
                salida.append(simbolos[posicion])
                posicion += 1
        simbolos = salida
    return simbolos


def memoria_y_confusion(tok: NcmTokenizer, texto_train: str, texto_holdout: str) -> None:
    """Contraste memorizar/generalizar y a que byte se confunde cada byte.

    La segunda parte distingue dos fallos que se parecen: si el codec se equivocara de caracter
    al azar, el ``|delta|`` medio de los pares seria ~85; si aproxima un valor numerico y redondea
    al vecino, sera mucho menor. Es la comprobacion de «confunde ``e`` con ``f``, no con ``q``».
    """
    mismo, _ = recuperacion(tok, texto_train)
    visto, errores = recuperacion(tok, texto_holdout)
    dentro = sum(1 for error in errores if error <= 4)
    print(f"   mismo texto: {mismo:6.2f} %")
    print(f"   no visto:    {visto:6.2f} %")
    print(
        f"   error mediano={statistics.median(errores)} "
        f"medio={sum(errores) / len(errores):.2f} "
        f"a<=4={100.0 * dentro / len(errores):.1f} %"
    )

    print("   ¿A que se confunde? Pares (original -> reconstruido) mas frecuentes")
    original = texto_holdout.encode("utf-8")
    valores = (
        tok.decode_codes(codificar(tok, tok.text_to_frames(texto_holdout))) * 127.5 + 127.5
    ).round()
    reconstruido = bytes(int(valor) for valor in valores.flatten().to(torch.int64).clamp(0, 255))[
        : len(original)
    ]
    confusion: Counter[tuple[int, int]] = Counter(
        (a, b) for a, b in zip(original, reconstruido, strict=False) if a != b
    )
    for (a, b), veces in confusion.most_common(8):
        letra_a = chr(a) if 32 <= a < 127 else "?"
        letra_b = chr(b) if 32 <= b < 127 else "?"
        print(f"     {letra_a!r}({a:3d}) -> {letra_b!r}({b:3d})  delta={b - a:+4d}  x{veces}")
    deltas = [abs(b - a) for (a, b), veces in confusion.items() for _ in range(min(veces, 200))]
    print(
        f"   |delta| medio={sum(deltas) / len(deltas):.2f}  "
        f"mediana={statistics.median(deltas)}  (al azar seria ~85)"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bytes-holdout", type=int, default=128_000)
    parser.add_argument("--tramas-train", type=int, default=TRAMAS_TRAIN)
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    parser.add_argument("--tramas-memoria", type=int, default=TRAMAS_MEMORIA)
    parser.add_argument("--epochs-memoria", type=int, default=EPOCHS_MEMORIA)
    argumentos = parser.parse_args()

    train, holdout = partir(corpus())
    texto_holdout = holdout.encode("utf-8")[: argumentos.bytes_holdout].decode(
        "utf-8", errors="ignore"
    )
    print(f"train {len(train.encode()):,} B · holdout {len(texto_holdout.encode()):,} B")

    # Las subpalabras van primero, y sin ningun modelo de torch vivo: es la unica seccion que
    # no necesita torch y hacerla con cinco tokenizadores en memoria acabo en un fallo nativo
    # del interprete en esta maquina.
    print("\n1. El objetivo con unidades de subpalabra")
    subpalabras(train, holdout)
    gc.collect()

    print("\n2. ¿Se repite el objetivo?")
    for frame_dim in (8, 16):
        frames = NcmTokenizer(TokenizerConfig(frame_dim=frame_dim)).text_to_frames(train)
        distintos = len({tuple(fila.tolist()) for fila in frames})
        print(
            f"   frame_dim={frame_dim:2d}: {frames.shape[0]:6,} tramas, "
            f"{distintos:6,} distintas ({100.0 * distintos / frames.shape[0]:5.1f} % unicas)"
        )

    frames_train = NcmTokenizer(TokenizerConfig()).text_to_frames(train)[: argumentos.tramas_train]
    texto_train = train.encode("utf-8")[: int(frames_train.shape[0]) * 16].decode(
        "utf-8", errors="ignore"
    )

    print("\n3. ¿Memoriza o generaliza? (K=2048, 4 etapas)")
    rebanada = frames_train[: argumentos.tramas_memoria]
    memorizador = NcmTokenizer(TokenizerConfig(frame_dim=16, codebook_size=2048, num_stages=4))
    entrenar(memorizador, rebanada, argumentos.epochs_memoria)
    memoria_y_confusion(memorizador, texto_train[: int(rebanada.shape[0]) * 16], texto_holdout)
    gc.collect()

    print(f"\n4. Techo del codec con {frames_train.shape[0]:,} tramas de entrenamiento")
    print(f"   {'K':>6} {'etapas':>7} {'bits':>5} {'recuperacion %':>15}")
    for codebook_size, num_stages in CAPACIDADES:
        config = TokenizerConfig(frame_dim=16, codebook_size=codebook_size, num_stages=num_stages)
        tok = NcmTokenizer(config)
        entrenar(tok, frames_train, argumentos.epochs)
        porcentaje, _ = recuperacion(tok, texto_holdout)
        bits = num_stages * (codebook_size - 1).bit_length()
        print(f"   {codebook_size:>6} {num_stages:>7} {bits:>5} {porcentaje:>14.2f} %")

    print("\n5. Novedad del objetivo: ¿la cabeza podria haberlo visto antes? (K=2048, 4)")
    vistos = Counter(tuplos(memorizador, texto_train))
    frecuencias = sorted(vistos.values(), reverse=True)
    nuevos = tuplos(memorizador, texto_holdout)
    repetidos = sum(1 for tuplo in nuevos if tuplo in vistos)
    print(f"   tuplos distintos en train: {len(vistos):,} de {sum(frecuencias):,}")
    print(
        f"   frecuencia por tuplo: mediana={statistics.median(frecuencias)} "
        f"media={sum(frecuencias) / len(frecuencias):.2f} max={frecuencias[0]}"
    )
    print(f"   tuplos vistos una sola vez: {sum(1 for f in frecuencias if f == 1):,}")
    print(
        f"   holdout: {len(nuevos):,} tramas, {repetidos:,} con tuplo ya visto "
        f"({100.0 * repetidos / max(1, len(nuevos)):.2f} %)"
    )
    print("   -> techo de un clasificador que predijera el tuplo exacto.")
    return 0


def subpalabras(train: str, holdout: str) -> None:
    """Repeticion del objetivo y cobertura cuando la unidad es una subpalabra."""
    print(f"   {'vocab':>6} {'bytes/token':>12} {'freq mediana':>13} {'holdout visto %':>16}")
    for vocab in VOCABULARIOS:
        fusiones = bpe(train, vocab)
        frecuencias_token: Counter[bytes] = Counter()
        for palabra, veces in Counter(train.split()).items():
            for simbolo in tokenizar(palabra, fusiones):
                frecuencias_token[simbolo] += veces
        total = sum(frecuencias_token.values())
        bytes_totales = len(" ".join(train.split()).encode("utf-8"))
        del_holdout: Counter[bytes] = Counter()
        for palabra, veces in Counter(holdout.split()).items():
            for simbolo in tokenizar(palabra, fusiones):
                del_holdout[simbolo] += veces
        conocidos = sum(
            veces for simbolo, veces in del_holdout.items() if simbolo in frecuencias_token
        )
        valores = sorted(frecuencias_token.values(), reverse=True)
        cubren90 = next(
            indice
            for indice, acumulado in enumerate(itertools.accumulate(valores), 1)
            if acumulado >= 0.9 * total
        )
        print(
            f"   {vocab:>6} {bytes_totales / total:>12.2f} "
            f"{statistics.median(valores):>13} "
            f"{100.0 * conocidos / max(1, sum(del_holdout.values())):>15.2f} %"
        )
        print(
            f"     {len(frecuencias_token):,} tokens en uso, "
            f"{cubren90:,} cubren el 90 % del trafico, "
            f"{sum(1 for v in valores if v == 1):,} vistos una sola vez"
        )


if __name__ == "__main__":
    raise SystemExit(main())
