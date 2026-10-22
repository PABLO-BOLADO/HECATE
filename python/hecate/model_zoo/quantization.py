"""Cuantización de pesos: entera simétrica y ternaria, con empaquetado real.

Este módulo implementa la parte que hace que "cuantizar" no sea una etiqueta: los pesos se
convierten en códigos y **se empaquetan**, de modo que la huella en memoria baja de verdad.

# Esquemas

| Esquema | Bits | Escala | Códigos por byte | Error típico |
|---|---|---|---|---|
| `fp16` | 16 | ninguna | 0.5 (dos bytes por peso) | mínimo |
| `int8` | 8 | una por canal de salida | 1 | ~0.4 % del rango |
| `int4` | 4 | una por grupo de 32 pesos | 2 | ~3 % del rango |
| ternario | 2 | una por canal de salida | 4 | el mayor; el modelo compensa con entrenamiento |

# Por qué empaquetar importa

Guardar códigos `int4` en un tensor `int8` no ahorra ni un byte: sólo cambia el rango de
valores. Empaquetar dos códigos por byte es lo que convierte la promesa de compresión en
memoria ocupada, y por eso se verifica en los tests contando bytes.
"""

from __future__ import annotations

import torch
from torch import Tensor

from hecate.model_zoo.errors import ModelZooError

#: Tamaño de grupo por defecto para la cuantización `int4`.
DEFAULT_GROUP_SIZE: int = 32

#: Rango de códigos de `int4` (complemento a dos de 4 bits).
INT4_MIN: int = -8
INT4_MAX: int = 7

#: Códigos ternarios: 0 → -1, 1 → 0, 2 → +1.
TERNARY_VALUES: tuple[int, int, int] = (-1, 0, 1)


def quantize_int8(weights: Tensor) -> tuple[Tensor, Tensor]:
    """Cuantiza por canal de salida (última dimensión) con escala simétrica.

    Args:
        weights: Matriz de pesos ``[salida, entrada]``.

    Returns:
        Códigos ``int8`` y escala por canal de salida.

    Raises:
        ModelZooError: Si el tensor está vacío o no es 2-D.
    """
    if weights.dim() != 2 or weights.numel() == 0:
        raise ModelZooError("quantize_int8 necesita una matriz no vacía")
    maximum = weights.abs().amax(dim=1, keepdim=True).clamp(min=1e-8)
    scale = maximum / 127.0
    codes = torch.round(weights / scale).clamp(-127.0, 127.0).to(torch.int8)
    return codes, scale.squeeze(1)


def dequantize_int8(codes: Tensor, scale: Tensor) -> Tensor:
    """Reconstruye los pesos a partir de los códigos y la escala."""
    return codes.to(torch.float32) * scale.unsqueeze(1)


def quantize_int4(
    weights: Tensor, group_size: int = DEFAULT_GROUP_SIZE
) -> tuple[Tensor, Tensor, int]:
    """Cuantiza ``int4`` por grupos y empaqueta dos códigos por byte.

    Args:
        weights: Matriz de pesos ``[salida, entrada]``.
        group_size: Pesos que comparten escala.

    Returns:
        Bytes empaquetados (``uint8``), escalas por grupo y número de grupos por fila.

    Raises:
        ModelZooError: Si el tensor está vacío, no es 2-D o el grupo es menor que uno.
    """
    if weights.dim() != 2 or weights.numel() == 0:
        raise ModelZooError("quantize_int4 necesita una matriz no vacía")
    if group_size < 1:
        raise ModelZooError("el tamaño de grupo debe ser positivo")
    rows, columns = weights.shape
    padded = -(-columns // group_size) * group_size
    padded_weights = torch.zeros((rows, padded), dtype=torch.float32)
    padded_weights[:, :columns] = weights.to(torch.float32)
    grouped = padded_weights.reshape(rows, padded // group_size, group_size)
    maximum = grouped.abs().amax(dim=2, keepdim=True).clamp(min=1e-8)
    scale = maximum / float(INT4_MAX)
    codes = torch.round(grouped / scale).clamp(float(INT4_MIN), float(INT4_MAX)).to(torch.int8)
    codes = codes.reshape(rows, padded)
    return pack_int4(codes), scale.squeeze(2), padded // group_size


def pack_int4(codes: Tensor) -> Tensor:
    """Empaqueta dos códigos ``int4`` por byte (el primero en el nibble alto)."""
    shifted = (codes.to(torch.int16) - INT4_MIN).to(torch.uint8)
    if shifted.shape[1] % 2 != 0:
        padding = torch.zeros((shifted.shape[0], 1), dtype=torch.uint8)
        shifted = torch.cat([shifted, padding], dim=1)
    high = shifted[:, 0::2] << 4
    low = shifted[:, 1::2]
    return (high | low).contiguous()


def unpack_int4(packed: Tensor, columns: int) -> Tensor:
    """Desempaqueta los bytes en códigos ``int4`` con la forma original."""
    high = (packed >> 4).to(torch.int16)
    low = (packed & 0x0F).to(torch.int16)
    interleaved = torch.stack([high, low], dim=2).reshape(packed.shape[0], -1)
    return (interleaved[:, :columns] + INT4_MIN).to(torch.int8)


def dequantize_int4(packed: Tensor, scale: Tensor, columns: int, group_size: int) -> Tensor:
    """Reconstruye los pesos ``int4`` desempaquetando y aplicando la escala del grupo."""
    codes = unpack_int4(packed, columns).to(torch.float32)
    rows = codes.shape[0]
    padded = scale.shape[1] * group_size
    expanded = torch.zeros((rows, padded), dtype=torch.float32)
    expanded[:, : codes.shape[1]] = codes
    grouped = expanded.reshape(rows, scale.shape[1], group_size)
    rebuilt = grouped * scale.unsqueeze(2)
    return rebuilt.reshape(rows, padded)[:, :columns]


def quantize_ternary(weights: Tensor) -> tuple[Tensor, Tensor]:
    """Cuantiza a ``{-1, 0, +1}`` con umbral por canal y empaqueta cuatro por byte.

    El umbral es la media del valor absoluto del canal, que es la regla habitual en las
    redes ternarias: los pesos pequeños van a cero (y no cuestan ninguna multiplicación).

    Args:
        weights: Matriz de pesos ``[salida, entrada]``.

    Returns:
        Bytes empaquetados y escala por canal de salida.

    Raises:
        ModelZooError: Si el tensor está vacío o no es 2-D.
    """
    if weights.dim() != 2 or weights.numel() == 0:
        raise ModelZooError("quantize_ternary necesita una matriz no vacía")
    scale = weights.abs().mean(dim=1).clamp(min=1e-8)
    normalized = weights / scale.unsqueeze(1)
    codes = torch.zeros_like(normalized, dtype=torch.int8)
    codes[normalized > 0.5] = 1
    codes[normalized < -0.5] = -1
    return pack_ternary(codes), scale


def pack_ternary(codes: Tensor) -> Tensor:
    """Empaqueta cuatro códigos ternarios (2 bits) por byte."""
    mapped = (codes.to(torch.int16) + 1).to(torch.uint8)  # -1,0,1 -> 0,1,2
    rows, columns = mapped.shape
    padded = -(-columns // 4) * 4
    if padded != columns:
        padding = torch.zeros((rows, padded - columns), dtype=torch.uint8)
        mapped = torch.cat([mapped, padding], dim=1)
    groups = mapped.reshape(rows, padded // 4, 4).to(torch.int16)
    packed = (
        groups[:, :, 0] | (groups[:, :, 1] << 2) | (groups[:, :, 2] << 4) | (groups[:, :, 3] << 6)
    ).to(torch.uint8)
    return packed.contiguous()


def unpack_ternary(packed: Tensor, columns: int) -> Tensor:
    """Desempaqueta los bytes en códigos ternarios con la forma original."""
    wide = packed.to(torch.int16)
    lanes = [((wide >> shift) & 0x03) for shift in (0, 2, 4, 6)]
    interleaved = torch.stack(lanes, dim=2).reshape(packed.shape[0], -1)
    return (interleaved[:, :columns] - 1).to(torch.int8)


def dequantize_ternary(packed: Tensor, scale: Tensor, columns: int) -> Tensor:
    """Reconstruye los pesos ternarios aplicando la escala del canal."""
    codes = unpack_ternary(packed, columns).to(torch.float32)
    return codes * scale.unsqueeze(1)


def storage_bytes(codes: Tensor, scale: Tensor, extra: int = 0) -> int:
    """Bytes que ocupa un peso cuantizado: códigos, escalas y metadatos."""
    return codes.numel() * codes.element_size() + scale.numel() * scale.element_size() + extra
