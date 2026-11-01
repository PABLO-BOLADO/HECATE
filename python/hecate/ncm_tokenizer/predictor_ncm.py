"""Predictor de subpalabras con el fragmento NCM congelado.

# Qué es, y por qué vive aquí y no en un script

`TokenizadorGuiado` necesita, para cada posición, el id que la NCM cree más probable. Ese cálculo
estaba **sólo** en `scripts/measure-ncm-code-tokenizer.py`, que es un script de medición: cargarlo
desde una biblioteca obligaría a importar un fichero de `scripts/`, que no es un paquete.

Este módulo pone el modelo detrás de la firma que el tokenizador espera, para que la capacidad se
pueda usar sin copiar cuarenta líneas de carga.

# Lo que se carga, y el contrato

El fragmento congelado `data/ncm-transformer-v1-d64.pt` (3 capas, `d_model` 64) más la cabeza de
proyección al vocabulario de 4 096 subpalabras. Nada se entrena aquí: el modelo es el mismo con
el que se midieron el 2,731 bits/byte y el −40,31 %.

La firma es la del alias `Predictor`:

```text
predictor(ids) -> [len(ids) - 1 ids]
```

La predicción de la posición `i` mira `ids[:i]`. **Un desfase de uno aquí no da error**, da una
reducción falsa: todos los aciertos se desplazan y el número sale distinto sin que nada avise. Por
eso hay un test que compara este predictor con el `prediccion()` de `residual.py` sobre los mismos
logits.
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import torch

    from hecate.ncm_transformer.layer_fragment import NcmLayerFragment

RAIZ = pathlib.Path(__file__).resolve().parents[3]
"""Raíz del repositorio, deducida de la posición de este fichero."""

MODELO = "ncm-transformer-v1-d64.pt"
"""Fragmento congelado que se carga. Sin ruta: vive en `data/`."""


@dataclass(frozen=True, slots=True)
class FragmentoCargado:
    """El fragmento y las piezas de la cabeza, agrupados para no pasarlos por separado.

    Attributes:
        fragmento: Las tres capas en modo evaluación.
        embedding: Matriz `[vocab, d_model]`.
        proyeccion: Matriz `[vocab, d_model]` de la cabeza.
        sesgo: Vector `[vocab]` de la cabeza.
    """

    fragmento: NcmLayerFragment
    embedding: torch.Tensor
    proyeccion: torch.Tensor
    sesgo: torch.Tensor


def cargar_fragmento(ruta: pathlib.Path | None = None) -> FragmentoCargado:
    """Carga el fragmento congelado desde disco.

    Args:
        ruta: Fichero `.pt`. Por omisión, `data/ncm-transformer-v1-d64.pt` de la raíz del repo.

    Returns:
        El fragmento y la cabeza, listos para predecir.

    Raises:
        FileNotFoundError: Si el fichero no está. Se propaga en vez de degradar: un predictor que
            devuelve ceros en silencio produciría una reducción del 0 % que parecería un mal modelo.
    """
    import torch  # noqa: PLC0415 - se importa aquí para que el módulo se pueda importar sin torch

    from hecate.ncm_transformer.layer_fragment import (  # noqa: PLC0415
        FragmentConfig,
        NcmLayerFragment,
    )

    fichero = ruta or (RAIZ / "data" / MODELO)
    estado = torch.load(fichero, map_location="cpu", weights_only=False)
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
    return FragmentoCargado(
        fragmento=fragmento,
        embedding=estado["embedding.weight"],
        proyeccion=estado["head.projection.weight"],
        sesgo=estado["head.projection.bias"],
    )


class PredictorNcm:
    """Predictor que usa el fragmento congelado. Implementa la firma de `Predictor`.

    Args:
        cargado: El fragmento. Si se omite, se carga del disco en la construcción.

    Example:
        >>> predictor = PredictorNcm()
        >>> len(predictor([1, 2, 3])) == 2
        True
    """

    def __init__(self, cargado: FragmentoCargado | None = None) -> None:
        self._cargado = cargado or cargar_fragmento()

    def __call__(self, ids: list[int]) -> list[int]:
        """Ids predichos para cada posición, en el desplazamiento de `residual.prediccion`.

        Args:
            ids: Secuencia de ids del BPE. Puede estar vacía.

        Returns:
            ``len(ids) - 1`` ids: el predicho para la posición ``1`` primero, y así hasta el de la
            última. Lista vacía si ``ids`` tiene menos de dos elementos.
        """
        if len(ids) < 2:
            return []
        from typing import cast  # noqa: PLC0415 - sólo hace falta para el tipado de abajo

        import torch  # noqa: PLC0415 - ver la nota de `cargar_fragmento`

        x = torch.tensor([ids], dtype=torch.long)
        with torch.no_grad():
            oculto = self._cargado.embedding[x]
            salida = self._cargado.fragmento(oculto)
            oculto = salida[0] if isinstance(salida, tuple) else salida
            logits = oculto[0, :-1] @ self._cargado.proyeccion.T + self._cargado.sesgo
        # `tolist()` devuelve `Any` para mypy porque el tipo depende del tensor en tiempo de
        # ejecución. Se anota aquí y no en una variable intermedia: el `cast` deja el único punto
        # donde el tipado estático deja de poder seguir la pista, y no hay ninguno más.
        return cast("list[int]", logits.argmax(dim=-1).tolist())
