"""Códec de payloads de adaptador entre tensores y mensajes Protobuf.

Un ``AdapterPayload`` es la "carga neuronal" del Pilar C: los pesos de un adaptador LoRA
que un nodo autónomo entrena con sus datos locales y cede al enjambre.

El formato es el mismo que el de las activaciones: ``float32`` little-endian en orden de
filas, sin cabecera. Reutilizar el códec no es ahorro de código, es evitar una segunda
convención de extremidad que se rompería el día que alguien despliegue en una máquina
big-endian.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

import torch
from torch import Tensor

from hecate.mesh.v1 import hecate_pb2

ELEMENT_BYTES: Final[int] = 4
"""Bytes por elemento (``float32``)."""

MAX_ADAPTER_ELEMENTS: Final[int] = 64 * 1024 * 1024
"""Límite de elementos por adaptador (256 MiB), para cortar payloads corruptos."""


class TelomeraseError(ValueError):
    """Payload, configuración o fusión inválidos."""


def encode_tensor(name: str, tensor: Tensor) -> hecate_pb2.AdapterTensor:
    """Serializa un tensor al mensaje del contrato.

    Args:
        name: Nombre canónico del tensor (``blocks.0.qkv.lora_a``).
        tensor: Tensor ``float32`` de cualquier forma.

    Returns:
        Mensaje con nombre, forma y bytes ``f32`` little-endian.

    Raises:
        TelomeraseError: Si el tensor está vacío o excede el límite.
    """
    if tensor.numel() == 0:
        raise TelomeraseError(f"el tensor {name!r} está vacío")
    if tensor.numel() > MAX_ADAPTER_ELEMENTS:
        raise TelomeraseError(
            f"el tensor {name!r} tiene {tensor.numel()} elementos, supera {MAX_ADAPTER_ELEMENTS}"
        )
    contiguous = tensor.detach().to("cpu", dtype=torch.float32).contiguous()
    return hecate_pb2.AdapterTensor(
        name=name,
        shape=list(contiguous.shape),
        data=contiguous.numpy().tobytes(order="C"),
    )


def decode_tensor(message: hecate_pb2.AdapterTensor) -> Tensor:
    """Reconstruye un tensor desde el mensaje del contrato.

    Args:
        message: Tensor serializado.

    Returns:
        Tensor ``float32`` con la forma declarada.

    Raises:
        TelomeraseError: Si la forma es inválida o el tamaño no coincide.
    """
    shape = tuple(int(dimension) for dimension in message.shape)
    if not shape:
        raise TelomeraseError(f"el tensor {message.name!r} no declara forma")
    if any(dimension <= 0 for dimension in shape):
        raise TelomeraseError(
            f"el tensor {message.name!r} tiene una dimensión no positiva: {shape}"
        )
    expected = 1
    for dimension in shape:
        expected *= dimension
    if expected > MAX_ADAPTER_ELEMENTS:
        raise TelomeraseError(
            f"el tensor {message.name!r} declara {expected} elementos, "
            f"supera {MAX_ADAPTER_ELEMENTS}"
        )
    if len(message.data) != expected * ELEMENT_BYTES:
        raise TelomeraseError(
            f"el tensor {message.name!r} declara {expected} elementos "
            f"({expected * ELEMENT_BYTES} bytes) y trae {len(message.data)}"
        )
    tensor = torch.frombuffer(bytearray(message.data), dtype=torch.float32)
    return tensor.reshape(shape).clone()


def payload_to_bytes(payload: hecate_pb2.AdapterPayload) -> bytes:
    """Serializa el payload completo a bytes listos para la red o el disco."""
    raw: bytes = payload.SerializeToString()
    return raw


def bytes_to_payload(raw: bytes) -> hecate_pb2.AdapterPayload:
    """Reconstruye un payload desde bytes.

    Raises:
        TelomeraseError: Si los bytes no son un ``AdapterPayload`` válido.
    """
    payload = hecate_pb2.AdapterPayload()
    try:
        payload.ParseFromString(raw)
    except Exception as exc:
        raise TelomeraseError(f"payload ilegible: {exc}") from exc
    if not payload.tensors:
        raise TelomeraseError("el payload no contiene tensores")
    return payload


def validate_payload(payload: hecate_pb2.AdapterPayload) -> None:
    """Comprueba la coherencia interna de un payload.

    Args:
        payload: Payload a validar.

    Raises:
        TelomeraseError: Si falta el modelo base, el rango es cero, los tensores están
            vacíos o hay nombres repetidos.
    """
    if not payload.base_model:
        raise TelomeraseError("el payload no declara modelo base")
    if payload.rank == 0:
        raise TelomeraseError("el payload declara rango 0")
    if not payload.tensors:
        raise TelomeraseError("el payload no contiene tensores")
    seen: set[str] = set()
    for tensor in payload.tensors:
        if not tensor.name:
            raise TelomeraseError("hay un tensor sin nombre")
        if tensor.name in seen:
            raise TelomeraseError(f"tensor duplicado: {tensor.name}")
        seen.add(tensor.name)
        decode_tensor(tensor)


def tensor_names(payload: hecate_pb2.AdapterPayload) -> Sequence[str]:
    """Nombres de los tensores del payload, en orden de declaración."""
    return [tensor.name for tensor in payload.tensors]
