#!/usr/bin/env python3
"""Entrena el tokenizador de subpalabras sobre el corpus del repositorio.

Es el ticket 3 del prompt 44, con una correccion de diseno documentada en
`docs/research/04-subword-tokenizer.md` §4: **no hay VQ sobre las subpalabras**. El vocabulario
hace de libro de codigos, porque un VQ sobre simbolos ya discretos anade una perdida que no
compensa (12 bits por token frente a 15 de un libro 32x3) y rompe la propiedad de que decodificar
sea una busqueda en tabla.

Uso:
    python scripts/train-ncm-tokenizer.py                     # 4096 tokens, holdout por documento
    python scripts/train-ncm-tokenizer.py --vocab-size 2048 --json salida.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.ncm_tokenizer.subword import SubwordConfig, SubwordTokenizer  # noqa: E402

#: Fraccion de documentos que va a validacion. El corte es **por documento**, no por linea: partir
#: por linea filtraria contexto y la validacion dejaria de ser texto no visto.
FRACCION_VALIDACION = 0.2

#: Directorio del artefacto. Esta en `.gitignore` a proposito: es derivado y se regenera con este
#: script en segundos. Versionar un binario que se puede reconstruir no aporta y engorda el repo.
SALIDA = RAIZ / "data" / "ncm-tokenizer-v2"


def documentos() -> list[tuple[str, str]]:
    """Corpus como lista de ``(ruta, texto)``: `README.md` y todo el markdown de `docs/`.

    Devolver la ruta permite partir por documento sin depender del orden de lectura.
    """
    rutas = [RAIZ / "README.md", *sorted((RAIZ / "docs").rglob("*.md"))]
    return [
        (str(ruta.relative_to(RAIZ)).replace("\\", "/"), ruta.read_text(encoding="utf-8"))
        for ruta in rutas
    ]


def partir(
    corpus: list[tuple[str, str]], fraccion: float = FRACCION_VALIDACION
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Parte por documento, alternando, para que los dos lados tengan de todo.

    Alternar por indice en vez de cortar por la mitad evita que toda la validacion sea un unico
    subdirectorio de `docs/` con un estilo distinto.
    """
    corte = max(1, int(len(corpus) * fraccion))
    validacion = corpus[:: max(1, len(corpus) // corte)][:corte]
    rutas_validacion = {ruta for ruta, _ in validacion}
    entrenamiento = [(ruta, texto) for ruta, texto in corpus if ruta not in rutas_validacion]
    return entrenamiento, validacion


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vocab-size", type=int, default=4096)
    parser.add_argument("--min-frequency", type=int, default=2)
    parser.add_argument("--json", type=Path, default=None, help="escribe el informe en JSON")
    argumentos = parser.parse_args()

    corpus = documentos()
    entrenamiento, validacion = partir(corpus)
    textos_train = [texto for _, texto in entrenamiento]
    textos_val = [texto for _, texto in validacion]
    bytes_train = sum(len(texto.encode("utf-8")) for texto in textos_train)
    bytes_val = sum(len(texto.encode("utf-8")) for texto in textos_val)
    print(f"documentos: {len(corpus)} ({len(entrenamiento)} train / {len(validacion)} val)")
    print(f"bytes: {bytes_train:,} train / {bytes_val:,} val")
    if bytes_train < 1_000_000:
        print(
            f"  aviso: el corpus son {bytes_train:,} B; el prompt pedia 1 MB. Se mide con lo que "
            "hay y se declara, en vez de rellenar con texto sintetico."
        )

    arranque = time.perf_counter()
    tokenizer = SubwordTokenizer(
        SubwordConfig(vocab_size=argumentos.vocab_size, min_frequency=argumentos.min_frequency)
    ).train(textos_train)
    segundos = time.perf_counter() - arranque

    destino = SALIDA / "subword.json"
    tokenizer.save(destino)

    stats_train = tokenizer.stats(textos_train)
    stats_val = tokenizer.stats(textos_val)
    # La propiedad que sostiene todo el cambio: con ids del propio `encode`, la decodificacion es
    # exacta. Si esto fallara, "recuperacion = top-1" seria falso.
    exacto = all(tokenizer.decode(tokenizer.encode(texto)) == texto for _, texto in corpus)

    informe = {
        "vocab_size_pedido": argumentos.vocab_size,
        "vocab_size_efectivo": tokenizer.vocab_size,
        "merges": len(tokenizer.merges),
        "min_frequency": argumentos.min_frequency,
        "documentos": len(corpus),
        "documentos_train": len(entrenamiento),
        "documentos_val": len(validacion),
        "bytes_train": bytes_train,
        "bytes_val": bytes_val,
        "segundos_entrenamiento": round(segundos, 2),
        "bytes_por_token_train": round(stats_train["bytes_per_token"], 3),
        "bytes_por_token_val": round(stats_val["bytes_per_token"], 3),
        "tokens_train": int(stats_train["tokens"]),
        "tokens_val": int(stats_val["tokens"]),
        "entradas_usadas": int(stats_train["entries_used"]),
        "decodificacion_exacta": exacto,
        "artefacto": str(destino.relative_to(RAIZ)).replace("\\", "/"),
    }

    print(f"\nvocabulario: {tokenizer.vocab_size} ({len(tokenizer.merges)} fusiones)")
    print(f"entrenamiento: {segundos:.2f} s")
    print(
        f"bytes/token: {stats_train['bytes_per_token']:.2f} train · "
        f"{stats_val['bytes_per_token']:.2f} val"
    )
    print(f"tokens: {int(stats_train['tokens']):,} train · {int(stats_val['tokens']):,} val")
    print(f"entradas usadas: {int(stats_train['entries_used'])} de {tokenizer.vocab_size}")
    print(f"decodificacion exacta en todo el corpus: {'si' if exacto else 'NO'}")
    print(f"guardado en {informe['artefacto']}")

    if argumentos.json is not None:
        argumentos.json.parent.mkdir(parents=True, exist_ok=True)
        argumentos.json.write_text(json.dumps(informe, indent=2) + "\n", encoding="utf-8")
        print(f"informe escrito en {argumentos.json}")

    return 0 if exacto else 1


if __name__ == "__main__":
    raise SystemExit(main())
