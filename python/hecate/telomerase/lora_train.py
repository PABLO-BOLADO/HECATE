"""Entrenamiento del adaptador LoRA con una regla de parada explícita.

# Qué añade sobre `TelomeraseAdapter.fit_local`

`fit_local` hace las épocas que le pidas y devuelve el historial. Eso está bien para un
experimento y mal para un nodo: un nodo no sabe cuántas épocas necesita, y parar por número de
épocas es la forma más común de sobreajustar un adaptador que luego se fusiona con otros tres.

Aquí se entrena con **parada temprana sobre el error de validación**: se reserva una fracción de
las muestras, se mide ahí, y se conserva el mejor estado. El adaptador que se cede al enjambre es
el mejor en datos que no ha visto, no el último.

# Por qué importa para la fusión

Un adaptador sobreajustado tiene deltas grandes y ruidosos. Al promediarlos con los de otro nodo,
ese ruido se propaga a todos. La parada temprana no es una comodidad: es lo que hace que la
fusión sea posible sin degradar el modelo base.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import torch

from hecate.ncm_transformer.layer_fragment import DTYPE
from hecate.telomerase.adapter import TelomeraseAdapter
from hecate.telomerase.codec import TelomeraseError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from torch import Tensor

DEFAULT_EPOCHS: int = 60
DEFAULT_LEARNING_RATE: float = 0.05
DEFAULT_VALIDATION_SPLIT: float = 0.25
DEFAULT_PATIENCE: int = 8


@dataclass(frozen=True, slots=True)
class TrainReport:
    """Resultado de un entrenamiento.

    Attributes:
        epochs_run: Épocas ejecutadas antes de parar.
        best_epoch: Época del mejor error de validación.
        train_history: Error de entrenamiento por época.
        validation_history: Error de validación por época.
        best_validation: Mejor error de validación alcanzado.
        initial_validation: Error de validación antes de entrenar.
        stopped_early: Si se activó la parada por paciencia.
    """

    epochs_run: int
    best_epoch: int
    train_history: tuple[float, ...] = field(default_factory=tuple)
    validation_history: tuple[float, ...] = field(default_factory=tuple)
    best_validation: float = 0.0
    initial_validation: float = 0.0
    stopped_early: bool = False

    @property
    def improvement(self) -> float:
        """Mejora relativa del error de validación frente al inicial."""
        if self.initial_validation <= 0.0:
            return 0.0
        return (self.initial_validation - self.best_validation) / self.initial_validation


def split_samples(
    samples: Sequence[tuple[Tensor, Tensor]],
    fraction: float,
) -> tuple[list[tuple[Tensor, Tensor]], list[tuple[Tensor, Tensor]]]:
    """Parte las muestras en entrenamiento y validación, sin barajar.

    No se baraja a propósito: barajar introduce una dependencia del generador aleatorio global
    de PyTorch, y entonces dos ejecuciones con la misma semilla darían particiones distintas si
    algo más en el proceso consume números aleatorios. La partición determinista es lo que hace
    reproducibles las cifras del benchmark.

    Args:
        samples: Pares ``(entrada, objetivo)``.
        fraction: Fracción reservada para validación, en ``(0, 1)``.

    Returns:
        ``(entrenamiento, validación)``.

    Raises:
        TelomeraseError: Si hay menos de dos muestras o la fracción no es válida.
    """
    if len(samples) < 2:
        raise TelomeraseError("hacen falta al menos dos muestras para validar")
    if not 0.0 < fraction < 1.0:
        raise TelomeraseError("la fracción de validación debe estar en (0, 1)")
    cut = max(1, min(len(samples) - 1, round(len(samples) * fraction)))
    return list(samples[cut:]), list(samples[:cut])


def train_adapter(
    adapter: TelomeraseAdapter,
    samples: Sequence[tuple[Tensor, Tensor]],
    *,
    epochs: int = DEFAULT_EPOCHS,
    learning_rate: float = DEFAULT_LEARNING_RATE,
    validation_split: float = DEFAULT_VALIDATION_SPLIT,
    patience: int = DEFAULT_PATIENCE,
) -> TrainReport:
    """Entrena el adaptador con parada temprana y conserva el mejor estado.

    Args:
        adapter: Adaptador a entrenar. Se modifica in situ.
        samples: Pares ``(entrada, objetivo)`` del nodo.
        epochs: Máximo de épocas.
        learning_rate: Tasa de AdamW.
        validation_split: Fracción reservada para validación.
        patience: Épocas sin mejora antes de parar.

    Returns:
        Informe con el historial y la mejora alcanzada.

    Raises:
        TelomeraseError: Si no hay muestras, ``epochs`` no es positivo o ``patience`` es
            negativo.
    """
    if epochs <= 0:
        raise TelomeraseError("epochs debe ser positivo")
    if patience < 0:
        raise TelomeraseError("patience no puede ser negativo")

    train, validation = split_samples(samples, validation_split)
    optimizer = torch.optim.AdamW(adapter.parameters(), lr=learning_rate, weight_decay=0.0)
    initial_validation = adapter.evaluate(validation)
    best_validation = initial_validation
    best_state = _snapshot(adapter)
    best_epoch = 0
    train_history: list[float] = []
    validation_history: list[float] = []
    since_best = 0
    stopped_early = False

    for epoch in range(1, epochs + 1):
        epoch_loss = 0.0
        for inputs, targets in train:
            optimizer.zero_grad(set_to_none=True)
            prediction = adapter._forward_trainable(inputs)  # noqa: SLF001
            loss = (prediction - targets.to(dtype=DTYPE)).pow(2).mean()
            loss.backward()  # type: ignore[no-untyped-call]
            optimizer.step()
            epoch_loss += float(loss.detach())
        train_history.append(epoch_loss / len(train))

        current = adapter.evaluate(validation)
        validation_history.append(current)
        if current < best_validation:
            best_validation = current
            best_epoch = epoch
            best_state = _snapshot(adapter)
            since_best = 0
        else:
            since_best += 1
            if patience and since_best >= patience:
                stopped_early = True
                break

    _restore(adapter, best_state)
    return TrainReport(
        epochs_run=len(train_history),
        best_epoch=best_epoch,
        train_history=tuple(train_history),
        validation_history=tuple(validation_history),
        best_validation=best_validation,
        initial_validation=initial_validation,
        stopped_early=stopped_early,
    )


def _snapshot(adapter: TelomeraseAdapter) -> list[Tensor]:
    """Copia el estado de ``A`` y ``B`` para poder volver al mejor punto."""
    return [parameter.detach().clone() for parameter in adapter.parameters()]


def _restore(adapter: TelomeraseAdapter, state: list[Tensor]) -> None:
    """Restaura el estado guardado, en el mismo orden que :func:`_snapshot`."""
    with torch.no_grad():
        for parameter, saved in zip(adapter.parameters(), state, strict=True):
            parameter.copy_(saved)
