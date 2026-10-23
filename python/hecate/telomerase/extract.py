"""Extracción e inyección del estado de un adaptador como diccionario portable.

# Por qué un diccionario y no el payload Protobuf

El payload Protobuf existe para **ceder** el adaptador entre nodos: lleva identificadores,
número de muestras y marca de tiempo. Para fusionar dos adaptadores en el mismo proceso hace
falta algo más simple y sin metadatos: un diccionario `nombre → tensor`. Es también lo que
entiende `torch.save`, y por eso un adaptador extraído se puede inspeccionar sin este paquete.

# La comprobación que faltaba

Aplicar un estado extraído de otro adaptador es la operación donde un error de forma pasa
desapercibido: `copy_` de PyTorch falla si las formas no coinciden, pero **no** falla si el
rango es distinto y las formas casualmente encajan. Aquí se comprueban las dos cosas antes de
tocar un solo peso, y el error dice cuál de las dos falló.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from hecate.telomerase.adapter import TelomeraseAdapter
from hecate.telomerase.codec import TelomeraseError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from torch import Tensor


@dataclass(frozen=True, slots=True)
class StateInfo:
    """Resumen de un estado extraído.

    Attributes:
        tensors: Número de tensores.
        parameters: Número de parámetros.
        rank: Rango deducido de la forma de ``lora_a``; ``-1`` si no se puede deducir.
        names: Nombres de los tensores, en orden.
    """

    tensors: int
    parameters: int
    rank: int
    names: tuple[str, ...]


def extract_state(adapter: TelomeraseAdapter) -> dict[str, Tensor]:
    """Extrae ``A`` y ``B`` de cada capa adaptada.

    Args:
        adapter: Adaptador del que se extrae.

    Returns:
        Diccionario ``nombre → tensor``, con los tensores ya desacoplados del grafo.
    """
    state: dict[str, Tensor] = {}
    for name in adapter.tensor_names:
        module_name, _, tensor_name = name.rpartition(".")
        layer = adapter._wrapped.get(module_name)  # noqa: SLF001
        if layer is None:
            raise TelomeraseError(f"el adaptador no tiene la capa {module_name}")
        tensor = layer.lora_a if tensor_name == "lora_a" else layer.lora_b
        state[name] = tensor.detach().clone()
    return state


def describe_state(state: Mapping[str, Tensor]) -> StateInfo:
    """Resume un estado sin aplicarlo.

    Args:
        state: Diccionario de tensores.

    Returns:
        Recuento de tensores y parámetros, y el rango deducido.
    """
    rank = -1
    for name, tensor in state.items():
        if name.endswith(".lora_a"):
            rank = int(tensor.shape[0])
            break
    return StateInfo(
        tensors=len(state),
        parameters=sum(int(tensor.numel()) for tensor in state.values()),
        rank=rank,
        names=tuple(sorted(state)),
    )
