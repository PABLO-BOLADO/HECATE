"""Mide si comprimir el residuo de la NCM bate a comprimir la secuencia original.

# La hipotesis, y donde esta escrita

En `python/hecate/ncm_entropy/residual.py`: `zstd(residuo(texto))` es al menos un 20 % menor
que `zstd(texto)` porque el modelo acierta parte de las subpalabras y un acierto da residuo cero.
# La vara, y por que no es el texto

El baseline es `zstd` sobre los **mismos ids** en dos bytes fijos. Comparar el residuo contra `zstd`
del texto UTF-8 seria comparar dos representaciones distintas: el texto no ha pasado por el
tokenizador. Se publica tambien `zstd` del texto como referencia, para que se vea si el camino de
tokens sirve de algo, pero la hipotesis se juzga contra la secuencia de ids.

# Sobre el manifiesto congelado

Los 16 documentos de `examples/ncm-test-manifest.txt`. Las cifras se declaran con su corpus, como
exige la regla de estructura congelada.

Uso:
    python scripts/measure-ncm-residual.py
    python scripts/measure-ncm-residual.py --json examples/ncm-residual.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import zlib
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

import torch

from hecate.ncm_entropy.residual import (
    ids_sin_residuo,
    prediccion,
    residuo_rango,
    residuo_xor,
)
from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELO = "ncm-transformer-v1-d64.pt"
MANIFIESTO = "examples/ncm-test-manifest.txt"

#: Compresor clasico. `compression.zstd` llega con Python 3.14 (PEP 784); si no estuviera, se cae a
#: `zlib` y el informe lo dice, porque un zstd de mentira llamandose zlib invalidaria la
#: comparacion.
try:
    from compression import zstd as _zstd
except ImportError:  # pragma: no cover - depende de la version del interprete
    _zstd = None


@dataclass(frozen=True)
class Resultado:
    """Lo medido sobre un documento."""

    ruta: str
    bytes_texto: int
    zstd_texto: int
    ids_sin_residuo: int
    xor_crudo: int
    xor_comprimido: int
    rango_crudo: int
    rango_comprimido: int
    aciertos: int
    posiciones: int


def comprimir(datos: bytes) -> int:
    """Tamano comprimido con zstd, o con zlib si el interprete no trae zstd."""
    if _zstd is not None:
        return len(_zstd.compress(datos, level=19))
    return len(zlib.compress(datos, 9))


def nombre_compresor() -> str:
    return "zstd" if _zstd is not None else "zlib"


def rutas_del_manifiesto() -> list[str]:
    ruta = ROOT / MANIFIESTO
    if not ruta.is_file():
        raise SystemExit(f"falta {MANIFIESTO}: una cifra del NCM sin manifiesto no se publica")
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    return [linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")]


def cargar_ncm() -> tuple[
    NcmLayerFragment, torch.Tensor, torch.Tensor, torch.Tensor, SubwordTokenizer
]:
    tokenizador = SubwordTokenizer.load(ROOT / "data" / "ncm-tokenizer-v2" / "subword.json")
    estado = torch.load(ROOT / "data" / MODELO, map_location="cpu", weights_only=False)
    dimension = estado["embedding.weight"].shape[1]
    config = FragmentConfig(
        d_model=dimension, n_heads=4, d_ff=dimension * 2, layer_start=0, layer_end=3
    )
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


@dataclass(frozen=True)
class Modelo:
    """El modelo y sus piezas, agrupados para no pasar seis posicionales."""

    fragmento: NcmLayerFragment
    embedding: torch.Tensor
    proyeccion: torch.Tensor
    sesgo: torch.Tensor
    tokenizador: SubwordTokenizer


def medir_documento(ruta: str, modelo: Modelo) -> Resultado | None:
    """Codifica el residuo de un documento por las dos variantes y mide los cuatro tamanos."""
    fichero = ROOT / ruta
    if not fichero.is_file():
        raise SystemExit(f"el manifiesto cita {ruta}, que no existe")
    datos = fichero.read_bytes()
    ids = modelo.tokenizador.encode(datos.decode("utf-8", errors="replace"))
    if len(ids) < 3:
        return None

    x = torch.tensor([ids], dtype=torch.long)
    with torch.no_grad():
        oculto = modelo.embedding[x]
        salida = modelo.fragmento(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        filas = torch.softmax(oculto[0, :-1] @ modelo.proyeccion.T + modelo.sesgo, dim=-1)

    predichos = prediccion(filas)
    xor_crudo, xor = residuo_xor(ids, predichos)
    rango_crudo, _rango = residuo_rango(ids, filas)
    original = ids_sin_residuo(ids)

    return Resultado(
        ruta=ruta,
        bytes_texto=len(datos),
        zstd_texto=comprimir(datos),
        ids_sin_residuo=comprimir(original),
        xor_crudo=len(xor_crudo),
        xor_comprimido=comprimir(xor_crudo),
        rango_crudo=len(rango_crudo),
        rango_comprimido=comprimir(rango_crudo),
        aciertos=xor.aciertos,
        posiciones=xor.posiciones,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Residuo de la NCM comprimido con zstd")
    parser.add_argument("--json", type=pathlib.Path, default=None)
    args = parser.parse_args()

    modelo, embedding, proyeccion, sesgo, tokenizador = cargar_ncm()
    contexto = Modelo(
        fragmento=modelo,
        embedding=embedding,
        proyeccion=proyeccion,
        sesgo=sesgo,
        tokenizador=tokenizador,
    )
    test = rutas_del_manifiesto()

    print("=== NCM: comprimir el RESIDUO frente a comprimir la secuencia ===")
    print(f"documentos: {len(test)}   ·   compresor: {nombre_compresor()}\n")
    print(
        f"{'documento':<44} {'texto':>7} {nombre_compresor():>7} {'ids':>7} "
        f"{'xor':>7} {'rango':>7} {'acierto':>8}"
    )

    filas = [
        resultado for ruta in test if (resultado := medir_documento(ruta, contexto)) is not None
    ]
    for f in filas:
        print(
            f"{pathlib.Path(f.ruta).name[:44]:<44} {f.bytes_texto:>7} {f.zstd_texto:>7} "
            f"{f.ids_sin_residuo:>7} {f.xor_comprimido:>7} {f.rango_comprimido:>7} "
            f"{100.0 * f.aciertos / f.posiciones:>7.1f}%"
        )

    def total(campo: str) -> int:
        return sum(getattr(f, campo) for f in filas)

    base = total("ids_sin_residuo")
    xor = total("xor_comprimido")
    rango = total("rango_comprimido")
    aciertos = total("aciertos")
    posiciones = total("posiciones")

    print(f"\n{'-' * 92}")
    print(
        f"{'TOTAL':<44} {total('bytes_texto'):>7} {total('zstd_texto'):>7} {base:>7} "
        f"{xor:>7} {rango:>7} {100.0 * aciertos / posiciones:>7.1f}%"
    )
    print()
    mejora_xor = 100.0 * (base - xor) / base
    mejora_rango = 100.0 * (base - rango) / base
    print(f"  acierto del modelo (top-1): {100.0 * aciertos / posiciones:.2f} % de las posiciones")
    print(f"  residuo xor   {xor:>8} B   {mejora_xor:+6.2f} % frente a los ids")
    print(f"  residuo rango {rango:>8} B   {mejora_rango:+6.2f} % frente a los ids")
    mejor = max(mejora_xor, mejora_rango)
    print()
    print(
        "VEREDICTO: "
        + (
            "la hipotesis se cumple (>=20 %)"
            if mejor >= 20.0
            else "la hipotesis NO se cumple: el residuo no llega al 20 %"
        )
    )
    if mejor < 0:
        print("  El residuo es PEOR que la secuencia original: los ids no conservan estructura,")
        print("  que fallar produce un numero tan grande como el original.")

    if args.json:
        args.json.write_text(
            json.dumps(
                {
                    "manifiesto": MANIFIESTO,
                    "modelo": MODELO,
                    "compresor": nombre_compresor(),
                    "documentos": [f.__dict__ for f in filas],
                    "total": {
                        "bytes_texto": total("bytes_texto"),
                        "zstd_texto": total("zstd_texto"),
                        "ids_sin_residuo": base,
                        "xor_comprimido": xor,
                        "rango_comprimido": rango,
                        "aciertos": aciertos,
                        "posiciones": posiciones,
                    },
                    "mejora_xor_pct": mejora_xor,
                    "mejora_rango_pct": mejora_rango,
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
