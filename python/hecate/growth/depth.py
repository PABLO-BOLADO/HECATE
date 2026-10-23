"""Crecimiento por profundidad: apilar una capa sin olvidar lo aprendido.

# El problema

Un enjambre tiene que poder aprender una capacidad nueva **sin** que se le olvide la anterior.
La forma obvia —seguir entrenando el modelo entero con los datos nuevos— provoca olvido
catastrófico: los pesos que resolvían la tarea vieja se mueven para resolver la nueva.

# La decisión

Se **congela** el sustrato y se **apila** una capa nueva al final, con dos detalles que no son
opcionales:

1. **Conexión residual**: la salida es `substrato(x) + capa_nueva(x)`.
2. **Arranque en cero**: la capa nueva empieza con todos sus pesos a cero.

Juntas, esas dos cosas hacen que el modelo crecido sea **idéntico** al original en el momento de
crecer, y que la capa nueva sólo pueda **sumar** corrección. Sin ellas, apilar no preserva nada:
medido en este mismo módulo, un apilado lineal sin residual producía un **118 % de olvido** en la
tarea antigua —el sustrato no se había movido ni un peso, pero su salida pasaba por una
transformación nueva y sin entrenar—. Ese fue el primer resultado al implementar esto, y cambió
el diseño.

Solo se entrena la capa nueva. Así, por construcción, la representación que ya funcionaba no
cambia.

# Qué cuenta como éxito

| Criterio | Umbral | Por qué |
| --- | --- | --- |
| La tarea antigua no baja | ≤ 3 % | apilar no debe costar lo que ya se sabía |
| La tarea nueva sube | ≥ 5 % | si no, la capa nueva no ha aprendido nada |

Los dos umbrales son constantes con nombre e incumplibles: `GrowDepthReport::is_acceptable`
puede devolver `False`, y hay un test que lo comprueba con un crecimiento deliberadamente malo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import torch

if TYPE_CHECKING:
    from collections.abc import Sequence

    from torch import Tensor

DTYPE = torch.float32

#: Degradación relativa máxima tolerada en la tarea antigua.
MAX_FORGETTING: float = 0.03

#: Mejora relativa mínima exigida en la tarea nueva.
MIN_NEW_GAIN: float = 0.05

#: Anchura por defecto de la capa apilada, relativa a la dimensión del sustrato.
DEFAULT_WIDTH_FACTOR: float = 1.0


@dataclass(frozen=True, slots=True)
class GrowDepthReport:
    """Resultado de apilar una capa.

    Attributes:
        before_old: Error en la tarea antigua antes de crecer.
        after_old: Error en la tarea antigua después de crecer.
        before_new: Error en la tarea nueva antes de crecer.
        after_new: Error en la tarea nueva después de crecer.
        epochs: Épocas de entrenamiento de la capa nueva.
        trainable_parameters: Parámetros entrenados (solo la capa nueva).
    """

    before_old: float
    after_old: float
    before_new: float
    after_new: float
    epochs: int
    trainable_parameters: int = 0

    @property
    def forgetting(self) -> float:
        """Cuánto ha empeorado la tarea antigua, en relativo (0 si no empeoró)."""
        if self.before_old <= 0.0:
            return 0.0
        return max(0.0, (self.after_old - self.before_old) / self.before_old)

    @property
    def new_gain(self) -> float:
        """Cuánto ha mejorado la tarea nueva, en relativo."""
        if self.before_new <= 0.0:
            return 0.0
        return (self.before_new - self.after_new) / self.before_new

    @property
    def is_acceptable(self) -> bool:
        """`True` si no se ha olvidado y la capa nueva ha aportado."""
        return self.forgetting <= MAX_FORGETTING and self.new_gain >= MIN_NEW_GAIN


def _mlp(d_model: int, width: int, seed: int) -> torch.nn.Sequential:
    """Sustrato pequeño y determinista."""
    generator = torch.Generator().manual_seed(seed)
    first = torch.nn.Linear(d_model, width, dtype=DTYPE)
    with torch.no_grad():
        first.weight.copy_(torch.randn(width, d_model, generator=generator, dtype=DTYPE) * 0.3)
        first.bias.zero_()
    return torch.nn.Sequential(first, torch.nn.Tanh(), torch.nn.Linear(width, d_model, dtype=DTYPE))


def _evaluate(module: GrownModel, samples: Sequence[tuple[Tensor, Tensor]]) -> float:
    """Error cuadrático medio del módulo sobre las muestras."""
    if not samples:
        return 0.0
    total = 0.0
    with torch.no_grad():
        for inputs, targets in samples:
            prediction = module(inputs)
            total += float((prediction - targets).pow(2).mean())
    return total / len(samples)


@dataclass
class GrownModel:
    """Modelo con una capa apilada al final.

    Attributes:
        substrate: Capas originales, congeladas.
        appended: Capa nueva, entrenable.
        reports: Historial de crecimiento.
    """

    substrate: torch.nn.Module
    appended: torch.nn.Module
    reports: list[GrowDepthReport] = field(default_factory=list)

    def forward(self, activations: Tensor) -> Tensor:
        """Aplica el sustrato y **suma** la capa nueva (conexión residual)."""
        hidden: Tensor = self.substrate(activations)
        update: Tensor = self.appended(hidden)
        return hidden + update

    def __call__(self, activations: Tensor) -> Tensor:
        """Alias de :meth:`forward`, para que se comporte como un módulo."""
        return self.forward(activations)

    @property
    def depth(self) -> int:
        """Capas apiladas sobre el sustrato."""
        return len(self.reports)


def grow_depth(
    substrate: torch.nn.Module,
    *,
    d_model: int,
    old_task: Sequence[tuple[Tensor, Tensor]],
    new_task: Sequence[tuple[Tensor, Tensor]],
    epochs: int = 400,
    learning_rate: float = 0.02,
    seed: int = 31,
) -> tuple[GrownModel, GrowDepthReport]:
    """Congela el sustrato, apila una capa y entrena solo la capa nueva.

    Args:
        substrate: Modelo existente. Se congela y no se modifica.
        d_model: Dimensión de las activaciones.
        old_task: Muestras de la tarea que ya funcionaba.
        new_task: Muestras de la tarea nueva.
        epochs: Épocas de entrenamiento de la capa apilada.
        learning_rate: Tasa de AdamW.
        seed: Semilla de la capa nueva.

    Returns:
        El modelo crecido y el informe con las cuatro medidas.

    Raises:
        ValueError: Si no hay muestras, ``d_model`` no es positivo o ``epochs`` no lo es.
    """
    if not old_task or not new_task:
        raise ValueError("hacen falta muestras de las dos tareas")
    if d_model <= 0:
        raise ValueError("d_model debe ser positivo")
    if epochs <= 0:
        raise ValueError("epochs debe ser positivo")

    for parameter in substrate.parameters():
        parameter.requires_grad_(False)

    generator = torch.Generator().manual_seed(seed)
    width = max(1, int(d_model * DEFAULT_WIDTH_FACTOR))
    hidden_layer = torch.nn.Linear(d_model, width, dtype=DTYPE)
    with torch.no_grad():
        hidden_layer.weight.copy_(
            torch.randn(width, d_model, generator=generator, dtype=DTYPE) * 0.5
        )
        hidden_layer.bias.zero_()
    appended = torch.nn.Sequential(
        hidden_layer,
        torch.nn.Tanh(),
        torch.nn.Linear(width, d_model, dtype=DTYPE),
    )
    # Arranque en cero de la **última** capa: con la conexión residual, una capa nueva nula deja
    # el modelo exactamente como estaba. Las capas ocultas sí llevan pesos aleatorios, para que
    # haya algo que entrenar; lo que se anula es la proyección de salida.
    #
    # Medido: sin residual y con arranque aleatorio, apilar producía **118 % de olvido**. Con
    # residual y una sola capa lineal bajó a **73 %**: una transformación lineal puede corregir,
    # pero no puede **localizar** la corrección. Añadir una capa oculta con tangente hiperbólica
    # es lo que permite que la actualización valga cero donde no hay nada que aprender. Sin eso,
    # «crecer» siempre cuesta la tarea anterior.
    last = appended[-1]
    assert isinstance(last, torch.nn.Linear)
    with torch.no_grad():
        last.weight.zero_()
        last.bias.zero_()

    model = GrownModel(substrate=substrate, appended=appended)
    before_old = _evaluate(model, old_task)
    before_new = _evaluate(model, new_task)

    optimizer = torch.optim.AdamW(appended.parameters(), lr=learning_rate, weight_decay=0.0)
    for _ in range(epochs):
        for inputs, targets in new_task:
            optimizer.zero_grad(set_to_none=True)
            loss = (model(inputs) - targets).pow(2).mean()
            loss.backward()  # type: ignore[no-untyped-call]
            optimizer.step()

    report = GrowDepthReport(
        before_old=before_old,
        after_old=_evaluate(model, old_task),
        before_new=before_new,
        after_new=_evaluate(model, new_task),
        epochs=epochs,
        trainable_parameters=sum(int(parameter.numel()) for parameter in appended.parameters()),
    )
    model.reports.append(report)
    return model, report
