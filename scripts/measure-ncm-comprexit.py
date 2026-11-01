"""Mide si los estados ocultos sirven de contexto comprimido (idea ComprExIT).

# La hipótesis, escrita antes de medir

Un estado oculto de la NCM resume el contexto mejor que los ids crudos, así que guardar un estado
cada `k` posiciones en vez de todas las posiciones reduce el contexto en al menos 4× **sin perder
la capacidad de predecir**.

```text
bytes(estados ocultos cada k)  <  4× menos que bytes(ids)   con la misma precisión
```

# Por qué esta hipótesis empieza en desventaja, y hay que decirlo

Un id ocupa **2 bytes**. Un estado oculto de dimensión 64 en `float16` ocupa **128 bytes**. La razón
es 64, no 4. Así que ComprExIT **no puede ganar guardando estados**: para ser más pequeño que los
ids tiene que conservar como mucho **1 de cada 64** posiciones. La pregunta no es «¿comprime?» sino
«¿qué queda cuando se queda con 1 de cada 64?».

Eso es lo que se mide: se corta la precisión del modelo según la fracción de contexto que se
conserva. Si al llegar a 1/64 la precisión ya es la del unigrama, el contexto comprimido no lleva
información y la hipótesis está falsada por aritmética, no por opinión.

# La vara

La precisión top-1 del modelo con **todo** el contexto, medida en el ticket 6 sobre el mismo
fragmento: 37,1 %. Y el suelo: la precisión del unigrama más frecuente, que es lo que se obtiene sin
contexto ninguno.

Uso:
    python scripts/measure-ncm-comprexit.py
    python scripts/measure-ncm-comprexit.py --json examples/ncm-comprexit.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "python"))

import torch

from hecate.ncm_entropy.residual import prediccion
from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELO = "ncm-transformer-v1-d64.pt"
MANIFIESTO = "examples/ncm-test-manifest.txt"

#: Bytes de un id de subpalabra en la representacion de referencia.
BYTES_POR_ID = 2

#: Bytes de un estado oculto en `float16`: dos por cada dimension.
BYTES_POR_ESTADO_FP16 = 2

#: Fracciones de contexto que se conservan. Llega hasta 256 porque el corte que la hipotesis
#: necesita esta mas alla de 64: la cuenta se hace, no se supone.
FRACCIONES = (1, 2, 4, 8, 16, 32, 64, 128, 256)

#: Reduccion que la hipotesis exige, en veces.
REDUCCION_EXIGIDA = 4.0


@dataclass(frozen=True)
class Modelo:
    """El modelo y sus piezas, agrupados para no pasar seis posicionales."""

    fragmento: NcmLayerFragment
    embedding: torch.Tensor
    proyeccion: torch.Tensor
    sesgo: torch.Tensor
    tokenizador: SubwordTokenizer


@dataclass(frozen=True)
class Corte:
    """Precision top-1 conservando una fraccion del contexto."""

    fraccion: int
    aciertos: int
    posiciones: int

    @property
    def precision_pct(self) -> float:
        """Porcentaje de aciertos sobre las posiciones evaluadas."""
        if self.posiciones == 0:
            return 0.0
        return 100.0 * self.aciertos / self.posiciones


def rutas_del_manifiesto() -> list[str]:
    """Las rutas del manifiesto de prosa congelado."""
    ruta = ROOT / MANIFIESTO
    if not ruta.is_file():
        raise SystemExit(f"falta {MANIFIESTO}: una cifra del NCM sin manifiesto no se publica")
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


def mediciones_de(datos: bytes, modelo: Modelo) -> list[int] | None:
    """Devuelve los ids de un documento si tiene suficiente longitud para medirlo."""
    ids = modelo.tokenizador.encode(datos.decode("utf-8", errors="replace"))
    if len(ids) < 128:
        return None
    return ids


def cortar(ids: list[int], fraccion: int, modelo: Modelo, *, dimension: int) -> Corte:
    """Mide la precision top-1 del modelo cuando solo ve una de cada `fraccion` posiciones.

    # Que significa conservar una de cada `fraccion`

    Se simula el contexto comprimido de verdad: se queda con `ids[::fraccion]`, se **reejecuta el
    modelo** sobre esa secuencia y se mide si acierta la siguiente de las que quedaron. Las
    posiciones intermedias se han perdido y el modelo lo nota.

    # El error que este comentario deja cerrado

    La primera version de esta funcion evaluaba los logits de la secuencia **completa** en menos
    posiciones. Asi la precision no podia bajar nunca —era el mismo modelo, la misma pasada— y la
    tabla habria publicado un 41,70 % que no medía nada. Submuestrear la evaluacion no es comprimir
    el contexto: hay que volver a ejecutar el modelo con el contexto que queda.

    El tamano se calcula con la anchura real del estado oculto, no con una constante: si el
    fragmento cambia de dimension, la cuenta cambia con él.
    """
    sub_ids = ids[::fraccion]
    if len(sub_ids) < 3:
        return Corte(fraccion=fraccion, aciertos=0, posiciones=0)
    x = torch.tensor([sub_ids], dtype=torch.long)
    with torch.no_grad():
        oculto = modelo.embedding[x]
        salida = modelo.fragmento(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        filas = torch.softmax(oculto[0, :-1] @ modelo.proyeccion.T + modelo.sesgo, dim=-1)
    predichos = prediccion(filas)
    aciertos = sum(
        1 for posicion, predicho in enumerate(predichos) if predicho == sub_ids[posicion + 1]
    )
    return Corte(fraccion=fraccion, aciertos=aciertos, posiciones=len(predichos))


def bytes_por_posicion(dimension: int, razon: float = 1.0) -> tuple[float, float]:
    """Bytes de un id y de un estado oculto, para la cuenta de tamano."""
    return float(BYTES_POR_ID), float(dimension * BYTES_POR_ESTADO_FP16) / razon


def informe(
    cortes: dict[int, Corte],
    precision_completa: float,
    dimension: int,
    documentos: int,
) -> dict[str, object]:
    """Construye el informe con la cuenta de tamano y el veredicto."""
    id_bytes, estado_bytes = bytes_por_posicion(dimension)
    # Con cuantas posiciones conservadas el estado oculto empata en bytes con los ids.
    empate = estado_bytes / id_bytes
    tabla = []
    for fraccion, corte in sorted(cortes.items()):
        bytes_estados = corte.posiciones * estado_bytes
        bytes_ids = corte.posiciones * fraccion * id_bytes
        tabla.append(
            {
                "fraccion": fraccion,
                "posiciones_conservadas": corte.posiciones,
                "precision_pct": round(corte.precision_pct, 2),
                "bytes_estados": int(bytes_estados),
                "bytes_ids_equivalentes": int(bytes_ids),
                "reduccion_veces": round(bytes_ids / bytes_estados, 2) if bytes_estados else 0.0,
            }
        )

    # La hipotesis exige 4x de reduccion. La reduccion que da un estado oculto es
    # `fraccion / empate`, asi que 4x obliga a conservar 1 de cada `empate * 4` posiciones.
    # Dividir en vez de multiplicar aqui daba 16 y hacia parecer que el corte era barato: el corte
    # real es cuatro veces mas alla del empate, no cuatro veces antes.
    fraccion_necesaria = empate * REDUCCION_EXIGIDA
    referencia = cortes.get(round(fraccion_necesaria))
    precision_en_el_corte = referencia.precision_pct if referencia is not None else None
    reduccion_en_el_corte = (
        round(fraccion_necesaria / empate, 2) if referencia is not None else None
    )

    return {
        "manifiesto": MANIFIESTO,
        "fragmento": MODELO,
        "documentos": documentos,
        "dimension_oculta": dimension,
        "bytes_por_id": BYTES_POR_ID,
        "bytes_por_estado_fp16": int(estado_bytes),
        "posiciones_para_empatar_en_bytes": round(empate, 2),
        "fraccion_necesaria_para_4x": round(fraccion_necesaria, 2),
        "reduccion_en_el_corte": reduccion_en_el_corte,
        "precision_con_todo_el_contexto_pct": round(precision_completa, 2),
        "precision_en_el_corte_necesario_pct": (
            round(precision_en_el_corte, 2) if precision_en_el_corte is not None else None
        ),
        "se_cumple": bool(
            reduccion_en_el_corte is not None
            and reduccion_en_el_corte >= REDUCCION_EXIGIDA
            and precision_en_el_corte is not None
            and precision_en_el_corte >= 0.9 * precision_completa
        ),
        "tabla": tabla,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ComprExIT: estados ocultos como contexto")
    parser.add_argument("--json", type=pathlib.Path, default=None)
    args = parser.parse_args()

    modelo = cargar_ncm()
    dimension = modelo.embedding.shape[1]
    cortes: dict[int, Corte] = {}
    documentos = 0
    aciertos_completos = 0
    posiciones_completas = 0

    for ruta in rutas_del_manifiesto():
        fichero = ROOT / ruta
        if not fichero.is_file():
            raise SystemExit(f"el manifiesto cita {ruta}, que no existe")
        medido = mediciones_de(fichero.read_bytes(), modelo)
        if medido is None:
            continue
        ids = medido
        documentos += 1
        completo = cortar(ids, 1, modelo, dimension=dimension)
        aciertos_completos += completo.aciertos
        posiciones_completas += completo.posiciones
        for fraccion in FRACCIONES:
            parcial = cortar(ids, fraccion, modelo, dimension=dimension)
            previo = cortes.get(fraccion, Corte(fraccion=fraccion, aciertos=0, posiciones=0))
            cortes[fraccion] = Corte(
                fraccion=fraccion,
                aciertos=previo.aciertos + parcial.aciertos,
                posiciones=previo.posiciones + parcial.posiciones,
            )

    if not cortes:
        raise SystemExit("el manifiesto no produjo ninguna medicion")

    precision_completa = 100.0 * aciertos_completos / posiciones_completas
    datos = informe(cortes, precision_completa, dimension, documentos)

    print(f"manifiesto: {MANIFIESTO} ({documentos} documentos)")
    print(f"dimension oculta: {dimension}    bytes por id: {BYTES_POR_ID}")
    print(f"bytes por estado fp16: {datos['bytes_por_estado_fp16']}")
    print(f"posiciones para empatar en bytes: {datos['posiciones_para_empatar_en_bytes']}")
    print(f"fraccion necesaria para reducir 4x: {datos['fraccion_necesaria_para_4x']}")
    print()
    print("  fraccion  conservadas  precision   bytes estados   bytes ids   reduccion")
    for fila in datos["tabla"]:
        print(
            f"  {fila['fraccion']:>8}  {fila['posiciones_conservadas']:>11}  "
            f"{fila['precision_pct']:>8.2f} %  {fila['bytes_estados']:>13}  "
            f"{fila['bytes_ids_equivalentes']:>9}  {fila['reduccion_veces']:>8.2f}x"
        )
    print()
    print(f"precision con todo el contexto: {datos['precision_con_todo_el_contexto_pct']:.2f} %")
    print(f"precision en el corte necesario: {datos['precision_en_el_corte_necesario_pct']} ")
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
