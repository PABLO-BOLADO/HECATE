"""Crecimiento por composición: varios modelos, un solo servicio.

# Componer no es fusionar

La telomerasa **fusiona** adaptadores en un modelo. Componer es otra cosa: cada especialista
sigue siendo un módulo distinto y se combinan sus **salidas**, no sus pesos. Eso permite añadir
capacidad sin tocar nada de lo que ya funcionaba, y retirar un especialista sin reentrenar.

# Los pesos, y por qué no son media simple

Promediar salidas de especialistas que rinden de forma muy distinta da la misma voz al que acierta
y al que no. `compose` pondera por desempeño medido —mejor error, más peso— con un suelo, para que
un especialista malo no desaparezca del todo: si desaparece, no hay forma de saber si el problema
era suyo o de la composición.

El suelo es la decisión de diseño importante: sin él, un especialista que empieza mal nunca recibe
peso y nunca se recupera. Con él, sigue participando y se le puede seguir midiendo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import torch

if TYPE_CHECKING:
    from collections.abc import Sequence

    from torch import Tensor

#: Peso mínimo que recibe cualquier especialista, por malo que sea.
DEFAULT_FLOOR: float = 0.05


@dataclass(frozen=True, slots=True)
class ComposeReport:
    """Resultado de componer especialistas.

    Attributes:
        weights: Peso asignado a cada especialista, en orden.
        errors: Error medido de cada especialista.
        error: Error del conjunto compuesto.
        baseline: Error del mejor especialista por separado.
    """

    weights: tuple[float, ...]
    errors: tuple[float, ...]
    error: float
    baseline: float

    @property
    def beats_best_specialist(self) -> bool:
        """`True` si el conjunto supera al mejor especialista por separado."""
        return self.error < self.baseline


@dataclass
class ComposedModel:
    """Varios especialistas servidos como uno solo.

    Attributes:
        experts: Módulos que se combinan.
        weights: Peso de cada uno en la salida.
        reports: Historial de composición.
    """

    experts: list[torch.nn.Module]
    weights: list[float] = field(default_factory=list)
    reports: list[ComposeReport] = field(default_factory=list)

    def forward(self, activations: Tensor) -> Tensor:
        """Suma ponderada de las salidas de los especialistas."""
        if not self.experts:
            raise ValueError("no hay especialistas que componer")
        if not self.weights:
            self.weights = [1.0 / len(self.experts)] * len(self.experts)
        total: Tensor | None = None
        for expert, weight in zip(self.experts, self.weights, strict=True):
            output = expert(activations) * weight
            total = output if total is None else total + output
        assert total is not None
        return total

    def __call__(self, activations: Tensor) -> Tensor:
        """Alias de :meth:`forward`."""
        return self.forward(activations)

    @property
    def specialists(self) -> int:
        """Número de especialistas compuestos."""
        return len(self.experts)


def performance_weights(errors: Sequence[float], floor: float = DEFAULT_FLOOR) -> list[float]:
    """Pesos proporcionales a `1/error`, con un suelo y normalizados.

    Args:
        errors: Error de cada especialista; debe ser positivo.
        floor: Peso mínimo antes de normalizar.

    Returns:
        Pesos que suman 1.

    Raises:
        ValueError: Si la lista está vacía, ``floor`` no está en `[0, 1)` o algún error no
            es positivo y finito.
    """
    if not errors:
        raise ValueError("no hay errores de los que derivar pesos")
    if not 0.0 <= floor < 1.0:
        raise ValueError("floor debe estar en [0, 1)")
    for error in errors:
        if not (error > 0.0) or not math.isfinite(error):
            raise ValueError(f"error inválido: {error}")
    inverse = [1.0 / error for error in errors]
    total = sum(inverse)
    raw = [value / total for value in inverse]
    guarded = [max(weight, floor) for weight in raw]
    guard_total = sum(guarded)
    return [weight / guard_total for weight in guarded]


def compose(
    experts: Sequence[torch.nn.Module],
    task: Sequence[tuple[Tensor, Tensor]],
    *,
    floor: float = DEFAULT_FLOOR,
) -> tuple[ComposedModel, ComposeReport]:
    """Compone especialistas ponderando por su error medido en la tarea.

    Args:
        experts: Módulos a componer.
        task: Muestras de evaluación.
        floor: Peso mínimo por especialista.

    Returns:
        El modelo compuesto y el informe.

    Raises:
        ValueError: Si no hay especialistas o no hay muestras.
    """
    if not experts:
        raise ValueError("no hay especialistas que componer")
    if not task:
        raise ValueError("no hay muestras para evaluar")

    errors: list[float] = []
    for expert in experts:
        total = 0.0
        with torch.no_grad():
            for inputs, targets in task:
                total += float((expert(inputs) - targets).pow(2).mean())
        errors.append(total / len(task))

    weights = performance_weights(errors, floor)
    model = ComposedModel(experts=list(experts), weights=weights)

    with torch.no_grad():
        composed = 0.0
        for inputs, targets in task:
            composed += float((model(inputs) - targets).pow(2).mean())
        composed /= len(task)

    report = ComposeReport(
        weights=tuple(weights),
        errors=tuple(errors),
        error=composed,
        baseline=min(errors),
    )
    model.reports.append(report)
    return model, report
