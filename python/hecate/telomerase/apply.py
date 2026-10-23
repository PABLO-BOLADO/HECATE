"""Inyección de un estado en un adaptador, y plegado del adaptador en los pesos base.

# Dos operaciones distintas

* **Inyectar** un estado copia ``A`` y ``B`` en un adaptador ya construido. Se usa al recibir la
  contribución de otro nodo.
* **Plegar** el adaptador en el sustrato calcula ``W + (alpha/rank)·B·A`` y lo deja como peso
  fijo. Ya no hay adaptador: hay un modelo con el conocimiento incorporado, que es lo que
  permite seguir creciendo sin arrastrar una lista de LoRAs.

La diferencia importa al medir: un adaptador plegado **no se puede desentrenar**, y por eso el
plegado se hace al final y no en cada ronda de fusión.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import torch

from hecate.ncm_transformer.layer_fragment import DTYPE
from hecate.telomerase.adapter import TelomeraseAdapter
from hecate.telomerase.codec import TelomeraseError
from hecate.telomerase.extract import describe_state

if TYPE_CHECKING:
    from collections.abc import Mapping

    from torch import Tensor


@dataclass(frozen=True, slots=True)
class FoldReport:
    """Resultado de plegar un adaptador en el sustrato.

    Attributes:
        layers_folded: Capas lineales modificadas.
        delta_norm: Norma global de la actualización plegada, antes de aplicarla.
    """

    layers_folded: int
    delta_norm: float


def apply_state(adapter: TelomeraseAdapter, state: Mapping[str, Tensor]) -> int:
    """Inyecta un estado en el adaptador.

    Se comprueba **todo** antes de copiar nada, para no dejar el adaptador a medio actualizar si
    el estado viene mal.

    Args:
        adapter: Adaptador destino. Se modifica in situ.
        state: Diccionario ``nombre → tensor``.

    Returns:
        Número de tensores copiados.

    Raises:
        TelomeraseError: Si falta un tensor, si el rango no coincide o si una forma no encaja.
    """
    rank = describe_state(state).rank
    if rank not in (-1, adapter.rank):
        raise TelomeraseError(f"el estado tiene rango {rank} y el adaptador {adapter.rank}")

    pending: list[tuple[Tensor, Tensor]] = []
    for name in adapter.tensor_names:
        if name not in state:
            raise TelomeraseError(f"falta el tensor {name} en el estado")
        module_name, _, tensor_name = name.rpartition(".")
        layer = adapter._wrapped.get(module_name)  # noqa: SLF001
        if layer is None:
            raise TelomeraseError(f"el adaptador no tiene la capa {module_name}")
        target = layer.lora_a if tensor_name == "lora_a" else layer.lora_b
        source = state[name]
        if tuple(source.shape) != tuple(target.shape):
            raise TelomeraseError(
                f"forma incompatible en {name}: {tuple(source.shape)} != {tuple(target.shape)}"
            )
        pending.append((target, source.to(dtype=DTYPE)))

    with torch.no_grad():
        for destination, source_tensor in pending:
            destination.copy_(source_tensor)
    return len(pending)


def fold_into_base(adapter: TelomeraseAdapter) -> FoldReport:
    """Plegado destructivo: escribe ``W + (alpha/rank)·B·A`` en los pesos base.

    Después de plegar, el adaptador **no se puede deshacer**: los tensores ``A`` y ``B`` siguen
    ahí pero ya están incorporados al peso. Se ofrece porque es lo que necesita un nodo que va a
    seguir creciendo: arrastrar ocho LoRAs encima de un sustrato cuesta memoria y latencia en
    cada ``forward``.

    Args:
        adapter: Adaptador a plegar. Se modifica in situ.

    Returns:
        Informe con las capas modificadas y la norma de lo plegado.
    """
    folded = 0
    total_norm = 0.0
    with torch.no_grad():
        for layer in adapter._wrapped.values():  # noqa: SLF001
            delta = layer.delta().to(dtype=DTYPE)
            layer.base.weight.copy_(layer.base.weight + delta)
            total_norm += float(delta.pow(2).sum())
            folded += 1
    return FoldReport(layers_folded=folded, delta_norm=total_norm**0.5)
