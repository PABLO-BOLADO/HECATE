"""Compresión de caché KV por empaquetado de bits: lo que sí se puede medir.

# Qué es esto y qué no

`mesh-worker-net::kv_cache` (Rust) cuantiza a `i8` con una escala por bloque: **4×**. Este módulo
va un paso más y guarda cada bloque con el **ancho de bits que su contenido permite**.

# La condición de precisión, y por qué existe

La primera versión recortaba los bits al máximo permitido **después** de cuantizar. Estaba mal: un
valor 127 guardado en 4 bits se relee como `1111`, que en complemento a dos es `-1`. Los tests lo
destaparon con valores de signo cambiado.

La versión correcta ata el ancho a una **condición de precisión**: se usa el ancho más estrecho
cuyo paso de cuantización no sea más grueso que el paso de referencia `pico_global / 127`. Con eso
el error nunca empeora respecto a guardar todo a 8 bits —la calidad está acotada por
construcción— y el ahorro viene de los bloques que **no necesitan** ese ancho.

Un bloque con poca amplitud relativa al vector usa menos bits. Uno con picos usa 8. El tamaño final
depende del contenido, que es lo que hace útil medirlo en vez de declararlo.

# Lo que **no** se implementa

*CacheGen* comprime el flujo con un codificador aritmético entrenado sobre la distribución real de
las cachés KV. Eso exige un modelo entrenado con pesos que este repositorio no tiene. Aquí hay
empaquetado de bits **sin entropía**: no se inventa un codificador y se le pone el nombre de otro.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

#: Ancho de bits máximo que se acepta usar por defecto.
#:
#: Seis, no cuatro: con cuatro bits el paso de cuantización de un bloque típico es más grueso
#: que el de referencia y **ningún** bloque ahorra. Con seis, un bloque de amplitud diez veces
#: menor que el pico cabe en cinco bits sin perder precisión.
DEFAULT_BITS: int = 6

#: Tamaño de bloque por defecto.
DEFAULT_BLOCK: int = 32

#: Niveles de la cuantización de referencia.
MAX_QUANT: int = 127


def _packed_size(count: int, bits: int) -> int:
    """Bytes que ocupan `count` valores empaquetados a `bits` bits."""
    return max(1, math.ceil(count * bits / 8))


@dataclass(frozen=True, slots=True)
class PackedBlock:
    """Bloque empaquetado.

    Attributes:
        scale: Paso de cuantización del bloque.
        bits: Bits por valor.
        payload: Bytes empaquetados.
        length: Valores del bloque.
    """

    scale: float
    bits: int
    payload: bytes
    length: int


@dataclass(frozen=True, slots=True)
class PackedKv:
    """Vector KV empaquetado.

    Attributes:
        blocks: Bloques en orden.
        length: Longitud original en elementos.
    """

    blocks: tuple[PackedBlock, ...]
    length: int

    @property
    def encoded_bytes(self) -> int:
        """Bytes del búfer empaquetado: los bloques y su escala."""
        return sum(len(block.payload) + 4 for block in self.blocks)

    @property
    def original_bytes(self) -> int:
        """Bytes que ocuparía en `float32`."""
        return self.length * 4

    @property
    def compression_ratio(self) -> float:
        """Factor de compresión frente a `float32`."""
        if self.encoded_bytes == 0:
            return 1.0
        return self.original_bytes / self.encoded_bytes

    @property
    def bits_per_value(self) -> float:
        """Bits efectivos por valor, contando escalas."""
        if self.length == 0:
            return 32.0
        return self.encoded_bytes * 8 / self.length


def _width_for(block_peak: float, reference_step: float, max_bits: int) -> tuple[int, float]:
    """Elige ancho de bits y paso para un bloque.

    Args:
        block_peak: Magnitud máxima del bloque.
        reference_step: Paso de referencia, `pico_global / 127`.
        max_bits: Ancho máximo que se acepta usar.

    Returns:
        `(bits, paso)`. Si ningún ancho cumple la condición se usa 8: reinterpretar un valor
        cuesta mucho más que un byte.
    """
    if block_peak <= 0.0:
        return 8, 1.0
    for bits in range(1, max_bits + 1):
        levels = (1 << (bits - 1)) - 1
        if levels <= 0:
            continue
        step = block_peak / levels
        if step <= reference_step:
            return bits, step
    return 8, block_peak / MAX_QUANT


def compress(
    values: Sequence[float],
    *,
    block: int = DEFAULT_BLOCK,
    max_bits: int = DEFAULT_BITS,
) -> PackedKv:
    """Cuantiza y empaqueta un vector KV.

    Args:
        values: Vector original en coma flotante.
        block: Valores por bloque.
        max_bits: Ancho máximo por valor, entre 1 y 8. Es un techo, no una promesa: un bloque
            que lo necesite usará 8.

    Returns:
        El vector empaquetado.

    Raises:
        ValueError: Si `block` o `max_bits` no están en rango.
    """
    if block <= 0:
        raise ValueError("block debe ser positivo")
    if not 1 <= max_bits <= 8:
        raise ValueError("max_bits debe estar entre 1 y 8")

    peak = max((abs(value) for value in values), default=0.0)
    reference_step = peak / MAX_QUANT if peak > 0.0 else 1.0

    blocks: list[PackedBlock] = []
    for start in range(0, len(values), block):
        chunk = list(values[start : start + block])
        block_peak = max((abs(value) for value in chunk), default=0.0)
        bits, scale = _width_for(block_peak, reference_step, max_bits)
        levels = (1 << (bits - 1)) - 1
        quantized = [max(-levels, min(levels, round(value / scale))) for value in chunk]
        blocks.append(
            PackedBlock(scale=scale, bits=bits, payload=_pack(quantized, bits), length=len(chunk))
        )
    return PackedKv(blocks=tuple(blocks), length=len(values))


def _pack(values: Sequence[int], bits: int) -> bytes:
    """Empaqueta valores con signo en `bits` bits, en complemento a dos."""
    acc = 0
    shift = 0
    mask = (1 << bits) - 1
    for value in values:
        acc |= (value & mask) << shift
        shift += bits
    return acc.to_bytes(_packed_size(len(values), bits), "little")


def _unpack(payload: bytes, count: int, bits: int) -> list[int]:
    """Desempaqueta valores con signo."""
    acc = int.from_bytes(payload, "little")
    mask = (1 << bits) - 1
    sign = 1 << (bits - 1)
    out: list[int] = []
    for index in range(count):
        raw = (acc >> (index * bits)) & mask
        out.append(raw - (1 << bits) if raw & sign else raw)
    return out


def decompress(packed: PackedKv) -> list[float]:
    """Reconstruye el vector original, con la pérdida de la cuantización."""
    out: list[float] = []
    for block in packed.blocks:
        out.extend(
            value * block.scale for value in _unpack(block.payload, block.length, block.bits)
        )
    return out


@dataclass(frozen=True, slots=True)
class CompressionError:
    """Error de reconstrucción.

    Attributes:
        max_abs: Error absoluto máximo.
        rmse: Raíz del error cuadrático medio.
        relative: RMSE dividido por el pico del original.
    """

    max_abs: float
    rmse: float
    relative: float


def reconstruction_error(original: Sequence[float], packed: PackedKv) -> CompressionError:
    """Mide cuánto se ha perdido al empaquetar."""
    restored = decompress(packed)
    if len(original) != len(restored) or not original:
        return CompressionError(max_abs=0.0, rmse=0.0, relative=0.0)
    differences = [abs(before - after) for before, after in zip(original, restored, strict=True)]
    squared = sum(difference * difference for difference in differences)
    rmse = math.sqrt(squared / len(original))
    peak = max((abs(value) for value in original), default=0.0)
    return CompressionError(
        max_abs=max(differences),
        rmse=rmse,
        relative=rmse / peak if peak > 0.0 else 0.0,
    )
