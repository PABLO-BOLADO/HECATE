"""Crecimiento: apilar profundidad sin olvidar, y componer especialistas.

Los tests fijan el criterio de la fase 5: apilar una capa **no degrada** la tarea antigua más de
un 3 % y **mejora** la nueva al menos un 5 %. Y que el criterio se puede incumplir: hay un caso
construido para fallar.
"""

from __future__ import annotations

import torch

from hecate.growth import (
    MAX_FORGETTING,
    MIN_NEW_GAIN,
    compose,
    grow_depth,
    performance_weights,
)


def substrate(seed: int = 5, d_model: int = 8) -> torch.nn.Module:
    """Sustrato pequeño y determinista."""
    generator = torch.Generator().manual_seed(seed)
    layer = torch.nn.Linear(d_model, d_model, dtype=torch.float32)
    with torch.no_grad():
        layer.weight.copy_(torch.randn(d_model, d_model, generator=generator) * 0.3)
        layer.bias.zero_()
    return torch.nn.Sequential(layer, torch.nn.Tanh())


def samples(
    scale: float, offset: float, *, count: int = 16, d_model: int = 8, bump: float = 0.0
) -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Tarea sintética sobre el **mismo** dominio de entrada.

    La tarea nueva es la antigua más una corrección **localizada** en una región del espacio: es
    lo que puede aprender una capa añadida sin tocar el resto. Dos mapeos contradictorios sobre
    las mismas entradas no los resuelve ninguna arquitectura, y pedírselo a este módulo sería
    pedirle un imposible.
    """
    generator = torch.Generator().manual_seed(909)
    pairs: list[tuple[torch.Tensor, torch.Tensor]] = []
    for _ in range(count):
        inputs = torch.randn(2, d_model, generator=generator, dtype=torch.float32)
        targets = inputs * scale + offset
        if bump:
            mask = (inputs[:, :1] > 1.0).to(dtype=torch.float32)
            targets = targets + bump * mask
        pairs.append((inputs, targets))
    return pairs


# ------------------------------------------------------------------------ profundidad


def test_growing_depth_does_not_forget_the_old_task() -> None:
    old = samples(1.0, 0.0)
    new = samples(1.0, 0.0, bump=0.8)
    model, report = grow_depth(substrate(), d_model=8, old_task=old, new_task=new, epochs=600)
    assert model.depth == 1
    assert report.trainable_parameters > 0
    # La tarea nueva es la antigua más una corrección localizada: crecer no puede costar lo que
    # ya se sabía.
    assert report.forgetting <= MAX_FORGETTING, f"olvido {report.forgetting:.3f}"
    assert report.new_gain >= MIN_NEW_GAIN, f"ganancia {report.new_gain:.3f}"
    assert report.is_acceptable


def test_the_substrate_is_frozen() -> None:
    base = substrate()
    before = [parameter.detach().clone() for parameter in base.parameters()]
    grow_depth(
        base,
        d_model=8,
        old_task=samples(1.0, 0.0),
        new_task=samples(1.0, 0.0, bump=0.8),
        epochs=20,
    )
    for original, after in zip(before, base.parameters(), strict=True):
        assert torch.equal(original, after.detach()), "el sustrato no debe moverse"


def test_a_bad_growth_is_rejected() -> None:
    """Un informe que no puede fallar no informa de nada."""
    # Segunda tarea imposible con una capa recién inicializada: no da tiempo a aprender.
    _, report = grow_depth(
        substrate(),
        d_model=8,
        old_task=samples(1.0, 0.0),
        new_task=samples(1.0, 0.0, bump=3.0),
        epochs=1,
        learning_rate=1e-6,
    )
    assert not report.is_acceptable, "con una época y sin tasa no puede ser aceptable"


def test_growth_validates_its_inputs() -> None:
    base = substrate()
    for kwargs in (
        {"old_task": [], "new_task": samples(1.0, 0.0)},
        {"old_task": samples(1.0, 0.0), "new_task": []},
    ):
        try:
            grow_depth(base, d_model=8, epochs=1, **kwargs)  # type: ignore[arg-type]
        except ValueError:
            continue
        message = "se esperaba ValueError"
        raise AssertionError(message)


# ----------------------------------------------------------------------- composición


def test_performance_weights_favour_the_better_expert() -> None:
    weights = performance_weights([1.0, 4.0])
    assert weights[0] > weights[1]
    assert abs(sum(weights) - 1.0) < 1e-9


def test_the_floor_keeps_a_bad_expert_alive() -> None:
    weights = performance_weights([1.0, 1_000.0], floor=0.1)
    assert weights[1] >= 0.05, "el especialista malo no puede desaparecer"


def test_performance_weights_reject_bad_inputs() -> None:
    for errors, floor in (([], 0.05), ([1.0], 1.0), ([0.0], 0.05), ([-1.0], 0.05)):
        try:
            performance_weights(errors, floor)
        except ValueError:
            continue
        message = f"se esperaba ValueError con {errors}, {floor}"
        raise AssertionError(message)


def test_compose_reports_weights_and_errors() -> None:
    task = samples(1.0, 0.0)
    experts = [substrate(seed=1), substrate(seed=2), substrate(seed=3)]
    model, report = compose(experts, task, floor=0.1)
    assert model.specialists == 3
    assert len(report.weights) == 3
    assert abs(sum(report.weights) - 1.0) < 1e-9
    assert report.error > 0.0
    assert report.baseline == min(report.errors)


def test_compose_rejects_bad_inputs() -> None:
    for experts, task in (([], samples(1.0, 0.0)), ([substrate()], [])):
        try:
            compose(experts, task)  # type: ignore[arg-type]
        except ValueError:
            continue
        message = "se esperaba ValueError"
        raise AssertionError(message)
