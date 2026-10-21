"""Utilidades compartidas por la suite de tests de HECATE."""

from __future__ import annotations

import socket
from collections.abc import Sequence

import pytest


def flatten(rows: Sequence[Sequence[float]]) -> list[float]:
    """Aplana una matriz de activaciones para compararla con ``pytest.approx``."""
    return [value for row in rows for value in row]


def assert_activations_close(
    actual: Sequence[Sequence[float]],
    expected: Sequence[Sequence[float]],
    *,
    rel: float = 1e-5,
    abs_tol: float = 1e-6,
) -> None:
    """Compara dos matrices de activaciones admitiendo el error de ``float32``."""
    assert len(actual) == len(expected), "número de tokens distinto"
    for index, (row_a, row_e) in enumerate(zip(actual, expected, strict=True)):
        assert len(row_a) == len(row_e), f"token {index}: dimensión distinta"
    assert flatten(actual) == pytest.approx(flatten(expected), rel=rel, abs=abs_tol)


def activations(tokens: int = 3, dim: int = 24) -> list[list[float]]:
    """Activaciones deterministas para comparar ejecuciones locales y remotas."""
    return [
        [((token + 1) * (channel + 1) % 7) / 7.0 for channel in range(dim)]
        for token in range(tokens)
    ]


def free_port() -> int:
    """Reserva un puerto TCP libre en loopback y lo devuelve."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])
