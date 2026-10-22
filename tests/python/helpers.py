"""Utilidades compartidas por la suite de tests del plano de datos."""

from __future__ import annotations

import socket

import pytest
import torch


def assert_tensors_close(
    actual: torch.Tensor,
    expected: torch.Tensor,
    *,
    rel: float = 1e-6,
    abs_tol: float = 1e-7,
) -> None:
    """Compara dos tensores con tolerancia explícita y mensaje legible."""
    assert actual.shape == expected.shape, (
        f"formas distintas: {tuple(actual.shape)} != {tuple(expected.shape)}"
    )
    torch.testing.assert_close(actual, expected, rtol=rel, atol=abs_tol)


def free_port() -> int:
    """Reserva un puerto TCP libre en loopback y lo devuelve."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def deterministic_activations(rows: int = 3, cols: int = 24) -> torch.Tensor:
    """Activaciones deterministas: el mismo patrón que usa el benchmark en Rust."""
    grid = torch.arange(1, rows + 1, dtype=torch.float64).reshape(rows, 1)
    channels = torch.arange(1, cols + 1, dtype=torch.float64).reshape(1, cols)
    return ((grid * channels) % 7 / 7.0).to(torch.float32)


def assert_close(actual: float, expected: float, *, rel: float = 1e-6) -> None:
    """Compara dos escalares con ``pytest.approx``."""
    assert actual == pytest.approx(expected, rel=rel)
