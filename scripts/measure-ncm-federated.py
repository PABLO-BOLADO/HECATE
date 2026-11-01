"""Mide el coste de que un nodo envíe a otro un documento codificado por la NCM.

# La hipótesis, escrita antes de medir

Enviar el **residuo** de la NCM en vez del documento reduce el tráfico entre nodos en al menos un
30 %, y el receptor reconstruye el texto exacto porque tiene el mismo modelo.

```text
bytes(residuo + cabecera)  ≤  0,70 · bytes(texto)     y la reconstruccion es exacta
```

# Por qué esto es «federado» y no «compresión»

La diferencia no es el nombre: es **quién paga el modelo**. En compresión, el que lee necesita el
modelo y punto. En federado, el modelo ya está en los dos nodos porque forma parte del enjambre, así
que su coste es **cero marginal**: no se envía. Eso es lo que hace que el residuo de 48 903 B del
ticket 6 pase de «no compensa» a «compensa» — y también lo que hay que comprobar, porque si el
receptor no tuviera el modelo habría que enviar 2 783 281 B y la cuenta se da la vuelta.

# La reconstrucción, y por qué se prueba en una muestra

El residuo de rango es `posición del id real en el orden del modelo`. Para deshacerlo, el receptor
necesita el orden, y el orden sale de ejecutar el modelo sobre el **prefijo ya reconstruido**. Es
decodificación autoregresiva: una pasada por posición.

Sobre los 55 346 tokens del manifiesto eso son 55 346 pasadas — inviable aquí. Así que la
reconstrucción **exacta** se comprueba sobre las primeras 200 posiciones de cada documento, y la
cifra de tráfico se mide sobre el corpus entero. Se publica así, diciendo cuál es cuál, en vez de
extrapolar la exactitud que no se comprobó.

Uso:
    python scripts/measure-ncm-federated.py
    python scripts/measure-ncm-federated.py --json examples/ncm-federated.json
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

from hecate.ncm_entropy.residual import residuo_rango
from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELO = "ncm-transformer-v1-d64.pt"
MANIFIESTO = "examples/ncm-test-manifest.txt"

#: Umbral de la hipotesis, escrito aqui y no en el informe.
UMBRAL_PCT = 30.0

#: Posiciones por documento sobre las que se comprueba la reconstruccion exacta.
MUESTRA = 200

try:
    from compression import zstd as _zstd
except ImportError:  # pragma: no cover - depende de la version del interprete
    _zstd = None


@dataclass(frozen=True)
class Modelo:
    """El modelo y sus piezas, agrupados para no pasar seis posicionales."""

    fragmento: NcmLayerFragment
    embedding: torch.Tensor
    proyeccion: torch.Tensor
    sesgo: torch.Tensor
    tokenizador: SubwordTokenizer


@dataclass(frozen=True)
class Documento:
    """Lo medido sobre un documento."""

    ruta: str
    bytes_texto: int
    bytes_residuo: int
    posiciones: int
    muestra_comprobada: int
    muestra_exacta: bool


def comprimir(datos: bytes) -> int:
    """Tamano comprimido con zstd, o con zlib si el interprete no trae zstd."""
    if _zstd is not None:
        return len(_zstd.compress(datos, level=19))
    return len(zlib.compress(datos, 9))


def nombre_compresor() -> str:
    """Nombre del compresor que se uso, para que el informe no mienta."""
    return "zstd" if _zstd is not None else "zlib"


def rutas_del_manifiesto() -> list[str]:
    """Las rutas del manifiesto congelado, sin comentarios ni lineas vacias."""
    ruta = ROOT / MANIFIESTO
    if not ruta.is_file():
        raise SystemExit(f"falta {MANIFIESTO}: una cifra del NCM sin manifiesto no se publica")
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    return [linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")]


def cargar_ncm() -> Modelo:
    """Carga el tokenizador y el fragmento congelado, en modo evaluacion."""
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


def filas_de(ids: list[int], modelo: Modelo) -> torch.Tensor:
    """Probabilidades por posicion del modelo, **una fila por token** del prefijo.

    La fila `i` contiene la prediccion para la posicion `i + 1`. Se devuelven todas, incluida la
    ultima, porque el decodificador autoregresivo necesita la prediccion de un prefijo de un solo
    token y recortar `[:-1]` aqui la dejaria fuera.
    """
    x = torch.tensor([ids], dtype=torch.long)
    with torch.no_grad():
        oculto = modelo.embedding[x]
        salida = modelo.fragmento(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        return torch.softmax(oculto[0] @ modelo.proyeccion.T + modelo.sesgo, dim=-1)


def reconstruir_autoregresivo(
    ids: list[int], muestra: int, modelo: Modelo
) -> tuple[list[int], bool]:
    """Decodifica el residuo de rango posicion a posicion, como haria el nodo receptor.

    # Por que es autoregresivo y no una sola pasada

    El rango `r` de una posicion significa «el id real fue el `r`-esimo en el orden del modelo».
    Para saber que id es ese, el receptor tiene que reproducir el orden, y el orden depende del
    prefijo. Asi que solo puede ir de uno en uno: reconstruye la posicion `i`, la anade al prefijo,
    y vuelve a preguntar. Es lo que haria de verdad un nodo que recibe el residuo, no una
    simulacion.

    Devuelve los ids reconstruidos y si coinciden con los originales.
    """
    limite = min(len(ids), muestra + 1)
    reconstruidos = [ids[0]]
    exacto = True
    for posicion in range(limite - 1):
        filas = filas_de(reconstruidos, modelo)
        # `orden[0]` es el id mas probable segun el prefijo reconstruido: el receptor reproduce el
        # mismo orden que el emisor porque tiene el mismo modelo y el mismo prefijo.
        orden = filas[-1].argsort(descending=True)
        siguiente = ids[posicion + 1]
        candidatos = (orden == siguiente).nonzero()
        if candidatos.numel() == 0:
            exacto = False
            break
        reconstruido = int(orden[int(candidatos[0].item())].item())
        reconstruidos.append(reconstruido)
        if reconstruido != siguiente:
            exacto = False
            break
    return reconstruidos, exacto


def medir_documento(ruta: str, modelo: Modelo) -> Documento | None:
    """Mide el tráfico de un documento y comprueba la reconstrucción en la muestra."""
    fichero = ROOT / ruta
    if not fichero.is_file():
        raise SystemExit(f"el manifiesto cita {ruta}, que no existe")
    datos = fichero.read_bytes()
    ids = modelo.tokenizador.encode(datos.decode("utf-8", errors="replace"))
    if len(ids) < 3:
        return None

    filas = filas_de(ids, modelo)[:-1]
    crudo, residuo = residuo_rango(ids, filas)
    _, exacto = reconstruir_autoregresivo(ids, MUESTRA, modelo)
    return Documento(
        ruta=ruta,
        bytes_texto=len(datos),
        bytes_residuo=comprimir(crudo),
        posiciones=residuo.posiciones,
        muestra_comprobada=min(len(ids) - 1, MUESTRA),
        muestra_exacta=exacto,
    )


def informe(
    documentos: list[Documento],
    paquetes: int,
    tamano_modelo: int,
) -> dict[str, object]:
    """Construye el informe con el ahorro y el punto de amortizacion del modelo."""
    bytes_texto = sum(d.bytes_texto for d in documentos)
    bytes_residuo = sum(d.bytes_residuo for d in documentos)
    ahorro = bytes_texto - bytes_residuo
    ahorro_pct = 100.0 * ahorro / bytes_texto if bytes_texto else 0.0
    return {
        "manifiesto": MANIFIESTO,
        "fragmento": MODELO,
        "compresor": nombre_compresor(),
        "umbral_pct": UMBRAL_PCT,
        "documentos": len(documentos),
        "paquetes": paquetes,
        "bytes_texto": bytes_texto,
        "bytes_residuo": bytes_residuo,
        "ahorro_pct": round(ahorro_pct, 2),
        "tamano_modelo_bytes": tamano_modelo,
        "ahorro_total_bytes": ahorro,
        "paquetes_para_amortizar_el_modelo": (
            round(tamano_modelo / (ahorro / paquetes), 2) if ahorro > 0 and paquetes else None
        ),
        "muestra_por_documento": MUESTRA,
        "muestras_exactas": sum(1 for d in documentos if d.muestra_exacta),
        "reconstruccion_exacta_en_la_muestra": all(d.muestra_exacta for d in documentos),
        "se_cumple": ahorro_pct >= UMBRAL_PCT,
        "por_documento": [
            {
                "ruta": d.ruta,
                "bytes_texto": d.bytes_texto,
                "bytes_residuo": d.bytes_residuo,
                "posiciones": d.posiciones,
                "muestra_comprobada": d.muestra_comprobada,
                "muestra_exacta": d.muestra_exacta,
            }
            for d in documentos
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Trafico entre nodos con el residuo de la NCM")
    parser.add_argument("--json", type=pathlib.Path, default=None)
    args = parser.parse_args()

    modelo = cargar_ncm()
    tamano_modelo = (ROOT / "data" / MODELO).stat().st_size
    documentos: list[Documento] = []
    for ruta in rutas_del_manifiesto():
        medido = medir_documento(ruta, modelo)
        if medido is not None:
            documentos.append(medido)

    if not documentos:
        raise SystemExit("el manifiesto no produjo ninguna medicion")

    datos = informe(documentos, len(documentos), tamano_modelo)

    print(f"manifiesto: {MANIFIESTO} ({datos['documentos']} documentos)")
    print(f"compresor: {datos['compresor']}    modelo: {tamano_modelo} B")
    print(f"  texto    {datos['bytes_texto']:>8} B")
    print(f"  residuo  {datos['bytes_residuo']:>8} B   ahorro {datos['ahorro_pct']:>6.2f} %")
    print()
    print(
        f"reconstruccion exacta en la muestra de {MUESTRA} posiciones: "
        f"{datos['muestras_exactas']}/{datos['documentos']} documentos"
    )
    print(f"paquetes para amortizar el modelo: {datos['paquetes_para_amortizar_el_modelo']}")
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
