"""Mide la NCM como modelo de entropia dentro de un codificador aritmetico.

# Que mide, y que NO mide

Mide el tamano **real** de la codificacion aritmetica de cada documento usando
``P(token | contexto)`` de la NCM como modelo, y lo compara con lzma, bz2 y zlib.

NO mide el pipeline NCM completo del ADR 0027 (tokenizar + cuantizar + codificar).
Son preguntas distintas y el ADR 0027 sigue en pie: alli el pipeline perdia contra
zstd por la cuantizacion del tokenizador; aqui se mide si la **distribucion del
modelo** es buena para codificar.

# La condicion que hace valida la cifra

Solo se usan los documentos del split ``test`` de ``examples/ncm-corpus-split.json``.
El primer intento uso tres documentos de ``docs/research/`` y salio 2.683 bits/byte;
**dos de los tres estaban en ``train``**, asi que la cifra estaba contaminada y se
descarto. La cifra valida es la de ``test``.

Uso:
    python scripts/measure-ncm-entropy.py
    python scripts/measure-ncm-entropy.py --json examples/ncm-entropy.json
"""

from __future__ import annotations

import argparse
import bz2
import hashlib
import json
import lzma
import pathlib
import sys
import zlib
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

import torch

from hecate.ncm_entropy.arithmetic import (
    CodificadorDeRango,
    DescodificadorDeRango,
    TablaDeFrecuencias,
)
from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import (
    FragmentConfig,
    NcmLayerFragment,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELO = "ncm-transformer-v1-d64.pt"


def cargar_ncm() -> tuple[NcmLayerFragment, torch.Tensor, torch.Tensor, torch.Tensor, Any]:
    """Carga la NCM y devuelve (modelo, embeddings, proyeccion, sesgo, tokenizador)."""
    tokenizador = SubwordTokenizer.load(ROOT / "data" / "ncm-tokenizer-v2" / "subword.json")
    estado = torch.load(ROOT / "data" / MODELO, map_location="cpu", weights_only=False)
    dim = estado["embedding.weight"].shape[1]
    config = FragmentConfig(d_model=dim, n_heads=4, d_ff=dim * 2, layer_start=0, layer_end=3)
    modelo = NcmLayerFragment(config)
    modelo.load_state_dict(
        {k.removeprefix("fragment."): v for k, v in estado.items() if k.startswith("fragment.")},
        strict=False,
    )
    modelo.eval()
    return (
        modelo,
        estado["embedding.weight"],
        estado["head.projection.weight"],
        estado["head.projection.bias"],
        tokenizador,
    )


def codificar(
    modelo: NcmLayerFragment,
    embedding: torch.Tensor,
    proyeccion: torch.Tensor,
    sesgo: torch.Tensor,
    ids: list[int],
) -> bytes:
    """Codifica la secuencia de tokens con el modelo como entropia."""
    x = torch.tensor([ids], dtype=torch.long)
    with torch.no_grad():
        oculto = embedding[x]
        salida = modelo(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        logits = oculto @ proyeccion.T + sesgo
        probs = torch.softmax(logits[0, :-1], dim=-1)
    codificador = CodificadorDeRango()
    tablas = [TablaDeFrecuencias.desde_probabilidades(fila) for fila in probs.tolist()]
    for tabla, simbolo in zip(tablas, ids[1:], strict=True):
        codificador.codificar(tabla, simbolo)
    comprimido = codificador.terminar()

    # Roundtrip: sin esto la cifra no vale nada.
    descodificador = DescodificadorDeRango(comprimido)
    recuperados = [descodificador.descodificar(tabla) for tabla in tablas]
    if recuperados != ids[1:]:
        raise SystemExit("roundtrip fallido: el codificador no reconstruye los tokens")
    return comprimido


def medir_documento(
    ruta: str,
    contexto: tuple[NcmLayerFragment, torch.Tensor, torch.Tensor, torch.Tensor, Any],
) -> dict[str, Any] | None:
    """Codifica un documento y mide los cuatro compresores sobre los mismos bytes."""
    modelo, embedding, proyeccion, sesgo, tokenizador = contexto
    p = ROOT / ruta
    if not p.is_file():
        return None
    datos = p.read_bytes()
    ids = tokenizador.encode(datos.decode("utf-8", errors="replace"))
    if len(ids) < 2:
        return None
    comprimido = codificar(modelo, embedding, proyeccion, sesgo, ids)
    o = len(datos)
    return {
        "ruta": ruta,
        "bytes": o,
        # La huella va sobre el contenido con fin de linea normalizado.
        #
        # # El defecto que esto cierra, y que dejo una puerta roja cinco releases
        #
        # `datos` son los BYTES del fichero, y en este arbol conviven dos finales de linea: el disco
        # puede tener CRLF (lo escribe `Set-Content` y lo deja OneDrive) mientras `.gitattributes`
        # impone `eol=lf` en el blob. Hashear los bytes crudos mete 183 `\r` en la huella que no son
        # contenido, y entonces la puerta de release compara una huella de CRLF contra un fichero en
        # LF y acusa al documento de haber cambiado.
        #
        # Paso de verdad: `e48740c` midio `volume-verdict-v39.md` con CRLF (huella 6edcb5c) y el
        # blob de git es LF (14df931). La puerta comparaba LF contra 6edcb5c y llevaba ROJA desde
        # entonces; solo pasaba mientras el disco conservaba el CRLF de la medicion. Se descubrio al
        # emitir el `v3.9.0-rc1` y no re-verificar.
        "sha256": hashlib.sha256(datos.replace(b"\r\n", b"\n")).hexdigest(),
        "tokens": len(ids),
        "ncm": len(comprimido),
        "lzma": len(lzma.compress(datos, preset=9 | lzma.PRESET_EXTREME)),
        "bz2": len(bz2.compress(datos, 9)),
        "zlib": len(zlib.compress(datos, 9)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="NCM como modelo de entropia")
    parser.add_argument("--json", type=pathlib.Path, default=None)
    args = parser.parse_args()

    split = json.loads((ROOT / "examples" / "ncm-corpus-split.json").read_text(encoding="utf-8"))
    rutas = [str(item["ruta"]) for item in split["test"]]
    contexto = cargar_ncm()

    print("=== NCM como modelo de entropia (split test, fuera de muestra) ===")
    print(f"documentos: {len(rutas)}\n")
    print(f"{'documento':<46} {'bytes':>7} {'NCM':>7} {'lzma':>7} {'bz2':>7} {'zlib':>7}")

    filas = [f for ruta in rutas if (f := medir_documento(ruta, contexto)) is not None]
    for f in filas:
        print(
            f"{pathlib.Path(f['ruta']).name[:46]:<46} {f['bytes']:>7} {f['ncm']:>7} "
            f"{f['lzma']:>7} {f['bz2']:>7} {f['zlib']:>7}"
        )

    tot = {c: sum(f[c] for f in filas) for c in ("bytes", "ncm", "lzma", "bz2", "zlib")}
    o = max(1, tot["bytes"])
    print(f"\n{'-' * 88}\n{'TOTAL':<46} {tot['bytes']:>7}")
    for nombre in ("ncm", "lzma", "bz2", "zlib"):
        print(f"  {nombre:<28} {tot[nombre]:>8} B   {tot[nombre] * 8 / o:>6.3f} bits/byte")

    clasicos = min(tot["lzma"], tot["bz2"], tot["zlib"])
    candidatos = ("ncm", "lzma", "bz2", "zlib")
    minimo = min(tot[n] for n in candidatos)
    quien = next(n for n in candidatos if tot[n] == minimo)
    print(f"\n  mejor: {quien} con {minimo * 8 / o:.3f} bits/byte")
    print(f"  la NCM frente al mejor clasico: {100.0 * (clasicos - tot['ncm']) / clasicos:+.1f} %")

    if args.json:
        args.json.write_text(
            json.dumps(
                {
                    "split": "test",
                    "manifiesto": "examples/ncm-test-manifest.txt",
                    "modelo": MODELO,
                    "documentos": filas,
                    "total": tot,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        print(f"\nescrito {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
