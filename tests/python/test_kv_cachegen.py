"""Compresión de caché KV: tamaño medido sobre el búfer y error medido al reconstruir."""

from __future__ import annotations

import math

import pytest

from hecate.kv import CompressionError, compress, decompress, reconstruction_error


def kv_vector(length: int = 1024) -> list[float]:
    """Vector parecido a una caché: rango pequeño con picos aislados."""
    out: list[float] = []
    for index in range(length):
        baseline = math.sin(index * 0.37) * 0.5
        out.append(baseline + 0.9 if index % 97 == 0 else baseline)
    return out


def test_the_packed_size_is_measured_not_estimated() -> None:
    values = kv_vector()
    packed = compress(values)
    assert packed.original_bytes == 1024 * 4
    assert packed.encoded_bytes == sum(len(block.payload) + 4 for block in packed.blocks)
    assert packed.compression_ratio >= 3.0


def test_the_error_stays_below_one_percent() -> None:
    values = kv_vector()
    packed = compress(values)
    error = reconstruction_error(values, packed)
    assert error.relative < 0.01, f"error relativo {error.relative:.5f}"
    assert error.max_abs < 0.01


def test_a_low_range_block_uses_fewer_bits() -> None:
    """La compresión depende del contenido: los bloques suaves ocupan menos.

    Una caché real tiene valores pequeños casi en todas partes y picos aislados. El bloque del
    pico necesita los 8 bits; los demás, muchos menos.
    """
    values = [0.1 * math.sin(index) for index in range(128)]
    values[64] = 1.0
    packed = compress(values)
    widths = [block.bits for block in packed.blocks]
    assert min(widths) < 8, f"ningún bloque ahorró bits: {widths}"
    assert max(widths) == 8, f"el bloque del pico debía usar 8 bits: {widths}"
    assert packed.compression_ratio > 3.0


def test_the_round_trip_preserves_length() -> None:
    values = kv_vector(70)
    packed = compress(values, block=32)
    assert len(packed.blocks) == 3
    assert len(decompress(packed)) == 70


def test_a_constant_vector_round_trips() -> None:
    values = [0.25] * 64
    restored = decompress(compress(values))
    for value in restored:
        assert abs(value - 0.25) < 1e-2


def test_the_zero_vector_does_not_divide_by_zero() -> None:
    packed = compress([0.0] * 32)
    assert all(value == 0.0 for value in decompress(packed))
    assert packed.compression_ratio > 1.0


def test_the_bits_per_value_are_reported() -> None:
    packed = compress(kv_vector())
    assert 1.0 < packed.bits_per_value < 32.0


def test_invalid_parameters_are_rejected() -> None:
    with pytest.raises(ValueError, match="block"):
        compress([1.0], block=0)
    with pytest.raises(ValueError, match="max_bits"):
        compress([1.0], max_bits=9)


def test_an_empty_vector_is_not_an_error() -> None:
    packed = compress([])
    assert packed.encoded_bytes == 0
    assert decompress(packed) == []
    assert isinstance(reconstruction_error([], packed), CompressionError)
