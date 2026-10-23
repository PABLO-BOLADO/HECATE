"""Selector device-aware y carga de variantes, en el plano de datos.

Replica la política del selector en Rust (`mesh_scheduler::selector`) para que la decisión
sea verificable desde los dos lados. Si los dos planos discrepan, el test de contrato lo
detecta antes que un usuario.

# La política, en una frase

Entre las variantes que **caben** en el nodo y **cumplen** las restricciones de la tarea, se
elige la mejor según el objetivo; para el objetivo equilibrado, no se comparan todas: se
descarta primero lo que pierda más de un 5 % de precisión relativa frente a la mejor viable,
porque sin ese filtro la normalización min-max siempre corona a la variante más pequeña.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

import torch
from torch import nn

from hecate.model_zoo.catalog import ModelVariant, ModelZoo, ReferenceDevice
from hecate.model_zoo.errors import ModelZooError
from hecate.model_zoo.layers import build_variant_module
from hecate.model_zoo.profiles import NodeCapabilityProfile

if TYPE_CHECKING:
    from collections.abc import Sequence

#: Tokens por petición que se asumen si la tarea no lo especifica.
DEFAULT_TOKENS: int = 128

#: Pérdida relativa de precisión que se acepta en el objetivo equilibrado.
MAX_ACCURACY_LOSS: float = 0.05

#: Carga de host máxima para que un nodo reciba trabajo.
MAX_HOST_LOAD_FOR_ELIGIBILITY: float = 0.70


class Objective(Enum):
    """Criterio que se optimiza al elegir variante."""

    BALANCED = "balanced"
    LATENCY = "latency"
    ACCURACY = "accuracy"
    ENERGY = "energy"

    @property
    def weights(self) -> tuple[float, float, float]:
        """Pesos de precisión, latencia y energía (suman uno)."""
        return {
            Objective.BALANCED: (0.45, 0.35, 0.20),
            Objective.LATENCY: (0.20, 0.70, 0.10),
            Objective.ACCURACY: (0.80, 0.10, 0.10),
            Objective.ENERGY: (0.20, 0.15, 0.65),
        }[self]


@dataclass(frozen=True, slots=True)
class Rejection:
    """Variante descartada y su motivo."""

    variant_id: str
    reason: str

    def describe(self) -> str:
        """Explicación legible del descarte."""
        return f"{self.variant_id}: {self.reason}"


class SelectionError(ModelZooError):
    """Ninguna variante sirve la tarea en este nodo."""


@dataclass(frozen=True, slots=True)
class Selection:
    """Decisión del selector."""

    variant: ModelVariant
    task: str
    objective: Objective
    predicted_latency_ms: float
    predicted_energy_j: float
    cold_start_ms: float
    score_total: float
    considered: int
    rejected: tuple[Rejection, ...] = field(default_factory=tuple)
    node_id: str = ""

    def summary(self) -> str:
        """Resumen de una línea para logs."""
        return (
            f"{self.node_id} → {self.variant.variant_id} ({self.variant.quantization.value}) · "
            f"{self.predicted_latency_ms:.1f} ms predichos · "
            f"precisión {self.variant.expected_accuracy:.3f}"
        )


def predict_latency_ms(
    variant: ModelVariant,
    profile: NodeCapabilityProfile,
    tokens: int,
    reference: ReferenceDevice,
) -> float:
    """Predice la latencia por petición reescalando la del catálogo.

    La restricción dominante manda: ``speed = min(ratio_cómputo, ratio_memoria)`` frente al
    dispositivo de referencia. Misma fórmula que el plano de control.

    El multiplicador de aceleración tiene dos factores declarados: la **ganancia por VRAM**
    (``accelerator_speedup``), que ordena dos GPU entre sí, y la **fracción de aceleración de
    la referencia** (``acceleration_ratio``), que ordena GPU contra NPU contra CPU. Sin el
    segundo, un nodo sin acelerador se comparaba contra una referencia medida con GPU como si
    fueran la misma clase de máquina. Ver ``docs/adr/0001-acceleration-ratio.md``.
    """
    ratio = profile.accelerator_speedup * profile.acceleration_ratio
    compute_ratio = (profile.cpu_gflops * ratio) / max(reference.cpu_gflops, 1e-9)
    bandwidth_ratio = (profile.memory_bandwidth_gbps * ratio) / max(reference.bandwidth_gbps, 1e-9)
    speed = max(min(compute_ratio, bandwidth_ratio), 0.05)
    token_factor = max(tokens, 1) / DEFAULT_TOKENS
    load_factor = 1.0 + min(max(profile.current_load, 0.0), 1.0)
    return variant.reference_latency_ms / speed * token_factor * load_factor


def predict_cold_start_ms(variant: ModelVariant, profile: NodeCapabilityProfile) -> float:
    """Predice el arranque en frío: leer los pesos del disco."""
    bandwidth = (
        profile.disk_read_mbps
        if profile.disk_read_mbps > 0.0
        else profile.disk_type.cold_load_ms_per_gb * 1e9 / 1e6
    )
    return variant.resident_gb * 1000.0 / max(bandwidth, 1.0) * 1000.0


def predict_energy_j(variant: ModelVariant, tokens: int) -> float:
    """Predice la energía por petición, escalando por tokens."""
    return variant.expected_energy_j * max(tokens, 1) / DEFAULT_TOKENS


class DeviceAwareModelZoo:
    """Catálogo con selección y carga de variantes adaptadas al hardware.

    Args:
        zoo: Catálogo de variantes.
    """

    def __init__(self, zoo: ModelZoo) -> None:
        """Guarda el catálogo y prepara la caché de módulos cargados."""
        self.zoo = zoo
        self._loaded: dict[str, nn.Module] = {}

    @classmethod
    def from_path(cls, path: str) -> DeviceAwareModelZoo:
        """Construye el catálogo desde un fichero JSON.

        Raises:
            ModelZooError: Si el fichero no se puede leer o no valida.
        """
        return cls(ModelZoo.from_path(path))

    @classmethod
    def reference(cls) -> DeviceAwareModelZoo:
        """Catálogo de referencia del proyecto."""
        return cls(ModelZoo.reference())

    def select_for_node(
        self,
        profile: NodeCapabilityProfile,
        task: str,
        *,
        objective: Objective = Objective.BALANCED,
        max_latency_ms: float | None = None,
        min_accuracy: float | None = None,
        tokens: int = DEFAULT_TOKENS,
        excluded: Sequence[str] = (),
    ) -> Selection:
        """Elige la variante óptima para el nodo y la tarea.

        Args:
            profile: Perfil medido del nodo.
            task: Tarea pedida.
            objective: Criterio a optimizar.
            max_latency_ms: Presupuesto duro de latencia por petición.
            min_accuracy: Precisión mínima aceptable.
            tokens: Tokens por petición, para la predicción.
            excluded: Variantes que no deben elegirse (para degradar).

        Returns:
            La decisión con sus descartes.

        Raises:
            SelectionError: Si la tarea no existe, el nodo está saturado o ninguna variante
                cumple las restricciones.
        """
        if profile.current_load > MAX_HOST_LOAD_FOR_ELIGIBILITY:
            raise SelectionError(
                f"el nodo {profile.node_id} está demasiado cargado "
                f"({profile.current_load:.2f}) para recibir {task}"
            )
        variants = self.zoo.variants_for_task(task)
        if not variants:
            raise SelectionError(
                f"la tarea {task} no existe en el catálogo (disponibles: {list(self.zoo.tasks())})"
            )

        rejected: list[Rejection] = []
        viable: list[tuple[ModelVariant, float, float]] = []
        usable = profile.usable_memory_gb
        acceleration = profile.acceleration_ratio
        for variant in variants:
            if variant.variant_id in excluded:
                continue
            if not variant.fits(profile):
                rejected.append(
                    Rejection(
                        variant_id=variant.variant_id,
                        reason=(
                            f"no cabe: {variant.resident_gb:.2f} GB de pesos "
                            f"frente a {usable:.2f} GB disponibles"
                        ),
                    )
                )
                continue
            # El techo de cuantización se comprueba **después** de la memoria: que el modelo
            # no quepa es un hecho más básico que la clase del acelerador, y es el motivo que
            # el operador espera leer primero. Ver ``docs/adr/0001-acceleration-ratio.md``.
            if not variant.quantization.is_admissible_with(acceleration):
                rejected.append(
                    Rejection(
                        variant_id=variant.variant_id,
                        reason=(
                            f"exige aceleración: la cuantización pide "
                            f"{variant.quantization.acceleration_demand:.2f} y el nodo ofrece "
                            f"{acceleration:.2f}"
                        ),
                    )
                )
                continue
            latency = predict_latency_ms(variant, profile, tokens, self.zoo.reference_device)
            if max_latency_ms is not None and latency > max_latency_ms:
                rejected.append(
                    Rejection(
                        variant_id=variant.variant_id,
                        reason=(
                            f"excede latencia: {latency:.1f} ms predichos "
                            f"frente a {max_latency_ms:.1f} ms de presupuesto"
                        ),
                    )
                )
                continue
            if min_accuracy is not None and variant.expected_accuracy < min_accuracy:
                rejected.append(
                    Rejection(
                        variant_id=variant.variant_id,
                        reason=(
                            f"precisión insuficiente: {variant.expected_accuracy:.3f} "
                            f"frente a {min_accuracy:.3f} exigido"
                        ),
                    )
                )
                continue
            viable.append((variant, latency, predict_energy_j(variant, tokens)))

        if not viable:
            detail = (
                "; ".join(item.describe() for item in rejected)
                if rejected
                else "todas las variantes están excluidas por política"
            )
            raise SelectionError(f"ninguna variante sirve la tarea {task} en este nodo: {detail}")

        best, score = _choose(viable, objective)
        variant, latency, energy = best
        return Selection(
            variant=variant,
            task=task,
            objective=objective,
            predicted_latency_ms=latency,
            predicted_energy_j=energy,
            cold_start_ms=predict_cold_start_ms(variant, profile),
            score_total=score,
            considered=len(variants),
            rejected=tuple(rejected),
            node_id=profile.node_id,
        )

    def load_variant(self, variant: ModelVariant, *, use_cache: bool = True) -> nn.Module:
        """Carga la variante con su cuantización aplicada.

        Args:
            variant: Variante a cargar.
            use_cache: Reutiliza el módulo si ya se cargó (el *lazy loading* no debe
                reconstruir el modelo en cada petición).

        Returns:
            Módulo en modo evaluación.

        Raises:
            ModelZooError: Si la variante no pertenece al catálogo. Cargar una variante que
                el zoo no conoce construía un módulo perfectamente funcional a partir de unos
                metadatos que nadie había validado: el fallo aparecía mucho más tarde, en
                forma de tensores del tamaño equivocado.
        """
        known = self.zoo.by_id(variant.variant_id)
        if known is None:
            available = ", ".join(sorted(item.variant_id for item in self.zoo.variants))
            raise ModelZooError(
                f"la variante {variant.variant_id!r} no está en el catálogo; "
                f"disponibles: {available}"
            )
        if known != variant:
            raise ModelZooError(
                f"la variante {variant.variant_id!r} no coincide con la del catálogo: se pidió "
                f"{variant.quantization.value} y el catálogo declara {known.quantization.value}"
            )
        if use_cache and variant.variant_id in self._loaded:
            return self._loaded[variant.variant_id]
        module = build_variant_module(variant)
        if use_cache:
            self._loaded[variant.variant_id] = module
        return module

    def loaded_variants(self) -> tuple[str, ...]:
        """Identificadores ya cargados en memoria."""
        return tuple(sorted(self._loaded))

    def unload_all(self) -> None:
        """Descarga todas las variantes: libera la memoria del host."""
        self._loaded.clear()


def _choose(
    viable: Sequence[tuple[ModelVariant, float, float]],
    objective: Objective,
) -> tuple[tuple[ModelVariant, float, float], float]:
    """Elige la mejor candidata según el objetivo y devuelve su puntuación."""
    best_accuracy = max(variant.expected_accuracy for variant, _, _ in viable)
    floor = best_accuracy * (1.0 - MAX_ACCURACY_LOSS)
    eligible = [
        item
        for item in viable
        if objective is not Objective.BALANCED or item[0].expected_accuracy >= floor - 1e-12
    ]

    if objective in (Objective.ACCURACY, Objective.BALANCED):
        chosen = min(
            eligible,
            key=lambda item: (
                -item[0].expected_accuracy,
                item[1],
                item[2],
                item[0].variant_id,
            ),
        )
    elif objective is Objective.LATENCY:
        chosen = min(
            eligible,
            key=lambda item: (
                item[1],
                -item[0].expected_accuracy,
                item[2],
                item[0].variant_id,
            ),
        )
    else:
        chosen = min(
            eligible,
            key=lambda item: (
                item[2],
                -item[0].expected_accuracy,
                item[1],
                item[0].variant_id,
            ),
        )
    return chosen, _score(chosen, viable, objective)


def _score(
    chosen: tuple[ModelVariant, float, float],
    viable: Sequence[tuple[ModelVariant, float, float]],
    objective: Objective,
) -> float:
    """Puntuación ponderada de la variante elegida, normalizada sobre las viables."""
    variant, latency, energy = chosen
    accuracies = [item[0].expected_accuracy for item in viable]
    latencies = [item[1] for item in viable]
    energies = [item[2] for item in viable]
    weights = objective.weights
    return (
        weights[0] * _higher(variant.expected_accuracy, accuracies)
        + weights[1] * _lower(latency, latencies)
        + weights[2] * _lower(energy, energies)
    )


def _higher(value: float, values: Sequence[float]) -> float:
    low, high = min(values), max(values)
    if abs(high - low) < 1e-12:
        return 1.0
    return min(max((value - low) / (high - low), 0.0), 1.0)


def _lower(value: float, values: Sequence[float]) -> float:
    low, high = min(values), max(values)
    if abs(high - low) < 1e-12:
        return 1.0
    return min(max(1.0 - (value - low) / (high - low), 0.0), 1.0)


def module_memory_mb(module: nn.Module) -> float:
    """Huella de un módulo en MB, contando tensores y buffers."""
    total = 0
    for tensor in list(module.parameters()) + list(module.buffers()):
        total += tensor.numel() * tensor.element_size()
    return total / 1e6


def synchronize_device() -> None:
    """Sincroniza la GPU si hay una disponible.

    Se usa tras medir tiempos, para no atribuir a la latencia del modelo el trabajo que aún
    está en cola en el dispositivo.
    """
    if torch.cuda.is_available():
        torch.cuda.synchronize()
