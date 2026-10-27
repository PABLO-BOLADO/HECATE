"""Fusión de adaptadores con **medición de la degradación**, no con una promesa.

# Qué se fusiona

Cada nodo entrena su LoRA sobre su propia distribución y cede ``A`` y ``B``. La fusión promedia
las actualizaciones efectivas ``Δ = (alpha/rank)·B·A``, no los factores por separado.

Promediar ``A`` y ``B`` por separado **no** es equivalente y es un error tentador: el producto de
promedios no es el promedio de productos, y con dos adaptadores el resultado puede apuntar a una
dirección que ninguno de los dos tenía. Se promedia ``Δ``, que es lo que el modelo suma de
verdad, y después se rehace un LoRA equivalente.

# Lo que este módulo añade a lo que ya había

`federated.py` promedia tensores sueltos y `growth.py` fusiona con pesos de Nash. Ninguno de los
dos responde la pregunta de la fase: *«¿cuánto se ha degradado cada tarea al fusionar?»*. Eso es
:func:`merge_with_report`, y es lo que se usa para decidir si una fusión se acepta o se rechaza.

Una fusión que mejora la media y arruina una tarea no es una buena fusión; es un promedio. El
informe por tarea es lo que lo detecta.
"""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import torch

from hecate.ncm_transformer.layer_fragment import DTYPE
from hecate.telomerase.adapter import TelomeraseAdapter
from hecate.telomerase.apply import apply_state
from hecate.telomerase.codec import TelomeraseError
from hecate.telomerase.extract import extract_state

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from torch import Tensor

#: Degradación relativa que se tolera en una tarea al fusionar.
MAX_DEGRADATION: float = 0.05

#: Mejora relativa mínima que debe aportar la fusión en al menos una tarea.
MIN_IMPROVEMENT: float = 0.02


@dataclass(frozen=True, slots=True)
class TaskScore:
    """Puntuación de una tarea para un adaptador.

    Attributes:
        task: Nombre de la tarea.
        before: Error del adaptador de referencia.
        after: Error tras fusionar.
    """

    task: str
    before: float
    after: float

    @property
    def improvement(self) -> float:
        """Mejora relativa; negativa si ha empeorado."""
        if self.before <= 0.0:
            return 0.0
        return (self.before - self.after) / self.before

    @property
    def degraded(self) -> bool:
        """`True` si la tarea ha empeorado más de lo tolerado."""
        return -self.improvement > MAX_DEGRADATION


@dataclass(frozen=True, slots=True)
class MergeReport:
    """Informe de una fusión, tarea por tarea.

    Attributes:
        scores: Puntuación de cada tarea evaluada.
        weights: Pesos usados en la media.
    """

    scores: tuple[TaskScore, ...] = field(default_factory=tuple)
    weights: tuple[float, ...] = field(default_factory=tuple)

    @property
    def worst_degradation(self) -> float:
        """Peor degradación relativa observada (0 si ninguna empeoró)."""
        return max((max(0.0, -score.improvement) for score in self.scores), default=0.0)

    @property
    def best_improvement(self) -> float:
        """Mejor mejora relativa observada."""
        return max((score.improvement for score in self.scores), default=0.0)

    @property
    def is_acceptable(self) -> bool:
        """`True` si ninguna tarea se degrada y al menos una mejora lo suficiente."""
        return (
            self.worst_degradation <= MAX_DEGRADATION and self.best_improvement >= MIN_IMPROVEMENT
        )


def merge_deltas(
    states: Sequence[Mapping[str, Tensor]],
    weights: Sequence[float] | None = None,
) -> dict[str, Tensor]:
    """Fusiona varios adaptadores promediando sus actualizaciones efectivas.

    Args:
        states: Estados extraídos de cada adaptador; todos del mismo rango y forma.
        weights: Pesos de la media. Por defecto, todos iguales.

    Returns:
        Estado fusionado, con la misma estructura que los de entrada.

    Raises:
        TelomeraseError: Si la lista está vacía, los pesos no cuadran o los estados no son
            compatibles entre sí.
    """
    if not states:
        raise TelomeraseError("no hay adaptadores que fusionar")
    if weights is not None and len(weights) != len(states):
        raise TelomeraseError("el número de pesos no coincide con el de adaptadores")
    if weights is not None and any(weight < 0.0 for weight in weights):
        raise TelomeraseError("los pesos de la fusión no pueden ser negativos")

    names = sorted(states[0])
    for index, state in enumerate(states[1:], start=1):
        if sorted(state) != names:
            raise TelomeraseError(f"el adaptador {index} tiene tensores distintos")
        for name in names:
            if tuple(state[name].shape) != tuple(states[0][name].shape):
                raise TelomeraseError(
                    f"el adaptador {index} tiene {name} con forma "
                    f"{tuple(state[name].shape)} y el primero {tuple(states[0][name].shape)}"
                )

    resolved = _normalize_weights(weights, len(states))
    if any(not math.isfinite(weight) for weight in resolved):
        raise TelomeraseError("los pesos normalizados no son válidos")

    merged: dict[str, Tensor] = {}
    prefixes = sorted({name.rpartition(".")[0] for name in names})
    for prefix in prefixes:
        a_name = f"{prefix}.lora_a"
        b_name = f"{prefix}.lora_b"
        if a_name not in states[0] or b_name not in states[0]:
            raise TelomeraseError(f"la capa {prefix} no tiene A y B")
        delta: Tensor | None = None
        for state, weight in zip(states, resolved, strict=True):
            current = state[b_name].to(dtype=DTYPE) @ state[a_name].to(dtype=DTYPE)
            delta = current * weight if delta is None else delta + current * weight
        assert delta is not None
        merged[a_name], merged[b_name] = _factor(delta, states[0][a_name])
    return merged


def _normalize_weights(weights: Sequence[float] | None, count: int) -> list[float]:
    """Normaliza los pesos de la fusión, o reparte uniforme si no se pasan.

    La suma se comprueba **antes** de dividir. Antes de esta corrección, `weights=[0.0]`
    lanzaba `ZeroDivisionError` y el guardián de finitud que venía después nunca llegaba a
    ejecutarse: la comprobación existía pero no protegía nada.

    Raises:
        TelomeraseError: Si los pesos suman cero, un valor no finito o un número negativo.
    """
    if weights is None:
        return [1.0 / count] * count
    total = sum(weights)
    if not math.isfinite(total) or total <= 0.0:
        raise TelomeraseError("los pesos de la fusión deben sumar un valor positivo")
    return [weight / total for weight in weights]


def _factor(delta: Tensor, reference_a: Tensor) -> tuple[Tensor, Tensor]:
    """Descompone ``Δ`` en ``A`` y ``B`` conservando el rango original.

    Se usa la factorización de la referencia sólo para conocer la forma; el contenido se obtiene
    por SVD truncada, que es la descomposición de rango mínimo más cercana en norma de Frobenius.

    Args:
        delta: Actualización efectiva de forma ``[out, in]``.
        reference_a: Tensor ``A`` de referencia, de forma ``[rank, in]``.

    Returns:
        ``(A, B)`` tal que ``B @ A ≈ Δ``.
    """
    rank = int(reference_a.shape[0])
    u, s, vh = torch.linalg.svd(delta.to(dtype=DTYPE), full_matrices=False)
    kept = min(rank, int(s.shape[0]))
    root = torch.sqrt(s[:kept])
    a = (root.unsqueeze(1) * vh[:kept]).to(dtype=DTYPE)
    b = (u[:, :kept] * root.unsqueeze(0)).to(dtype=DTYPE)
    if kept < rank:
        pad_a = torch.zeros(rank - kept, a.shape[1], dtype=DTYPE)
        pad_b = torch.zeros(b.shape[0], rank - kept, dtype=DTYPE)
        a = torch.cat([a, pad_a], dim=0)
        b = torch.cat([b, pad_b], dim=1)
    return a, b


@contextmanager
def _zero_lora(adapter: TelomeraseAdapter) -> Iterator[None]:
    """Contexto en el que el adaptador se comporta como el modelo base.

    Poner ``B`` a cero anula la actualización (``B·A = 0``) sin tocar los pesos base. Es la
    forma de medir «antes» sin construir un fragmento nuevo: el fragmento es el mismo objeto y
    comparar dos fragmentos distintos mediría también la diferencia de inicialización.

    Args:
        adapter: Adaptador que se neutraliza temporalmente.

    Yields:
        Nada; el estado se restaura al salir aunque haya error.
    """
    saved = [
        layer.lora_b.detach().clone()
        for layer in adapter._wrapped.values()  # noqa: SLF001
    ]
    try:
        with torch.no_grad():
            for layer in adapter._wrapped.values():  # noqa: SLF001
                layer.lora_b.zero_()
        yield
    finally:
        with torch.no_grad():
            for layer, original in zip(
                adapter._wrapped.values(),  # noqa: SLF001
                saved,
                strict=True,
            ):
                layer.lora_b.copy_(original)


def merge_with_report(
    adapter: TelomeraseAdapter,
    states: Sequence[Mapping[str, Tensor]],
    tasks: Mapping[str, Sequence[tuple[Tensor, Tensor]]],
    *,
    weights: Sequence[float] | None = None,
) -> MergeReport:
    """Fusiona, evalúa cada tarea **contra el modelo base** y devuelve el informe.

    «Antes» es el adaptador neutralizado —``B = 0``, es decir el sustrato compartido sin
    conocimiento añadido— y «después» el adaptador con la fusión aplicada. Comparar contra el
    adaptador de un solo nodo mediría otra cosa: si la fusión no mejora al mejor nodo, eso no
    es una degradación, es que ese nodo ya lo hacía muy bien.

    Args:
        adapter: Adaptador destino. Su estado **se reemplaza** por el fusionado.
        states: Estados de los adaptadores que se fusionan.
        tasks: Muestras de evaluación por tarea.
        weights: Pesos de la media.

    Returns:
        Informe con la puntuación de cada tarea frente al modelo base.

    Raises:
        TelomeraseError: Si no hay tareas o la fusión no es compatible.
    """
    if not tasks:
        raise TelomeraseError("no hay tareas que evaluar")
    merged = merge_deltas(states, weights)

    with _zero_lora(adapter):
        before = {task: adapter.evaluate(samples) for task, samples in tasks.items()}
    apply_state(adapter, merged)
    after = {task: adapter.evaluate(samples) for task, samples in tasks.items()}

    scores = tuple(
        TaskScore(task=task, before=before[task], after=after[task]) for task in sorted(tasks)
    )
    resolved = tuple(1.0 / len(states) for _ in states) if weights is None else tuple(weights)
    return MergeReport(scores=scores, weights=resolved)


def extract_all(adapters: Sequence[TelomeraseAdapter]) -> list[dict[str, Tensor]]:
    """Extrae el estado de varios adaptadores de una vez."""
    return [extract_state(adapter) for adapter in adapters]
