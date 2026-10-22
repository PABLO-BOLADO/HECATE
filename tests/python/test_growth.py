"""Tests del crecimiento modular: composición, profundidad y fusión por utilidad."""

from __future__ import annotations

import pytest
import torch
from torch import nn

from hecate.mesh.v1 import hecate_pb2
from hecate.ncm_transformer.layer_fragment import DTYPE, FragmentConfig, NcmLayerFragment
from hecate.telomerase import (
    DEFAULT_NASH_FLOOR,
    LoraConfig,
    TelomeraseAdapter,
    TelomeraseError,
    decode_tensor,
    merge_with_nash,
    nash_weights,
)
from hecate.telomerase.growth import GrowingSubstrate, MixtureOfExperts

# --------------------------------------------------------------------------- ayuda


class ConstantLogits(nn.Module):
    """Experto de prueba: devuelve siempre los mismos logits."""

    def __init__(self, value: float, classes: int = 3) -> None:
        super().__init__()
        self.value = value
        self.classes = classes

    def forward(self, hidden: torch.Tensor) -> torch.Tensor:
        return torch.full((hidden.shape[0], self.classes), self.value, dtype=DTYPE)


class Identity(nn.Module):
    """Experto de prueba: devuelve la entrada tal cual."""

    def forward(self, hidden: torch.Tensor) -> torch.Tensor:
        return hidden


class Doubler(nn.Module):
    """Sustrato de prueba: duplica la entrada."""

    def forward(self, hidden: torch.Tensor) -> torch.Tensor:
        return hidden * 2.0


def make_fragment(layers: tuple[int, int] = (0, 1)) -> NcmLayerFragment:
    """Fragmento pequeño y determinista."""
    return NcmLayerFragment(
        FragmentConfig(
            d_model=8,
            n_heads=2,
            d_ff=16,
            layer_start=layers[0],
            layer_end=layers[1],
            seed=99,
        )
    )


def make_adapter(
    rank: int = 2, base_model: str = "ncm-base", perturb: float = 0.0
) -> TelomeraseAdapter:
    """Adaptador LoRA; `perturb` desplaza los tensores para distinguir aportaciones."""
    adapter = TelomeraseAdapter(
        make_fragment(), LoraConfig(rank=rank, alpha=4.0, seed=11), base_model=base_model
    )
    if perturb:
        with torch.no_grad():
            for parameter in adapter.parameters():
                parameter.add_(perturb)
    return adapter


def classifier_task() -> tuple[nn.Sequential, list[tuple[torch.Tensor, torch.Tensor]]]:
    """Modelo secuencial diminuto y muestras separables en dos clases."""
    generator = torch.Generator().manual_seed(5)
    torch.manual_seed(5)
    model = nn.Sequential(nn.Linear(4, 8), nn.ReLU(), nn.Linear(8, 2))
    samples: list[tuple[torch.Tensor, torch.Tensor]] = []
    for _ in range(12):
        inputs = torch.randn(6, 4, generator=generator)
        labels = (inputs[:, 0] > 0).long()
        samples.append((inputs, labels))
    return model, samples


# ------------------------------------------------------------------- composición


def test_compose_experts_averages_logits():
    """Sin sustrato ni pesos, el MoE es la media de los logits."""
    substrate = GrowingSubstrate()
    mixture = substrate.compose_experts(
        [ConstantLogits(0.0), ConstantLogits(2.0), ConstantLogits(4.0)]
    )
    output = mixture(torch.zeros(5, 8))
    assert output.shape == (5, 3)
    assert torch.allclose(output, torch.full((5, 3), 2.0, dtype=DTYPE))


def test_compose_experts_honours_explicit_weights():
    mixture = GrowingSubstrate().compose_experts(
        [ConstantLogits(0.0), ConstantLogits(4.0)], weights=[3.0, 1.0]
    )
    output = mixture(torch.zeros(2, 8))
    assert torch.allclose(output, torch.full((2, 3), 1.0, dtype=DTYPE))


def test_compose_applies_the_frozen_substrate_first():
    """El sustrato congelado se aplica antes de los expertos, no después."""
    mixture = GrowingSubstrate(substrate=Doubler()).compose_experts([Identity()])
    inputs = torch.full((2, 4), 3.0, dtype=DTYPE)
    assert torch.allclose(mixture(inputs), torch.full((2, 4), 6.0, dtype=DTYPE))


def test_compose_rejects_degenerate_inputs():
    with pytest.raises(TelomeraseError):
        GrowingSubstrate().compose_experts([])
    with pytest.raises(TelomeraseError):
        GrowingSubstrate().compose_experts([ConstantLogits(1.0)], weights=[1.0, 2.0])
    with pytest.raises(TelomeraseError):
        GrowingSubstrate().compose_experts([ConstantLogits(1.0)], weights=[0.0])
    with pytest.raises(TelomeraseError):
        GrowingSubstrate(nash_floor=0.0)


def test_compose_rejects_experts_without_a_shared_output_space():
    """Dos especialistas con salidas de distinta forma no son fusionables."""
    mixture = GrowingSubstrate().compose_experts(
        [ConstantLogits(1.0, classes=3), ConstantLogits(1.0, classes=4)]
    )
    with pytest.raises(TelomeraseError):
        mixture(torch.zeros(2, 8))


def test_mixture_reports_its_weights():
    mixture = GrowingSubstrate().compose_experts(
        [ConstantLogits(0.0), ConstantLogits(0.0)], weights=[1.0, 3.0]
    )
    assert isinstance(mixture, MixtureOfExperts)
    assert len(mixture) == 2
    assert mixture.weights[0] == pytest.approx(0.25)
    assert mixture.weights[1] == pytest.approx(0.75)


# --------------------------------------------------------------------- profundidad


def test_grow_depth_freezes_the_substrate_and_trains_only_the_new_layer():
    model, samples = classifier_task()
    substrate = GrowingSubstrate()
    new_layer = nn.Linear(2, 2)
    substrate_names = {name for name, _ in model.named_parameters()}

    report = substrate.grow_depth(model, new_layer, samples, epochs=25, learning_rate=0.05)

    assert report.trainable_parameters == sum(
        parameter.numel() for parameter in new_layer.parameters()
    )
    assert report.frozen_parameters > 0
    assert report.total_parameters == report.trainable_parameters + report.frozen_parameters
    # El sustrato no se toca: es la base del ahorro de cómputo. Sólo la capa añadida
    # conserva el gradiente.
    for name, parameter in model.named_parameters():
        if name in substrate_names:
            assert not parameter.requires_grad, f"{name} debería estar congelado"
        else:
            assert parameter.requires_grad, f"{name} es la capa nueva y debe entrenarse"
    assert report.compute_saved_ratio > 0.5
    assert report.final_loss < report.initial_loss
    assert report.epochs == 25


def test_grow_depth_reports_most_parameters_as_saved():
    """Un sustrato grande frente a una capa pequeña debe ahorrar la mayor parte."""
    model = nn.Sequential(nn.Linear(4, 64), nn.ReLU(), nn.Linear(64, 2))
    _, samples = classifier_task()
    report = GrowingSubstrate().grow_depth(model, nn.Linear(2, 2), samples, epochs=3)
    assert report.compute_saved_ratio > 0.9
    assert report.improvement >= 0.0


def test_grow_depth_requires_samples_and_trainable_parameters():
    model, samples = classifier_task()
    with pytest.raises(TelomeraseError):
        GrowingSubstrate().grow_depth(model, nn.Linear(2, 2), [])
    frozen = nn.Linear(2, 2)
    for parameter in frozen.parameters():
        parameter.requires_grad_(False)
    with pytest.raises(TelomeraseError):
        GrowingSubstrate().grow_depth(model, frozen, samples, epochs=1)


def test_grow_depth_validates_sample_shapes():
    model, _ = classifier_task()
    mismatched = [(torch.zeros(3, 4), torch.zeros(5, dtype=torch.long))]
    with pytest.raises(TelomeraseError):
        GrowingSubstrate().grow_depth(model, nn.Linear(2, 2), mismatched, epochs=1)


# ----------------------------------------------------------------------- fusión


def test_nash_weights_favour_the_better_expert():
    negotiated = nash_weights([0.2, 0.4])
    assert negotiated.weights[0] > negotiated.weights[1]
    assert sum(negotiated.weights) == pytest.approx(1.0)
    # 1/0.2 = 5 y 1/0.4 = 2.5: el reparto es 2/3 y 1/3.
    assert negotiated.weights[0] == pytest.approx(2.0 / 3.0)
    assert negotiated.utilities[0] == pytest.approx(1.0 / (0.2 + DEFAULT_NASH_FLOOR))


def test_nash_weights_are_uniform_when_the_experts_are_identical():
    negotiated = nash_weights([0.3, 0.3, 0.3])
    for weight in negotiated.weights:
        assert weight == pytest.approx(1.0 / 3.0)


def test_nash_weights_reject_bad_inputs():
    with pytest.raises(TelomeraseError):
        nash_weights([])
    with pytest.raises(TelomeraseError):
        nash_weights([0.1], floor=0.0)
    with pytest.raises(TelomeraseError):
        nash_weights([-1.0])
    with pytest.raises(TelomeraseError):
        nash_weights([float("nan")])


def test_merge_with_nash_leans_towards_the_lower_loss_adapter():
    """Un nodo con pérdida mucho menor arrastra la fusión hacia su solución."""
    good = make_adapter(perturb=1.0)
    bad = make_adapter(perturb=-1.0)
    good_payload = good.payload_message(adapter_id="bueno", node_id="a", samples=10, loss=0.05)
    bad_payload = bad.payload_message(adapter_id="malo", node_id="b", samples=10, loss=5.0)
    merged = merge_with_nash([good_payload, bad_payload])

    compared = 0
    for merged_tensor, good_tensor, bad_tensor in zip(
        merged.tensors, good_payload.tensors, bad_payload.tensors, strict=True
    ):
        merged_value = float(decode_tensor(merged_tensor).mean())
        good_value = float(decode_tensor(good_tensor).mean())
        bad_value = float(decode_tensor(bad_tensor).mean())
        midpoint = (good_value + bad_value) / 2.0
        # FedAvg (mismas muestras) daría el punto medio; Nash se queda del lado bueno.
        assert abs(merged_value - good_value) < abs(merged_value - midpoint)
        compared += 1
    assert compared > 0
    assert merged.adapter_id == "merged"
    assert merged.node_id == "swarm"
    assert merged.loss < 2.5


def test_merge_with_nash_keeps_the_layer_alignment_strict():
    adapter = make_adapter()
    payload = adapter.payload_message(adapter_id="a", node_id="a", samples=1, loss=0.2)
    trimmed = hecate_pb2.AdapterPayload(
        adapter_id="t",
        base_model=payload.base_model,
        node_id="a",
        samples=1,
        loss=0.2,
        rank=payload.rank,
        alpha=payload.alpha,
        tensors=list(payload.tensors)[:-1],
    )
    with pytest.raises(TelomeraseError):
        merge_with_nash([payload, trimmed])


def test_merge_with_nash_rejects_incompatible_adapters():
    base = make_adapter(rank=2)
    other_rank = make_adapter(rank=4)
    other_model = make_adapter(rank=2, base_model="ncm-vision")
    with pytest.raises(TelomeraseError):
        merge_with_nash(
            [
                base.payload_message(samples=1, loss=0.1),
                other_rank.payload_message(samples=1, loss=0.1),
            ]
        )
    with pytest.raises(TelomeraseError):
        merge_with_nash(
            [
                base.payload_message(samples=1, loss=0.1),
                other_model.payload_message(samples=1, loss=0.1),
            ]
        )
    with pytest.raises(TelomeraseError):
        merge_with_nash([])


def test_merge_with_nash_of_one_payload_is_identity():
    adapter = make_adapter(perturb=0.5)
    payload = adapter.payload_message(adapter_id="solo", node_id="n", samples=7, loss=0.3)
    merged = merge_with_nash([payload])
    assert len(merged.tensors) == len(payload.tensors)
    for merged_tensor, original in zip(merged.tensors, payload.tensors, strict=True):
        assert merged_tensor.name == original.name
        assert merged_tensor.data == original.data
    assert merged.samples == 7


def test_growing_substrate_exposes_the_three_operations():
    substrate = GrowingSubstrate()
    assert hasattr(substrate, "compose_experts")
    assert hasattr(substrate, "grow_depth")
    assert hasattr(substrate, "merge_with_nash")
    merged = substrate.merge_with_nash([make_adapter().payload_message(samples=1, loss=0.2)])
    assert merged.adapter_id == "merged"
