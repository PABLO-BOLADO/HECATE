"""Tests del tokenizador VQ-VAE residual (PyTorch)."""

from __future__ import annotations

import math
from itertools import pairwise
from pathlib import Path

import pytest
import torch

from hecate.ncm_tokenizer.tokenizer_wrapper import (
    NcmTokenizer,
    TokenizerConfig,
    TokenizerError,
    VectorQuantizer,
)

TEXT = "hecate hecate hecate"


def small_config(**overrides: float) -> TokenizerConfig:
    """Configuración pequeña y rápida para los tests."""
    defaults: dict[str, float] = {
        "frame_dim": 8,
        "codebook_size": 16,
        "num_stages": 3,
        "seed": 7,
    }
    defaults.update(overrides)
    return TokenizerConfig(**defaults)  # type: ignore[arg-type]


# --------------------------------------------------------------------- configuración
def test_config_validation() -> None:
    with pytest.raises(TokenizerError):
        TokenizerConfig(frame_dim=0)
    with pytest.raises(TokenizerError):
        TokenizerConfig(codebook_size=1)
    with pytest.raises(TokenizerError):
        TokenizerConfig(num_stages=0)
    with pytest.raises(TokenizerError):
        TokenizerConfig(commitment=2.0)
    with pytest.raises(TokenizerError):
        TokenizerConfig(learning_rate=0.0)
    with pytest.raises(TokenizerError):
        TokenizerConfig(frame_dim=64, codebook_size=4096, num_stages=8)
    config = small_config()
    assert config.vocab_size == 48
    assert TokenizerConfig.from_dict(config.to_dict()) == config
    with pytest.raises(TokenizerError):
        TokenizerConfig.from_dict({"frame_dim": 8})


def test_tokenizer_metadata() -> None:
    tokenizer = NcmTokenizer(small_config())
    assert tokenizer.frame_dim == 8
    assert tokenizer.vocab_size == 48
    assert "stages=3" in repr(tokenizer)
    summary = tokenizer.summary()
    assert summary["vocab_size"] == 48
    assert len(tokenizer.codebook_usage()) == 3


# --------------------------------------------------------------- frontend de texto
def test_text_frames_roundtrip_without_quantization() -> None:
    tokenizer = NcmTokenizer(small_config())
    frames = tokenizer.text_to_frames("HECATE clúster")
    assert frames.shape[1] == 8
    assert frames.dtype == torch.float32
    assert torch.all(frames >= -1.0)
    assert torch.all(frames <= 1.0)
    assert tokenizer.frames_to_text(frames) == "HECATE clúster"


def test_empty_text_produces_one_padded_frame() -> None:
    tokenizer = NcmTokenizer(small_config())
    frames = tokenizer.text_to_frames("")
    assert tuple(frames.shape) == (1, 8)
    assert tokenizer.frames_to_text(frames) == ""


# -------------------------------------------------------------------- cuantización
def test_encode_decode_shapes_and_ranges() -> None:
    tokenizer = NcmTokenizer(small_config())
    codes = tokenizer.encode_text("abcabc")
    assert codes.dim() == 2
    assert codes.shape[1] == 3
    assert int(codes.min()) >= 0
    assert int(codes.max()) < 16
    rebuilt = tokenizer.decode_codes(codes)
    assert tuple(rebuilt.shape) == (1, 8)
    assert tokenizer.reconstruction_error(tokenizer.text_to_frames("abcabc")) >= 0.0


def test_training_reduces_error_and_recovers_text() -> None:
    tokenizer = NcmTokenizer(small_config(learning_rate=0.4))
    history = tokenizer.train_text(TEXT, epochs=25)
    assert len(history) == 25
    assert history[-1] < history[0]
    assert history[-1] < 0.01
    assert tokenizer.decode_text(tokenizer.encode_text(TEXT)) == TEXT


def test_training_is_deterministic_for_a_seed() -> None:
    first = NcmTokenizer(small_config())
    second = NcmTokenizer(small_config())
    assert first.train_text(TEXT, epochs=5) == pytest.approx(second.train_text(TEXT, epochs=5))
    assert first.encode_text(TEXT).tolist() == second.encode_text(TEXT).tolist()


def test_quantizer_nearest_and_errors() -> None:
    quantizer = VectorQuantizer(codebook_size=8, frame_dim=4)
    with pytest.raises(TokenizerError):
        quantizer.nearest(torch.zeros(2, 3))
    with pytest.raises(TokenizerError):
        quantizer.nearest(torch.zeros(4))
    with pytest.raises(TokenizerError):
        quantizer.decode(torch.tensor(99))
    with pytest.raises(TokenizerError):
        quantizer.decode(torch.tensor([[0, 1]]))
    with pytest.raises(TokenizerError):
        quantizer.decode(torch.tensor([], dtype=torch.long))

    indices, errors = quantizer.nearest(torch.zeros(5, 4))
    assert tuple(indices.shape) == (5,)
    assert tuple(errors.shape) == (5,)
    assert torch.all(errors >= 0)

    codes, residual = quantizer.encode(torch.ones(3, 4))
    assert tuple(codes.shape) == (3,)
    assert_tensors_equal = torch.equal(residual, torch.ones(3, 4) - quantizer.codebook[codes])
    assert assert_tensors_equal
    assert tuple(quantizer.decode(codes).shape) == (3, 4)


def test_quantizer_usage_metrics() -> None:
    quantizer = VectorQuantizer(codebook_size=8, frame_dim=4)
    usage = quantizer.usage()
    assert usage["entries_used"] == 0.0
    assert math.isclose(usage["coverage"], 0.0)
    quantizer.update(torch.randn(16, 4), 0.4, 0.25)
    usage = quantizer.usage()
    assert usage["entries_used"] >= 1.0
    assert 0.0 < usage["coverage"] <= 1.0
    assert 0.0 < usage["dominant_share"] <= 1.0
    assert usage["hits"] >= 16.0


def test_tokenizer_errors() -> None:
    tokenizer = NcmTokenizer(small_config())
    with pytest.raises(TokenizerError):
        tokenizer.encode_frames(torch.zeros(0, 8))
    with pytest.raises(TokenizerError):
        tokenizer.encode_frames(torch.zeros(2, 4))
    with pytest.raises(TokenizerError):
        tokenizer.decode_codes(torch.zeros(0, 3, dtype=torch.long))
    with pytest.raises(TokenizerError):
        tokenizer.decode_codes(torch.zeros(2, 2, dtype=torch.long))
    with pytest.raises(TokenizerError):
        tokenizer.decode_codes(torch.full((2, 3), 99, dtype=torch.long))
    with pytest.raises(TokenizerError):
        tokenizer.train_codebooks(torch.zeros(0, 8))
    with pytest.raises(TokenizerError):
        tokenizer.train_codebooks(tokenizer.text_to_frames(TEXT), epochs=0)
    with pytest.raises(TokenizerError):
        tokenizer.train_codebooks(tokenizer.text_to_frames(TEXT), learning_rate=0.0)
    with pytest.raises(TokenizerError):
        tokenizer.reconstruction_error(torch.zeros(0, 8))


# --------------------------------------------------------------------------- estado
def test_checkpoint_roundtrip(tmp_path: Path) -> None:
    tokenizer = NcmTokenizer(small_config())
    tokenizer.train_text(TEXT, epochs=5)
    codes = tokenizer.encode_text(TEXT)
    path = tmp_path / "tokenizer.pt"
    tokenizer.save(path)
    assert path.stat().st_size > 0
    restored = NcmTokenizer.load(path)
    assert restored.config == tokenizer.config
    assert restored.encode_text(TEXT).tolist() == codes.tolist()

    in_memory = NcmTokenizer.from_bytes(tokenizer.to_bytes())
    assert in_memory.encode_text(TEXT).tolist() == codes.tolist()


def test_checkpoint_validation() -> None:
    with pytest.raises(TokenizerError):
        NcmTokenizer.from_payload({"format": 999, "config": {}, "state_dict": {}})
    with pytest.raises(TokenizerError):
        NcmTokenizer.from_payload({"format": 1, "state_dict": {}})
    with pytest.raises(TokenizerError):
        NcmTokenizer.from_payload({"format": 1, "config": {}})
    with pytest.raises(TokenizerError):
        NcmTokenizer.from_payload(
            {
                "format": 1,
                "config": small_config().to_dict(),
                "state_dict": {"stages.0.codebook": torch.zeros(3, 3)},
            }
        )


# ------------------------------------------- niveles coarse-to-fine (residuo multietapa)
def test_decode_levels_reproduce_decode_codes_con_todos_los_niveles() -> None:
    """``levels = num_stages`` debe ser idéntico a ``decode_codes``.

    Si no lo fuera, la curva de error mediría otra cosa que la reconstrucción real.
    """
    tokenizer = NcmTokenizer(small_config())
    frames = tokenizer.text_to_frames(TEXT)
    codes = tokenizer.encode_frames(frames)
    assert torch.equal(
        tokenizer.decode_levels(codes, tokenizer.config.num_stages),
        tokenizer.decode_codes(codes),
    )


def test_decode_levels_cero_devuelve_ceros() -> None:
    """El nivel 0 es el punto de partida: sin códigos no hay reconstrucción."""
    tokenizer = NcmTokenizer(small_config())
    codes = tokenizer.encode_frames(tokenizer.text_to_frames(TEXT))
    frames = tokenizer.decode_levels(codes, 0)
    assert frames.shape == (codes.shape[0], tokenizer.config.frame_dim)
    assert torch.count_nonzero(frames) == 0


def test_el_error_baja_al_subir_de_nivel() -> None:
    """La jerarquía es real sólo si afinar reduce el error de forma monótona.

    Ésta es la propiedad medible del *coarse-to-fine* que este tokenizador tiene: cada etapa
    codifica el residuo de la anterior, así que añadir una etapa no puede empeorar la
    reconstrucción. Es una medición, no una afirmación.
    """
    tokenizer = NcmTokenizer(small_config())
    # El libro se entrena para que los centroides no sean ruido uniforme.
    tokenizer.train_codebooks(tokenizer.text_to_frames(TEXT * 8), epochs=30)

    curve = tokenizer.level_error_curve(tokenizer.text_to_frames(TEXT))
    assert len(curve) == tokenizer.config.num_stages
    assert curve[0] > 0.0, "el primer nivel debe dejar error, si no el test no mide nada"
    for coarser, finer in pairwise(curve):
        assert finer <= coarser, f"la curva debe ser no creciente: {curve}"


def test_decode_levels_valida_forma_y_rango() -> None:
    tokenizer = NcmTokenizer(small_config())
    codes = tokenizer.encode_frames(tokenizer.text_to_frames(TEXT))
    with pytest.raises(TokenizerError):
        tokenizer.decode_levels(codes, tokenizer.config.num_stages + 1)
    with pytest.raises(TokenizerError):
        tokenizer.decode_levels(codes, -1)
    with pytest.raises(TokenizerError):
        tokenizer.decode_levels(codes[:, :1], 1)


def test_level_error_curve_exige_tramas() -> None:
    tokenizer = NcmTokenizer(small_config())
    with pytest.raises(TokenizerError):
        tokenizer.level_error_curve(torch.zeros(0, tokenizer.config.frame_dim))
