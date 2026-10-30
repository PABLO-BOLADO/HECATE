#!/usr/bin/env python3
"""Auditoria del techo de recuperacion del cuantizador NCM.

Responde a una sola pregunta: **el 0,83 % de recuperacion de bytes, ¿es un limite del
cuantizador, del corpus, o del hecho de que el libro de codigos nunca se ha entrenado?**

El proyecto documenta en `docs/ncm.md` §5.bis una tabla de techo por tamano de libro
(0,83 % con K=32, 25,8 % con K=2048 y 4 etapas). Esa tabla se midio con el libro de
codigos **inicializado al azar**. Este script mide lo mismo, y ademas la misma
configuracion **despues de entrenar el libro** con `NcmTokenizer.train_codebooks`, que
existe en el modulo y no lo llama nadie en produccion.

Uso:
    python scripts/audit-ncm-recovery.py [--epochs 20] [--json salida.json]

No entrena ninguna cabeza ni toca pesos del transformer: solo el libro de codigos.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

import torch  # noqa: E402

from hecate.ncm_tokenizer.tokenizer_wrapper import (  # noqa: E402
    NcmTokenizer,
    TokenizerConfig,
)

#: Bytes de corpus que se usan por fuente. Suficiente para que el resultado no dependa
#: de una frase concreta y lo bastante pequeno para que el barrido sea rapido.
BYTES_POR_CORPUS = 60_000

#: Combinaciones del barrido. `num_stages` sigue la tabla de `docs/ncm.md` §5.bis para
#: que la columna «sin entrenar» sea comparable con la cifra ya publicada.
CONFIGURACIONES: list[tuple[int, int]] = [
    (32, 3),  # omision del proyecto
    (128, 3),
    (256, 3),
    (512, 4),
    (1024, 4),
    (2048, 4),
]


@dataclass
class Medida:
    """Una fila de la tabla de auditoria."""

    corpus: str
    codebook_size: int
    num_stages: int
    entrenado: bool
    epochs: int
    frames: int
    bytes_recovered_pct: float
    reconstruction_error: float
    compression_ratio: float
    encode_ms: float
    decode_ms: float


def corpus_readme() -> str:
    """README.md, el corpus con el que se midio la cifra publicada de 0,83 %."""
    return (RAIZ / "README.md").read_text(encoding="utf-8")[:BYTES_POR_CORPUS]


def corpus_docs() -> str:
    """Texto tecnico diverso: los primeros ficheros de `docs/` hasta el tope de bytes.

    Se recorren en orden alfabetico para que el resultado sea reproducible: el mismo
    arbol produce el mismo corpus, sin depender del sistema de ficheros.
    """
    trozos: list[str] = []
    total = 0
    for ruta in sorted((RAIZ / "docs").rglob("*.md")):
        texto = ruta.read_text(encoding="utf-8", errors="replace")
        trozos.append(texto)
        total += len(texto.encode("utf-8"))
        if total >= BYTES_POR_CORPUS:
            break
    return "".join(trozos)[:BYTES_POR_CORPUS]


def recuperacion(tokenizador: NcmTokenizer, texto: str) -> tuple[int, int, int]:
    """Devuelve ``(bytes_originales, bytes_recuperados, frames)``.

    La comparacion es **byte a byte posicion a posicion**, no por subcadena: se cuentan
    las posiciones donde el byte reconstruido coincide con el original. Contar
    subcadenas inflaria la cifra en textos repetitivos como el README.
    """
    original = texto.encode("utf-8")
    frames = tokenizador.text_to_frames(texto)
    codigos = tokenizador.encode_frames(frames)
    reconstruido = tokenizador.decode_codes(codigos)
    valores = (reconstruido.detach().to("cpu") * 127.5 + 127.5).round()
    bytes_reconstruidos = bytes(int(v) for v in valores.flatten().to(torch.int64).clamp(0, 255))[
        : len(original)
    ]
    aciertos = sum(1 for a, b in zip(original, bytes_reconstruidos, strict=False) if a == b)
    return len(original), aciertos, int(frames.shape[0])


def medir(
    corpus: str,
    texto: str,
    codebook_size: int,
    num_stages: int,
    *,
    epochs: int,
) -> list[Medida]:
    """Mide una configuracion sin entrenar y, si procede, entrenada."""
    filas: list[Medida] = []
    for entrenado in (False, True):
        config = TokenizerConfig(frame_dim=16, codebook_size=codebook_size, num_stages=num_stages)
        tokenizador = NcmTokenizer(config)
        # Cada medida parte del MISMO estado inicial: la semilla esta en la config, asi
        # que dos instancias son identicas. Sin esto, «entrenado» y «sin entrenar» no
        # serian comparables.
        if entrenado:
            if epochs <= 0:
                continue
            tokenizador.train_codebooks(tokenizador.text_to_frames(texto), epochs=epochs)

        t0 = time.perf_counter()
        frames = tokenizador.text_to_frames(texto)
        codigos = tokenizador.encode_frames(frames)
        t1 = time.perf_counter()
        reconstruido = tokenizador.decode_codes(codigos)
        t2 = time.perf_counter()

        original = texto.encode("utf-8")
        valores = (reconstruido.detach().to("cpu") * 127.5 + 127.5).round()
        bytes_reconstruidos = bytes(
            int(v) for v in valores.flatten().to(torch.int64).clamp(0, 255)
        )[: len(original)]
        aciertos = sum(1 for a, b in zip(original, bytes_reconstruidos, strict=False) if a == b)

        n_frames = int(frames.shape[0])
        # Cada trama son `frame_dim` bytes y ocupa `num_stages` codigos. El cociente es
        # cuanto se comprime el texto si cada codigo se empaqueta en ceil(log2 K) bits.
        bits_por_codigo = max(1, (codebook_size - 1).bit_length())
        bits_entrada = len(original) * 8
        bits_salida = n_frames * num_stages * bits_por_codigo
        filas.append(
            Medida(
                corpus=corpus,
                codebook_size=codebook_size,
                num_stages=num_stages,
                entrenado=entrenado,
                epochs=epochs if entrenado else 0,
                frames=n_frames,
                bytes_recovered_pct=round(100.0 * aciertos / max(1, len(original)), 2),
                reconstruction_error=round(tokenizador.reconstruction_error(frames), 3),
                compression_ratio=round(bits_entrada / max(1, bits_salida), 2),
                encode_ms=round((t1 - t0) * 1000.0, 1),
                decode_ms=round((t2 - t1) * 1000.0, 1),
            )
        )
    return filas


def tabla(filas: list[Medida]) -> str:
    """Tabla markdown de todas las medidas."""
    cabecera = (
        "| corpus | K | etapas | libro | bytes rec. | error | compresion "
        "| encode ms | decode ms |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
    )
    cuerpo = "".join(
        f"| `{f.corpus}` | {f.codebook_size} | {f.num_stages} | "
        f"{'entrenado' if f.entrenado else 'al azar'} | "
        f"**{f.bytes_recovered_pct} %** | {f.reconstruction_error} | "
        f"{f.compression_ratio}x | {f.encode_ms} | {f.decode_ms} |\n"
        for f in filas
    )
    return cabecera + cuerpo


def medir_holdout(epochs: int) -> list[Medida]:
    """Mide la recuperacion con el libro entrenado en `docs/` y evaluado en texto NUEVO.

    Esta es la unica medida que dice la verdad sobre el cuantizador. Entrenar el libro con
    el texto que luego se codifica da cifras altisimas que no significan nada: el libro ha
    memorizado los centroides de ese texto concreto. Aqui el libro solo ve `docs/`, y la
    evaluacion se hace sobre `README.md` (que nunca ha visto) y sobre un tramo reservado de
    `docs/` que queda fuera de la ventana de entrenamiento.
    """

    def leer(tope: int) -> str:
        trozos: list[str] = []
        total = 0
        for ruta in sorted((RAIZ / "docs").rglob("*.md")):
            texto = ruta.read_text(encoding="utf-8", errors="replace")
            trozos.append(texto)
            total += len(texto.encode("utf-8"))
            if total >= tope:
                break
        return "".join(trozos)[:tope]

    train = leer(200_000)
    test_readme = (RAIZ / "README.md").read_text(encoding="utf-8")[:40_000]
    test_reservado = leer(400_000)[200_000:240_000]

    filas: list[Medida] = []
    for codebook_size, num_stages in CONFIGURACIONES:
        if codebook_size < 128:
            continue  # el barrido de generalizacion empieza donde la aguja se mueve
        tokenizador = NcmTokenizer(
            TokenizerConfig(frame_dim=16, codebook_size=codebook_size, num_stages=num_stages)
        )
        if epochs > 0:
            tokenizador.train_codebooks(tokenizador.text_to_frames(train), epochs=epochs)
        for nombre, texto in (("README.md", test_readme), ("docs-reservado", test_reservado)):
            original, aciertos, n_frames = recuperacion(tokenizador, texto)
            bits_por_codigo = max(1, (codebook_size - 1).bit_length())
            filas.append(
                Medida(
                    corpus=nombre,
                    codebook_size=codebook_size,
                    num_stages=num_stages,
                    entrenado=epochs > 0,
                    epochs=epochs,
                    frames=n_frames,
                    bytes_recovered_pct=round(100.0 * aciertos / max(1, original), 2),
                    reconstruction_error=0.0,
                    compression_ratio=round(
                        original * 8 / max(1, n_frames * num_stages * bits_por_codigo), 2
                    ),
                    encode_ms=0.0,
                    decode_ms=0.0,
                )
            )
    return filas


def main() -> int:
    """Barre configuraciones x corpus y escribe la tabla."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=20, help="epocas de entrenamiento del libro")
    parser.add_argument("--json", type=Path, help="escribe las medidas en JSON")
    parser.add_argument(
        "--holdout",
        type=int,
        metavar="EPOCAS",
        help="solo la prueba de generalizacion con train/test separados",
    )
    args = parser.parse_args()

    torch.set_num_threads(max(1, torch.get_num_threads()))

    if args.holdout is not None:
        retenidas = medir_holdout(args.holdout)
        print("## Generalizacion con train y test separados\n")
        print("El libro se entrena **solo** con `docs/` y se evalua sobre texto que no ha visto.\n")
        print(tabla(retenidas))
        tope = max(retenidas, key=lambda f: f.bytes_recovered_pct)
        print(
            f"\n- Mejor recuperacion **en texto no visto**: "
            f"**{tope.bytes_recovered_pct} %** (corpus `{tope.corpus}`, "
            f"K={tope.codebook_size}, {tope.epochs} epocas)."
        )
        if args.json:
            args.json.write_text(
                json.dumps([asdict(f) for f in retenidas], indent=2), encoding="utf-8"
            )
            print(f"\nMedidas escritas en {args.json}")
        return 0

    corpus = {"README.md": corpus_readme(), "docs": corpus_docs()}

    medidas: list[Medida] = []
    for nombre, texto in corpus.items():
        for codebook_size, num_stages in CONFIGURACIONES:
            medidas.extend(medir(nombre, texto, codebook_size, num_stages, epochs=args.epochs))

    print(tabla(medidas))

    # Conclusion explicita: el script se niega a dejar el numero sin interpretar.
    def mejor_fila(nombre_corpus: str, *, entrenado: bool) -> Medida | None:
        candidatos = [f for f in medidas if f.corpus == nombre_corpus and f.entrenado is entrenado]
        return max(candidatos, key=lambda f: f.bytes_recovered_pct, default=None)

    print("\n## Conclusion\n")
    for nombre in corpus:
        azar = mejor_fila(nombre, entrenado=False)
        entr = mejor_fila(nombre, entrenado=True)
        if azar and entr:
            print(
                f"- `{nombre}`: mejor con K={azar.codebook_size} sin entrenar "
                f"**{azar.bytes_recovered_pct} %**; con el libro entrenado "
                f"**{entr.bytes_recovered_pct} %** "
                f"(K={entr.codebook_size})."
            )
    azar_global = max(medidas, key=lambda f: f.bytes_recovered_pct)
    print(
        f"- Maximo global: **{azar_global.bytes_recovered_pct} %** "
        f"(corpus `{azar_global.corpus}`, K={azar_global.codebook_size}, "
        f"{'entrenado' if azar_global.entrenado else 'sin entrenar'})."
    )
    if azar_global.bytes_recovered_pct < 30.0:
        print(
            "- **El 30 % no se alcanza** con este cuantizador en ninguna configuracion "
            "probada. Segun el criterio del ticket, eso cambia la naturaleza del trabajo: "
            "no es un problema de entrenamiento de cabezas."
        )
    else:
        print("- **Se supera el 30 %**, luego el techo no era del cuantizador.")

    if args.json:
        args.json.write_text(json.dumps([asdict(f) for f in medidas], indent=2), encoding="utf-8")
        print(f"\nMedidas escritas en {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
