"""Mide si el tokenizador guiado por la predicción emite menos tokens que el BPE sobre código.

# La hipótesis, y dónde está escrita

En `python/hecate/ncm_entropy/code_tokenizer.py`: agrupar mientras la NCM acierte emite al menos un
25 % menos de tokens que el BPE sobre los mismos ficheros de código.

# El corpus, y por qué es de código

`examples/ncm-code-manifest.txt`. Son ficheros fuente del propio repositorio, elegidos con una regla
mecánica (el primer `.rs` por crate, ordenado, más el módulo NCM) para que la lista no se elija a
gusto. No se solapa con `examples/ncm-test-manifest.txt`, que es prosa: si se midiera sobre prosa se
estaría midiendo lo mismo que el ticket 5.

# La vara

Los tokens BPE del mismo texto, contados con `SubwordTokenizer.encode`. Y el aviso del coste: los
grupos no se pueden reconstruir sin el modelo, así que la tabla publica también el tamaño del modelo
para que se vea si el ahorro paga el precio.

Uso:
    python scripts/measure-ncm-code-tokenizer.py
    python scripts/measure-ncm-code-tokenizer.py --json examples/ncm-code-tokenizer.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

import torch

from hecate.ncm_entropy.code_tokenizer import (
    TOPE_DE_GRUPO,
    VARIANTES,
    Fragmentacion,
    fragmentar,
)
from hecate.ncm_entropy.residual import prediccion
from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELO = "ncm-transformer-v1-d64.pt"
MANIFIESTO = "examples/ncm-code-manifest.txt"

#: Umbral de la hipótesis, escrito aquí y no en el informe.
UMBRAL_PCT = 25.0


@dataclass(frozen=True)
class Modelo:
    """El modelo y sus piezas, agrupados para no pasar seis posicionales."""

    fragmento: NcmLayerFragment
    embedding: torch.Tensor
    proyeccion: torch.Tensor
    sesgo: torch.Tensor
    tokenizador: SubwordTokenizer


@dataclass(frozen=True)
class Resultado:
    """Lo medido sobre un fichero."""

    ruta: str
    bytes_texto: int
    sha256: str
    tokens_bpe: int
    estricto: Fragmentacion
    relajado: Fragmentacion


def rutas_del_manifiesto(manifiesto: str = MANIFIESTO) -> list[str]:
    """Las rutas del manifiesto, sin comentarios ni líneas vacías.

    # Por qué el manifiesto es un argumento

    La cifra del ticket 8 del prompt 59 (−40,31 %) se midió sobre **código**. Aplicarla a la prosa
    del banco de tareas sería extrapolar de un dominio a otro sin medir, que es justo lo que este
    repositorio no hace. Con el manifiesto como parámetro se puede medir la prosa con el mismo
    mecanismo y publicar su propia cifra.
    """
    ruta = ROOT / manifiesto
    if not ruta.is_file():
        raise SystemExit(f"falta {manifiesto}: una cifra del NCM sin manifiesto no se publica")
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    return [linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")]


def cargar_ncm() -> Modelo:
    """Carga el tokenizador y el fragmento congelado, en modo evaluación."""
    tokenizador = SubwordTokenizer.load(ROOT / "data" / "ncm-tokenizer-v2" / "subword.json")
    estado = torch.load(ROOT / "data" / MODELO, map_location="cpu", weights_only=False)
    dimension = estado["embedding.weight"].shape[1]
    config = FragmentConfig(
        d_model=dimension, n_heads=4, d_ff=dimension * 2, layer_start=0, layer_end=3
    )
    fragmento = NcmLayerFragment(config)
    fragmento.load_state_dict(
        {k.removeprefix("fragment."): v for k, v in estado.items() if k.startswith("fragment.")},
        strict=False,
    )
    fragmento.eval()
    return Modelo(
        fragmento=fragmento,
        embedding=estado["embedding.weight"],
        proyeccion=estado["head.projection.weight"],
        sesgo=estado["head.projection.bias"],
        tokenizador=tokenizador,
    )


def medir_fichero(ruta: str, modelo: Modelo) -> Resultado | None:
    """Codifica un fichero y mide las dos variantes de agrupación contra el BPE."""
    fichero = ROOT / ruta
    if not fichero.is_file():
        raise SystemExit(f"el manifiesto cita {ruta}, que no existe")
    datos = fichero.read_bytes()
    texto = datos.decode("utf-8", errors="replace")
    ids = modelo.tokenizador.encode(texto)
    if len(ids) < 3:
        return None

    x = torch.tensor([ids], dtype=torch.long)
    with torch.no_grad():
        oculto = modelo.embedding[x]
        salida = modelo.fragmento(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        filas = torch.softmax(oculto[0, :-1] @ modelo.proyeccion.T + modelo.sesgo, dim=-1)

    predichos = prediccion(filas)
    return Resultado(
        ruta=ruta,
        bytes_texto=len(datos),
        sha256=hashlib.sha256(datos).hexdigest(),
        tokens_bpe=len(ids),
        estricto=fragmentar(ids, predichos, len(ids), variante="estricto"),
        relajado=fragmentar(ids, predichos, len(ids), variante="relajado"),
    )


def _sumar(resultados: list[Resultado], variante: str) -> Fragmentacion:
    """Suma las fragmentaciones de una variante sobre todo el corpus."""
    piezas = [r.estricto if variante == "estricto" else r.relajado for r in resultados]
    return Fragmentacion(
        variante=variante,
        tokens_bpe=sum(p.tokens_bpe for p in piezas),
        grupos=sum(p.grupos for p in piezas),
        posiciones=sum(p.posiciones for p in piezas),
        grupos_de_uno=sum(p.grupos_de_uno for p in piezas),
    )


def informe(
    resultados: list[Resultado], tamano_modelo: int, manifiesto: str = MANIFIESTO
) -> dict[str, object]:
    """Construye el informe con los dos agregados y el veredicto."""
    agregados = {variante: _sumar(resultados, variante) for variante in VARIANTES}
    mejor = min(agregados.values(), key=lambda f: f.grupos)
    return {
        "manifiesto": manifiesto,
        "fragmento": MODELO,
        "tope_de_grupo": TOPE_DE_GRUPO,
        "umbral_pct": UMBRAL_PCT,
        "documentos": len(resultados),
        "tokens_bpe": mejor.tokens_bpe,
        "bytes_texto": sum(r.bytes_texto for r in resultados),
        "tamano_modelo_bytes": tamano_modelo,
        "variantes": {
            variante: {
                "grupos": f.grupos,
                "grupos_de_uno": f.grupos_de_uno,
                "longitud_media": round(f.longitud_media, 4),
                "reduccion_pct": round(f.reduccion_pct, 2),
            }
            for variante, f in agregados.items()
        },
        "mejor_variante": mejor.variante,
        "mejor_reduccion_pct": round(mejor.reduccion_pct, 2),
        "se_cumple": mejor.reduccion_pct >= UMBRAL_PCT,
        "por_documento": [
            {
                "ruta": r.ruta,
                "sha256": r.sha256,
                "bytes_texto": r.bytes_texto,
                "tokens_bpe": r.tokens_bpe,
                "estricto": r.estricto.grupos,
                "relajado": r.relajado.grupos,
            }
            for r in resultados
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Tokenizador NCM guiado por la predicción")
    parser.add_argument("--json", type=pathlib.Path, default=None)
    parser.add_argument(
        "--manifiesto",
        default=MANIFIESTO,
        help="manifiesto del corpus a medir (por omisión, el de código)",
    )
    args = parser.parse_args()
    manifiesto = str(args.manifiesto)

    modelo = cargar_ncm()
    tamano_modelo = (ROOT / "data" / MODELO).stat().st_size
    resultados: list[Resultado] = []
    for ruta in rutas_del_manifiesto(manifiesto):
        medido = medir_fichero(ruta, modelo)
        if medido is not None:
            resultados.append(medido)

    if not resultados:
        raise SystemExit("el manifiesto no produjo ninguna medición")

    datos = informe(resultados, tamano_modelo, manifiesto)

    print(f"manifiesto: {manifiesto} ({datos['documentos']} ficheros)")
    print(f"tokens BPE: {datos['tokens_bpe']}")
    print(f"modelo: {tamano_modelo} B    tope de grupo: {TOPE_DE_GRUPO}")
    for variante, cifras in datos["variantes"].items():
        print(
            f"  {variante:<9} grupos {cifras['grupos']:>6}  "
            f"reduccion {cifras['reduccion_pct']:>6.2f} %  "
            f"longitud media {cifras['longitud_media']:.2f}  "
            f"de uno {cifras['grupos_de_uno']}"
        )

    print()
    print(
        f"mejor variante: {datos['mejor_variante']} con {datos['mejor_reduccion_pct']:.2f} %"
        f" (umbral {UMBRAL_PCT:.0f} %)"
    )
    veredicto = "la hipotesis SE CUMPLE" if datos["se_cumple"] else "la hipotesis NO se cumple"
    print(f"VEREDICTO: {veredicto}")

    if args.json is not None:
        args.json.write_text(
            json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"escrito {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
