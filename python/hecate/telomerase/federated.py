"""Fusión federada de adaptadores (FedAvg con emparejamiento de capas).

El enjambre no centraliza datos: cada nodo entrena su adaptador con lo que tiene y cede
solo los pesos. La fusión promedia esos pesos ponderando por el número de muestras
locales, que es el criterio de **FedAvg**: un nodo con mil ejemplos influye diez veces más
que uno con cien, sin necesidad de compartir ni un dato.

El emparejamiento de capas (*federated layer matching*) es lo que permite fusionar
adaptadores entrenados por caminos distintos: se emparejan por **nombre canónico de
tensor**, no por posición. Dos nodos que entrenaron el mismo fragmento producen los
mismos nombres, así que la fusión es un producto escalar tensorial, no una alineación
heurística.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

import torch
from torch import Tensor

from hecate.mesh.v1 import hecate_pb2
from hecate.telomerase.codec import (
    TelomeraseError,
    bytes_to_payload,
    decode_tensor,
    encode_tensor,
    payload_to_bytes,
    validate_payload,
)

MERGED_ADAPTER_ID: Final[str] = "merged"
"""Identificador por defecto del adaptador resultante de una fusión."""

MERGED_NODE_ID: Final[str] = "swarm"
"""Autor del payload fusionado: el enjambre en su conjunto."""


def federated_average(tensors: Sequence[Tensor], weights: Sequence[float]) -> Tensor:
    """Promedio ponderado de tensores con la misma forma.

    Args:
        tensors: Tensores a fusionar (al menos uno).
        weights: Peso de cada tensor. Debe haber uno por tensor.

    Returns:
        Tensor fusionado de la misma forma.

    Raises:
        TelomeraseError: Si la lista está vacía, los tamaños no cuadran, las formas
            difieren, hay pesos negativos o la suma de pesos es cero.
    """
    if not tensors:
        raise TelomeraseError("no hay tensores que fusionar")
    if len(tensors) != len(weights):
        raise TelomeraseError(f"{len(tensors)} tensores y {len(weights)} pesos: no cuadran")
    shape = tensors[0].shape
    for index, tensor in enumerate(tensors):
        if tensor.shape != shape:
            raise TelomeraseError(
                f"el tensor {index} tiene forma {tuple(tensor.shape)} y se esperaba {tuple(shape)}"
            )
    total = 0.0
    for weight in weights:
        if not weight >= 0.0:
            raise TelomeraseError(f"peso negativo o no numérico: {weight}")
        total += weight
    if total <= 0.0:
        raise TelomeraseError("la suma de pesos debe ser positiva")

    accumulator = torch.zeros(shape, dtype=torch.float32, device=tensors[0].device)
    for tensor, weight in zip(tensors, weights, strict=True):
        accumulator += tensor.to(dtype=torch.float32) * (weight / total)
    return accumulator


def merge_messages(
    payloads: Sequence[hecate_pb2.AdapterPayload],
    adapter_id: str = MERGED_ADAPTER_ID,
) -> hecate_pb2.AdapterPayload:
    """Fusiona payloads ya decodificados.

    Args:
        payloads: Payloads a fusionar (al menos uno).
        adapter_id: Identificador del adaptador resultante.

    Returns:
        Payload fusionado, con ``samples`` sumado y ``loss`` ponderada.

    Raises:
        TelomeraseError: Si la lista está vacía, los modelos base o los rangos no
            coinciden, o algún payload no declara los mismos tensores.
    """
    if not payloads:
        raise TelomeraseError("no hay payloads que fusionar")
    for payload in payloads:
        validate_payload(payload)

    base_model = payloads[0].base_model
    rank = payloads[0].rank
    alpha = payloads[0].alpha
    for index, payload in enumerate(payloads):
        if payload.base_model != base_model:
            raise TelomeraseError(
                f"el payload {index} es del modelo {payload.base_model!r} "
                f"y se esperaba {base_model!r}"
            )
        if payload.rank != rank:
            raise TelomeraseError(
                f"el payload {index} tiene rango {payload.rank} y se esperaba {rank}: "
                "adaptadores de rango distinto no son fusionables"
            )
        if abs(payload.alpha - alpha) > 1e-9:
            raise TelomeraseError(
                f"el payload {index} tiene alpha {payload.alpha} y se esperaba {alpha}"
            )

    expected = list(payloads[0].tensors)
    reference = {tensor.name: tensor for tensor in expected}
    for index, payload in enumerate(payloads[1:], start=1):
        names = {tensor.name for tensor in payload.tensors}
        if names != set(reference):
            missing = sorted(set(reference) - names)
            extra = sorted(names - set(reference))
            raise TelomeraseError(
                f"el payload {index} no empareja capas: faltan {missing}, sobran {extra}"
            )

    weights = [float(payload.samples) for payload in payloads]
    if sum(weights) <= 0.0:
        # Ningún nodo declara muestras: promedio uniforme, que es la opción honesta
        # (no se puede inventar una ponderación que nadie ha justificado).
        weights = [1.0 for _ in payloads]

    tensors: list[hecate_pb2.AdapterTensor] = []
    for reference_tensor in expected:
        matching = [
            decode_tensor(
                next(tensor for tensor in payload.tensors if tensor.name == reference_tensor.name)
            )
            for payload in payloads
        ]
        merged = federated_average(matching, weights)
        tensors.append(encode_tensor(reference_tensor.name, merged))

    total_samples = sum(int(payload.samples) for payload in payloads)
    total_weight = sum(weights)
    merged_loss = (
        sum(float(payload.loss) * weight for payload, weight in zip(payloads, weights, strict=True))
        / total_weight
    )
    return hecate_pb2.AdapterPayload(
        adapter_id=adapter_id,
        base_model=base_model,
        node_id=MERGED_NODE_ID,
        samples=total_samples,
        loss=merged_loss,
        rank=rank,
        alpha=alpha,
        tensors=tensors,
    )


def merge_payloads(
    payloads: Sequence[bytes],
    adapter_id: str = MERGED_ADAPTER_ID,
) -> bytes:
    """Fusiona adaptadores serializados y devuelve el resultado serializado.

    Es la firma que usa el orquestador: recibe la carga neuronal de cada nodo autónomo
    como bytes opacos y devuelve la carga colectiva, también en bytes. Ni un solo dato
    local cruza la frontera.

    Args:
        payloads: Payloads serializados (al menos uno).
        adapter_id: Identificador del adaptador resultante.

    Returns:
        Payload fusionado serializado.

    Raises:
        TelomeraseError: Si la lista está vacía o algún payload es inválido o
            incompatible.
    """
    if not payloads:
        raise TelomeraseError("no hay payloads que fusionar")
    decoded = [bytes_to_payload(raw) for raw in payloads]
    return payload_to_bytes(merge_messages(decoded, adapter_id=adapter_id))
