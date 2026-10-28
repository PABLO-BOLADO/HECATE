"""Tests del fragmento transformer NCM (PyTorch)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import torch
from helpers import assert_tensors_close, deterministic_activations

from hecate.ncm_transformer.layer_fragment import (
    DTYPE,
    FragmentConfig,
    FragmentError,
    NcmLayerFragment,
    RMSNorm,
    _level_boundaries,
)


# --------------------------------------------------------------------- configuración
def test_fragment_config_validation() -> None:
    with pytest.raises(FragmentError):
        FragmentConfig(d_model=10, n_heads=4)
    with pytest.raises(FragmentError):
        FragmentConfig(d_model=0)
    with pytest.raises(FragmentError):
        FragmentConfig(layer_start=3, layer_end=1)
    with pytest.raises(FragmentError):
        FragmentConfig(rms_eps=0.0)
    with pytest.raises(FragmentError):
        FragmentConfig(d_ff=0)
    config = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_start=2, layer_end=5)
    assert config.num_layers == 4
    assert config.head_dim == 4
    assert FragmentConfig.from_dict(config.to_dict()) == config


def test_fragment_config_from_bad_dict() -> None:
    with pytest.raises(FragmentError):
        FragmentConfig.from_dict({"d_model": 8})
    with pytest.raises(FragmentError):
        FragmentConfig.from_dict(
            {"d_model": "muchos", "n_heads": 2, "d_ff": 16, "layer_start": 0, "layer_end": 0}
        )


# ------------------------------------------------------------------------- ejecución
def test_forward_shape_and_dtype() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=2))
    activations = deterministic_activations(3, 16)
    output = fragment(activations)
    assert tuple(output.shape) == (3, 16)
    assert output.dtype == DTYPE
    assert torch.isfinite(output).all()
    assert fragment.layer_start == 0
    assert fragment.layer_end == 2
    assert "layers=0-2" in repr(fragment)


def test_batched_forward_matches_unbatched() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=1))
    activations = deterministic_activations(4, 16)
    batched = fragment(activations.unsqueeze(0))
    assert tuple(batched.shape) == (1, 4, 16)
    assert_tensors_close(batched.squeeze(0), fragment(activations))


def test_forward_is_deterministic_and_seeded() -> None:
    config = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=1)
    first = NcmLayerFragment(config)
    second = NcmLayerFragment(config)
    activations = deterministic_activations(2, 16)
    assert_tensors_close(first(activations), second(activations))
    assert first.checksum() == pytest.approx(second.checksum())

    other = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, seed=99))
    assert not torch.allclose(other(activations), first(activations))


def test_attention_is_causal() -> None:
    """Cambiar el último token no debe alterar las salidas de los tokens anteriores."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=1))
    activations = deterministic_activations(4, 16)
    modified = activations.clone()
    modified[-1] = modified[-1] + 5.0
    original_out = fragment(activations)
    modified_out = fragment(modified)
    assert_tensors_close(original_out[:-1], modified_out[:-1], rel=1e-5, abs_tol=1e-6)
    assert not torch.allclose(original_out[-1], modified_out[-1])


def test_fragment_rejects_bad_activations() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    with pytest.raises(FragmentError):
        fragment(torch.zeros(0, 8))
    with pytest.raises(FragmentError):
        fragment(torch.zeros(2, 4))
    with pytest.raises(FragmentError):
        fragment(torch.zeros(2, 2, 2, 8))


def test_rms_norm_scales_and_normalises() -> None:
    norm = RMSNorm(4, eps=1e-6)
    hidden = torch.tensor([[3.0, 4.0, 0.0, 0.0]])
    output = norm(hidden).detach()
    expected_rms = math.sqrt((9.0 + 16.0) / 4)
    assert float(output[0, 0]) == pytest.approx(3.0 / expected_rms, rel=1e-6)
    assert float(output[0, 1]) == pytest.approx(4.0 / expected_rms, rel=1e-6)


# ------------------------------------------------------- profundidad incremental
def test_forward_levels_devuelve_un_tensor_por_tramo() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    assert fragment.config.num_layers == 6
    activations = deterministic_activations(3, 16)
    for levels in range(1, 7):
        partials = fragment.forward_levels(activations, levels)
        assert len(partials) == levels
        for partial in partials:
            assert tuple(partial.shape) == (3, 16)
            assert partial.dtype == DTYPE
            assert torch.isfinite(partial).all()


def test_forward_levels_completo_coincide_bit_a_bit_con_forward() -> None:
    """Con todos los niveles, el último tensor tiene que ser la salida de ``forward``."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    activations = deterministic_activations(3, 16)
    partials = fragment.forward_levels(activations, fragment.config.num_layers)
    assert torch.equal(partials[-1], fragment(activations))


def test_cada_nivel_ejecuta_exactamente_su_bloque() -> None:
    """Con ``levels == num_layers``, el nivel ``i`` debe ser el fragmento truncado en ``i``.

    La semilla de inicialización es la misma para todos los fragmentos, así que el bloque
    ``k`` pesa lo mismo en cualquiera de ellos. Si un nivel ejecutara un bloque de más o de
    menos, la comparación con el fragmento truncado dejaría de coincidir.
    """
    activations = deterministic_activations(2, 16)
    base = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5)
    partials = NcmLayerFragment(base).forward_levels(activations, base.num_layers)
    for index, partial in enumerate(partials):
        truncado = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=index))
        assert torch.equal(partial, truncado(activations))


def test_forward_levels_con_un_solo_nivel_ejecuta_todo_el_fragmento() -> None:
    """Pedir un nivel es pedir el fragmento entero: no hay nada que repartir."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    activations = deterministic_activations(3, 16)
    assert torch.equal(fragment.forward_levels(activations, 1)[0], fragment(activations))


def test_forward_levels_parcial_no_es_la_salida_final() -> None:
    """Con un nivel por bloque, la salida del primero no puede ser la del último.

    Si lo fuera, la profundidad no estaría aportando cómputo y esto sería un adorno.
    """
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    activations = deterministic_activations(3, 16)
    partials = fragment.forward_levels(activations, fragment.config.num_layers)
    assert not torch.equal(partials[0], partials[-1])


def test_forward_levels_rechaza_mas_niveles_que_bloques() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=2))
    with pytest.raises(FragmentError, match="supera"):
        fragment.forward_levels(torch.zeros(2, 8), 4)


def test_forward_levels_rechaza_cero_y_negativos() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=2))
    with pytest.raises(FragmentError, match="al menos 1"):
        fragment.forward_levels(torch.zeros(2, 8), 0)
    with pytest.raises(FragmentError, match="al menos 1"):
        fragment.forward_levels(torch.zeros(2, 8), -3)


def test_forward_levels_acepta_entrada_sin_lote() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=2))
    activations = deterministic_activations(3, 8)
    partials = fragment.forward_levels(activations, 2)
    assert tuple(partials[-1].shape) == (3, 8)
    assert torch.equal(partials[-1], fragment(activations))


def test_el_fragmento_por_defecto_solo_admite_un_nivel() -> None:
    """El fragmento por defecto tiene UNA capa: pedirle tres niveles no es posible."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    assert fragment.config.num_layers == 1
    activations = deterministic_activations(2, 8)
    assert torch.equal(fragment.forward_levels(activations, 1)[0], fragment(activations))
    with pytest.raises(FragmentError, match="supera"):
        fragment.forward_levels(activations, 3)


def test_el_reparto_en_tramos_no_deja_huecos() -> None:
    """7 bloques en 3 tramos dan 3-2-2 y ninguno queda vacío."""
    assert _level_boundaries(7, 3) == [(0, 3), (3, 5), (5, 7)]
    assert _level_boundaries(6, 3) == [(0, 2), (2, 4), (4, 6)]
    assert _level_boundaries(1, 1) == [(0, 1)]
    for total in range(1, 13):
        for levels in range(1, total + 1):
            boundaries = _level_boundaries(total, levels)
            assert len(boundaries) == levels
            assert boundaries[0][0] == 0
            assert boundaries[-1][1] == total
            assert all(end > start for start, end in boundaries), "ningún tramo puede estar vacío"
            assert all(
                boundaries[index][1] == boundaries[index + 1][0]
                for index in range(len(boundaries) - 1)
            ), "los tramos tienen que ser contiguos"


# --------------------------------------------------------------------------- estado
def test_checkpoint_roundtrip_on_disk(tmp_path: Path) -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=1))
    activations = deterministic_activations(2, 8)
    path = tmp_path / "fragment.pt"
    fragment.save(path)
    assert path.stat().st_size > 0
    restored = NcmLayerFragment.load(path)
    assert restored.config == fragment.config
    assert_tensors_close(restored(activations), fragment(activations))


def test_checkpoint_roundtrip_in_memory() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=1))
    payload = fragment.to_bytes()
    restored = NcmLayerFragment.from_bytes(payload)
    activations = deterministic_activations(2, 8)
    assert_tensors_close(restored(activations), fragment(activations))


def test_checkpoint_validation() -> None:
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_payload({"format": 999, "config": {}, "state_dict": {}})
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_payload({"format": 1, "state_dict": {}})
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_payload({"format": 1, "config": {}})
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_payload(
            {
                "format": 1,
                "config": FragmentConfig(d_model=8, n_heads=2, d_ff=16).to_dict(),
                "state_dict": {"blocks.0.qkv.weight": torch.zeros(3, 3)},
            }
        )


def test_parameters_are_not_trainable() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    assert all(not parameter.requires_grad for parameter in fragment.parameters())
    assert fragment.training is False
