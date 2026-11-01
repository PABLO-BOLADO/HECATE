"""Mide el modelo de entropia por categoria contra el modelo unico.

# La hipotesis, y donde esta escrita

En `python/hecate/ncm_entropy/category.py`: re-anclar la distribucion de la NCM con la frecuencia de
subpalabras de la **categoria** del documento comprime >=10 % mejor que el modelo unico. Este script
la mide o la falsa.

# El protocolo, y por que es valido

- Los **16 documentos** de `examples/ncm-test-manifest.txt`. Nada fuera del manifiesto: la cifra se
  declara con su corpus, como exige la regla de estructura congelada.
- Las frecuencias por categoria se estiman **solo con el split `train`**. `test` se codifica, no se
  cuenta.
- El codificador aritmetico, el tokenizador y el modelo son **los mismos** para todas las lambdas:
  lo unico que cambia es la distribucion. Asi la diferencia en bits/byte es la diferencia entre
  distribuciones y nada mas.
- Se publica el barrido **entero**, no el mejor valor. Elegir la lambda mirando el test seria
  publicar una cota superior disfrazada de medida.

Uso:
    python scripts/measure-ncm-entropy-category.py
    python scripts/measure-ncm-entropy-category.py --json examples/ncm-entropy-category.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

import torch

from hecate.ncm_entropy.arithmetic import (
    CodificadorDeRango,
    DescodificadorDeRango,
    TablaDeFrecuencias,
)
from hecate.ncm_entropy.category import (
    LAMBDAS,
    categoria_de,
    estimar_frecuencias,
)
from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELO = "ncm-transformer-v1-d64.pt"
MANIFIESTO = "examples/ncm-test-manifest.txt"
#: Tamaño del vocabulario del tokenizador. Se declara una vez para no repetir el literal.
VOCABULARIO = 4096


def rutas_del_manifiesto() -> list[str]:
    """Las rutas congeladas, en orden.

    Falla si el manifiesto no esta: una cifra del NCM sin corpus declarado no se publica.
    """
    ruta = ROOT / MANIFIESTO
    if not ruta.is_file():
        raise SystemExit(f"falta {MANIFIESTO}: una cifra del NCM sin manifiesto no se publica")
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    return [linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")]


def cargar_ncm() -> tuple[
    NcmLayerFragment, torch.Tensor, torch.Tensor, torch.Tensor, SubwordTokenizer
]:
    """Carga la NCM. Mismo camino que `measure-ncm-entropy.py`, para que la vara sea la misma."""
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


def probabilidades_del_modelo(
    modelo: NcmLayerFragment,
    embedding: torch.Tensor,
    proyeccion: torch.Tensor,
    sesgo: torch.Tensor,
    ids: list[int],
) -> torch.Tensor:
    """`P(token | contexto)` del modelo, una fila por posicion. Se calcula una vez por documento."""
    x = torch.tensor([ids], dtype=torch.long)
    with torch.no_grad():
        oculto = embedding[x]
        salida = modelo(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        logits = oculto @ proyeccion.T + sesgo
        return torch.softmax(logits[0, :-1], dim=-1)


def prior_de_categoria(
    frecuencias: object, categoria: str, vocabulario: int, dispositivo: torch.device
) -> torch.Tensor:
    """`P_categoria` como tensor, calculado una sola vez por categoria.

    Se precalcula y se mezcla con broadcasting en torch en vez de recorrer 4096 símbolos por cada
    token en Python: con 2600 tokens por documento y cinco lambdas, la versión en bucles hacía 850
    millones de operaciones interpretadas y la medición tardaba más que el entrenamiento.
    """
    valores = [frecuencias.probabilidad(categoria, token) for token in range(vocabulario)]
    return torch.tensor(valores, dtype=torch.float32, device=dispositivo)


def codificar(filas: list[list[float]], ids: list[int]) -> bytes:
    """Codifica con el codificador de rango y verifica el roundtrip.

    Sin roundtrip la cifra no vale: un codificador que comprime muy bien y no reconstruye es un
    compresor con pérdida, no un modelo de entropía.
    """
    codificador = CodificadorDeRango()
    tablas = [TablaDeFrecuencias.desde_probabilidades(fila) for fila in filas]
    for tabla, simbolo in zip(tablas, ids[1:], strict=True):
        codificador.codificar(tabla, simbolo)
    comprimido = codificador.terminar()

    descodificador = DescodificadorDeRango(comprimido)
    recuperados = [descodificador.descodificar(tabla) for tabla in tablas]
    if recuperados != ids[1:]:
        raise SystemExit("roundtrip fallido: el codificador no reconstruye los tokens")
    return comprimido


def main() -> int:
    parser = argparse.ArgumentParser(description="NCM como modelo de entropia por categoria")
    parser.add_argument("--json", type=pathlib.Path, default=None)
    args = parser.parse_args()

    split = json.loads((ROOT / "examples" / "ncm-corpus-split.json").read_text(encoding="utf-8"))
    train = [str(item["ruta"]) for item in split["train"]]
    test = rutas_del_manifiesto()

    modelo, embedding, proyeccion, sesgo, tokenizador = cargar_ncm()
    frecuencias = estimar_frecuencias(train, tokenizador.encode, vocabulario=VOCABULARIO)
    contexto = Modelo(
        fragmento=modelo,
        embedding=embedding,
        proyeccion=proyeccion,
        sesgo=sesgo,
        tokenizador=tokenizador,
    )

    print("=== NCM como modelo de entropia POR CATEGORIA (split test congelado) ===")
    print(f"documentos: {len(test)}   ·   lambdas: {', '.join(f'{x:.2f}' for x in LAMBDAS)}\n")
    print(
        f"{'categoria':<12} {'docs':>5} {'bytes':>8} {'masa train':>11} "
        + " ".join(f"{'l=' + format(x, '.2f'):>9}" for x in LAMBDAS)
    )

    resultado = medir(contexto, frecuencias, test)
    informe(resultado, frecuencias, len(test), args.json)
    return 0


@dataclass
class Resultado:
    """Lo que produjo la medicion. Se devuelve en vez de imprimirse para poder serializarlo."""

    bytes_entrada: int
    totales: dict[float, int]
    por_categoria: dict[str, dict[str, float]]


@dataclass(frozen=True)
class Modelo:
    """El modelo de entropia y sus piezas, para pasarlas como un solo parametro.

    Agrupadas porque viajan siempre juntas y siete parametros posicionales son una invitacion a
    intercambiar dos tensores sin que el tipo lo note.
    """

    fragmento: NcmLayerFragment
    embedding: torch.Tensor
    proyeccion: torch.Tensor
    sesgo: torch.Tensor
    tokenizador: SubwordTokenizer


def medir(
    modelo: Modelo,
    frecuencias: object,
    test: list[str],
) -> Resultado:
    """Codifica cada documento del manifiesto con cada lambda y acumula los tamanos."""
    bytes_entrada = 0
    totales: dict[float, int] = dict.fromkeys(LAMBDAS, 0)
    por_categoria: dict[str, dict[str, float]] = {}

    for ruta in test:
        fichero = ROOT / ruta
        if not fichero.is_file():
            raise SystemExit(f"el manifiesto cita {ruta}, que no existe")
        datos = fichero.read_bytes()
        ids = modelo.tokenizador.encode(datos.decode("utf-8", errors="replace"))
        if len(ids) < 2:
            continue
        filas = probabilidades_del_modelo(
            modelo.fragmento, modelo.embedding, modelo.proyeccion, modelo.sesgo, ids
        )
        categoria = categoria_de(ruta)
        bytes_entrada += len(datos)

        entrada = por_categoria.setdefault(
            categoria,
            {"docs": 0.0, "bytes": 0.0, **dict.fromkeys((str(x) for x in LAMBDAS), 0.0)},
        )
        entrada["docs"] += 1
        entrada["bytes"] += len(datos)

        prior = prior_de_categoria(frecuencias, categoria, VOCABULARIO, filas.device)
        for lam in LAMBDAS:
            # La mezcla se hace en torch con broadcasting: una matriz de `[tokens, vocabulario]`
            # contra un vector de `[vocabulario]`. `lam = 0` devuelve `filas` sin tocar, que es el
            # control del barrido.
            mezcladas = filas if lam == 0.0 else (1.0 - lam) * filas + lam * prior
            tamano = len(codificar(mezcladas.tolist(), ids))
            totales[lam] += tamano
            entrada[str(lam)] += tamano
        print(f"  {ruta:<52} {categoria:<10} {len(datos):>6} B", flush=True)

    return Resultado(bytes_entrada=bytes_entrada, totales=totales, por_categoria=por_categoria)


def informe(
    resultado: Resultado,
    frecuencias: object,
    documentos: int,
    destino: pathlib.Path | None,
) -> None:
    """Imprime el barrido entero y, si se pide, lo escribe en JSON."""
    totales = resultado.totales
    print()
    for categoria in sorted(resultado.por_categoria):
        datos = resultado.por_categoria[categoria]
        tamano_bytes = datos["bytes"]
        columnas = " ".join(f"{datos[str(lam)] * 8 / tamano_bytes:>9.3f}" for lam in LAMBDAS)
        print(
            f"{categoria:<12} {int(datos['docs']):>5} {int(tamano_bytes):>8} "
            f"{frecuencias.masa_total(categoria):>11} {columnas}"
        )

    print(f"\n{'-' * 100}")
    referencia = totales[0.0]
    print(f"{'TOTAL':<12} {documentos:>5} {resultado.bytes_entrada:>8}")
    for lam in LAMBDAS:
        bits = totales[lam] * 8 / resultado.bytes_entrada
        mejora = 100.0 * (referencia - totales[lam]) / referencia
        print(
            f"  lambda {lam:<5.2f} {totales[lam]:>9} B   {bits:>6.3f} bits/byte   "
            f"{mejora:+6.2f} % frente al modelo unico"
        )

    mejor = min(LAMBDAS, key=lambda lam: totales[lam])
    mejor_mejora = 100.0 * (referencia - totales[mejor]) / referencia
    print()
    print(f"mejor lambda del barrido: {mejor:.2f} con {mejor_mejora:+.2f} %")
    veredicto = (
        "la hipotesis se cumple (>=10 % de mejora)"
        if mejor_mejora >= 10.0
        else "la hipotesis NO se cumple: el prior por categoria no llega al 10 %"
    )
    print(f"VEREDICTO: {veredicto}")
    print("  NOTA: la mejor lambda sale de mirar el test, asi que es una COTA SUPERIOR. El barrido")
    print("  completo esta arriba para que se pueda juzgar sin el mejor valor.")

    if destino is None:
        return
    destino.write_text(
        json.dumps(
            {
                "manifiesto": MANIFIESTO,
                "modelo": MODELO,
                "lambdas": list(LAMBDAS),
                "bytes_entrada": resultado.bytes_entrada,
                "totales": {str(lam): total for lam, total in totales.items()},
                "por_categoria": resultado.por_categoria,
                "masa_train": {
                    categoria: frecuencias.masa_total(categoria)
                    for categoria in resultado.por_categoria
                },
                "mejor_lambda": mejor,
                "mejor_mejora_pct": mejor_mejora,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nescrito {destino}")


if __name__ == "__main__":
    raise SystemExit(main())
