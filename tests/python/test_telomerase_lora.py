"""Telomerasa con LoRA: entrenamiento con parada, fusión y medición de la degradación.

Estos tests fijan el criterio de la fase 4: la fusión de dos adaptadores **no degrada** ninguna
tarea más de un 5 % y **mejora** al menos una un 2 %. Medirlo es el objetivo del módulo
`merge.py`; los tests lo comprueban sobre un fragmento real, no sobre una fórmula.
"""

from __future__ import annotations

import pytest
import torch

from hecate.ncm_transformer.layer_fragment import DTYPE, FragmentConfig, NcmLayerFragment
from hecate.telomerase import LoraConfig, TelomeraseAdapter
from hecate.telomerase.apply import apply_state, fold_into_base
from hecate.telomerase.codec import TelomeraseError
from hecate.telomerase.extract import describe_state, extract_state
from hecate.telomerase.lora_train import split_samples, train_adapter
from hecate.telomerase.merge import (
    MAX_DEGRADATION,
    MIN_IMPROVEMENT,
    merge_deltas,
    merge_with_report,
)


def make_fragment() -> NcmLayerFragment:
    """Fragmento pequeño y determinista."""
    return NcmLayerFragment(
        FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_start=0, layer_end=1, seed=1234)
    )


def make_adapter(seed: int = 7) -> TelomeraseAdapter:
    """Adaptador sobre el fragmento de referencia."""
    return TelomeraseAdapter(
        make_fragment(), LoraConfig(rank=2, alpha=4.0, seed=seed), base_model="ncm-base"
    )


def task(
    scale: float, offset: float, *, samples: int = 12
) -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Tarea local sintética: escalar y desplazar las activaciones.

    Dos escalas distintas representan dos nodos con distribuciones distintas, que es el caso que
    la telomerasa existe para resolver.
    """
    generator = torch.Generator().manual_seed(4242)
    pairs: list[tuple[torch.Tensor, torch.Tensor]] = []
    for _ in range(samples):
        inputs = torch.randn(3, 16, generator=generator, dtype=DTYPE)
        pairs.append((inputs, inputs * scale + offset))
    return pairs


def train(adapter: TelomeraseAdapter, samples: list[tuple[torch.Tensor, torch.Tensor]]) -> None:
    """Entrena el adaptador sobre una tarea."""
    train_adapter(adapter, samples, epochs=40, learning_rate=0.05, patience=6)


# --------------------------------------------------------------------- entrenamiento


def test_early_stopping_reports_a_real_improvement() -> None:
    adapter = make_adapter()
    report = train_adapter(adapter, task(2.0, 0.5), epochs=40, patience=6)
    assert report.epochs_run >= 1
    assert report.best_validation < report.initial_validation
    # El fragmento base es aleatorio y **no** está entrenado, y el LoRA tiene rango 2: lo que
    # puede corregir está acotado por esa combinación. El umbral es lo que se ha medido
    # (17,7 % con esta semilla), no una meta de marketing.
    assert report.improvement > 0.10, f"mejora insuficiente: {report.improvement:.3f}"


def test_training_restores_the_best_epoch_not_the_last() -> None:
    adapter = make_adapter()
    samples = task(2.0, 0.5)
    report = train_adapter(adapter, samples, epochs=12, patience=4)
    final = adapter.evaluate(samples)
    # El estado restaurado no puede ser peor que el mejor de validación por un margen grande:
    # el conjunto de validación es un subconjunto de las mismas muestras.
    assert final < report.initial_validation
    assert abs(final - report.best_validation) < abs(report.initial_validation)


def test_the_training_history_is_reproducible() -> None:
    first = train_adapter(make_adapter(), task(2.0, 0.5), epochs=8, patience=0)
    second = train_adapter(make_adapter(), task(2.0, 0.5), epochs=8, patience=0)
    assert first.validation_history == second.validation_history


def test_split_keeps_every_sample() -> None:
    samples = task(1.0, 0.0, samples=10)
    train, validation = split_samples(samples, 0.3)
    assert len(train) + len(validation) == len(samples)
    assert validation


def test_split_rejects_degenerate_inputs() -> None:
    with pytest.raises(TelomeraseError):
        split_samples([], 0.3)
    with pytest.raises(TelomeraseError):
        split_samples(task(1.0, 0.0, samples=4), 0.0)


# ------------------------------------------------------------------- extraer/aplicar


def test_extract_and_apply_round_trip() -> None:
    source = make_adapter()
    train(source, task(2.0, 0.5))
    state = extract_state(source)

    target = make_adapter()
    copied = apply_state(target, state)
    assert copied == len(state)

    before = target.evaluate(task(2.0, 0.5))
    retrained = source.evaluate(task(2.0, 0.5))
    assert abs(before - retrained) < 1e-6


def test_describe_state_reports_the_rank() -> None:
    state = extract_state(make_adapter())
    info = describe_state(state)
    assert info.rank == 2
    assert info.parameters > 0
    assert len(info.names) == info.tensors


def test_apply_rejects_a_state_with_a_missing_tensor() -> None:
    state = extract_state(make_adapter())
    victim = next(iter(state))
    del state[victim]
    with pytest.raises(TelomeraseError, match="falta el tensor"):
        apply_state(make_adapter(), state)


def test_apply_rejects_a_state_with_the_wrong_rank() -> None:
    wide = TelomeraseAdapter(make_fragment(), LoraConfig(rank=4, alpha=4.0, seed=7))
    narrow = make_adapter()
    with pytest.raises(TelomeraseError, match="rango"):
        apply_state(narrow, extract_state(wide))


def test_apply_does_not_half_update_on_a_bad_state() -> None:
    adapter = make_adapter()
    train(adapter, task(2.0, 0.5))
    before = adapter.evaluate(task(2.0, 0.5))
    state = extract_state(make_adapter())
    broken = dict(state)
    last = max(broken)
    broken[last] = torch.zeros(99, 99, dtype=DTYPE)
    with pytest.raises(TelomeraseError, match="forma incompatible"):
        apply_state(adapter, broken)
    assert abs(adapter.evaluate(task(2.0, 0.5)) - before) < 1e-9


def test_fold_into_base_changes_the_base_weights() -> None:
    adapter = make_adapter()
    train(adapter, task(2.0, 0.5))
    report = fold_into_base(adapter)
    assert report.layers_folded > 0
    assert report.delta_norm > 0.0
    # Con el adaptador ya plegado, el delta restante sigue calculándose pero el peso base ya lo
    # incorpora: evaluar no debe reventar.
    assert adapter.evaluate(task(2.0, 0.5)) > 0.0


# ------------------------------------------------------------------------- fusión


def test_merging_two_compatible_adapters_improves_the_base_on_both_tasks() -> None:
    """El criterio de salida de la fase: mejora sin degradar, medido sobre dos tareas reales."""
    first, second = make_adapter(seed=7), make_adapter(seed=7)
    left = task(2.0, 0.5)
    right = task(2.0, 0.7)
    train(first, left)
    train(second, right)

    tasks = {"izquierda": left, "derecha": right}
    target = make_adapter(seed=7)
    report = merge_with_report(target, [extract_state(first), extract_state(second)], tasks)

    assert report.worst_degradation <= MAX_DEGRADATION, (
        f"degradación {report.worst_degradation:.3f} > {MAX_DEGRADATION}"
    )
    assert report.best_improvement >= MIN_IMPROVEMENT, (
        f"mejora {report.best_improvement:.3f} < {MIN_IMPROVEMENT}"
    )
    assert report.is_acceptable


def test_merging_opposed_adapters_is_reported_as_unacceptable() -> None:
    """La fusión de tareas opuestas **sí** degrada, y el informe lo dice.

    Promediar actualizaciones que apuntan en direcciones contrarias las anula: el resultado se
    acerca al modelo base, no a ninguno de los dos nodos. Una media que mejora la media y
    arruina una tarea no es una buena fusión, y este test fija que el módulo lo detecta en vez
    de declararla aceptable.
    """
    first, second = make_adapter(seed=7), make_adapter(seed=7)
    left = task(2.0, 0.5)
    right = task(0.2, -2.0)
    train(first, left)
    train(second, right)

    tasks = {"izquierda": left, "derecha": right}
    target = make_adapter(seed=7)
    report = merge_with_report(target, [extract_state(first), extract_state(second)], tasks)
    assert report.worst_degradation > MAX_DEGRADATION or report.best_improvement < MIN_IMPROVEMENT


def test_merge_rejects_incompatible_adapters() -> None:
    narrow = extract_state(make_adapter())
    wide = extract_state(TelomeraseAdapter(make_fragment(), LoraConfig(rank=4, alpha=4.0, seed=7)))
    with pytest.raises(TelomeraseError, match="forma"):
        merge_deltas([narrow, wide])


def test_merge_rejects_bad_weights() -> None:
    state = extract_state(make_adapter())
    with pytest.raises(TelomeraseError, match="pesos"):
        merge_deltas([state, state], [1.0])
    with pytest.raises(TelomeraseError, match="negativos"):
        merge_deltas([state, state], [-1.0, 2.0])


def test_merging_one_adapter_is_the_identity() -> None:
    adapter = make_adapter()
    train(adapter, task(2.0, 0.5))
    state = extract_state(adapter)
    merged = merge_deltas([state])
    target = make_adapter()
    apply_state(target, merged)
    samples = task(2.0, 0.5)
    assert abs(target.evaluate(samples) - adapter.evaluate(samples)) < 1e-5


def test_the_report_flags_a_degraded_task() -> None:
    """Un informe que no puede fallar no informa de nada."""
    first = make_adapter()
    train(first, task(2.0, 0.5))
    second = make_adapter(seed=11)
    train(second, task(0.1, -2.0))

    target = make_adapter()
    report = merge_with_report(
        target,
        [extract_state(first), extract_state(second)],
        {"izquierda": task(2.0, 0.5)},
    )
    assert report.scores
    assert report.worst_degradation > 0.0, "el informe debía detectar el daño"
    assert not report.is_acceptable
