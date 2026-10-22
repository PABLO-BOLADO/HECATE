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
