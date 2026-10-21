"""Tests del fragmento transformer NCM y del tokenizador VQ-VAE residual."""

from __future__ import annotations

from pathlib import Path

import pytest

from hecate.ncm_tokenizer.tokenizer_wrapper import (
    NcmTokenizer,
    TokenizerConfig,
    TokenizerError,
    VectorQuantizer,
)
from hecate.ncm_transformer.layer_fragment import (
    FragmentConfig,
    FragmentError,
    NcmLayerFragment,
)
from helpers import assert_activations_close, flatten


# --------------------------------------------------------------------- fragmento
def test_fragment_config_validation() -> None:
    with pytest.raises(FragmentError):
        FragmentConfig(d_model=10, n_heads=4)
    with pytest.raises(FragmentError):
        FragmentConfig(d_model=0)
    with pytest.raises(FragmentError):
        FragmentConfig(layer_start=3, layer_end=1)
    with pytest.raises(FragmentError):
        FragmentConfig(rms_eps=0.0)
    config = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_start=2, layer_end=5)
    assert config.num_layers == 4
    assert config.head_dim == 4


def test_fragment_forward_shape_and_determinism() -> None:
    config = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_start=0, layer_end=2)
    first = NcmLayerFragment(config)
    second = NcmLayerFragment(config)
    data = [[0.1 * (token + channel) for channel in range(16)] for token in range(3)]
    output = first.forward(data)
    assert len(output) == 3
    assert all(len(token) == 16 for token in output)
    assert_activations_close(output, second.forward(data))
    assert first.checksum() == pytest.approx(second.checksum())
    assert first.num_layers == 3
    assert first.d_model == 16
    assert "layers=0-2" in repr(first)

    other = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, seed=7))
    assert flatten(other.forward(data)) != pytest.approx(flatten(output))


def test_fragment_rejects_bad_activations() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    with pytest.raises(FragmentError):
        fragment.forward([])
    with pytest.raises(FragmentError):
        fragment.forward([[0.1] * 4])


def test_fragment_json_and_disk_roundtrip(tmp_path: Path) -> None:
    fragment = NcmLayerFragment(
        FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_start=1, layer_end=2)
    )
    data = [[0.5, -0.5, 0.25, -0.25, 0.0, 0.1, 0.2, 0.3]]
    restored = NcmLayerFragment.from_json(fragment.to_json())
    assert_activations_close(restored.forward(data), fragment.forward(data))
    assert restored.config == fragment.config

    path = tmp_path / "fragment.json"
    fragment.save(str(path))
    assert path.exists() and path.stat().st_size > 0
    assert_activations_close(NcmLayerFragment.load(str(path)).forward(data), fragment.forward(data))


def test_fragment_state_dict_validation() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    state = fragment.state_dict()
    assert "block0.wq" in state
    broken = {key: value for key, value in state.items() if key != "block0.wq"}
    with pytest.raises(FragmentError):
        fragment.load_state_dict(broken)
    truncated = dict(state)
    truncated["block0.wq"] = truncated["block0.wq"][:-1]
    with pytest.raises(FragmentError):
        fragment.load_state_dict(truncated)
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_json("{no es json}")


# --------------------------------------------------------------------- tokenizador
def test_tokenizer_config_validation() -> None:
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
    config = TokenizerConfig(frame_dim=8, codebook_size=16, num_stages=2)
    tokenizer = NcmTokenizer(config)
    assert tokenizer.vocab_size == 32
    assert tokenizer.frame_dim == 8
    assert "stages=2" in repr(tokenizer)


def test_text_frames_roundtrip_without_quantization() -> None:
    tokenizer = NcmTokenizer(TokenizerConfig(frame_dim=8, codebook_size=16, num_stages=2))
    text = "HECATE clúster"
    frames = tokenizer.text_to_frames(text)
    assert len(frames) == (len(text.encode("utf-8")) + 7) // 8
    assert all(len(frame) == 8 for frame in frames)
    assert tokenizer.frames_to_text(frames) == text


def test_quantization_shapes_and_code_range() -> None:
    tokenizer = NcmTokenizer(TokenizerConfig(frame_dim=8, codebook_size=16, num_stages=3))
    codes = tokenizer.encode_text("abcabc")
    assert len(codes) == 1
    assert len(codes[0]) == 3
    assert all(0 <= code < 16 for code in codes[0])
    frames = tokenizer.decode_codes(codes)
    assert len(frames) == 1
    assert len(frames[0]) == 8
    assert tokenizer.reconstruction_error(tokenizer.text_to_frames("abcabc")) >= 0.0


def test_training_reduces_reconstruction_error_and_recovers_text() -> None:
    tokenizer = NcmTokenizer(
        TokenizerConfig(frame_dim=8, codebook_size=16, num_stages=3, learning_rate=0.4)
    )
    text = "hecate hecate hecate"
    history = tokenizer.train_text(text, epochs=25)
    assert len(history) == 25
    assert history[-1] < history[0]
    assert history[-1] < 0.01
    assert tokenizer.decode_text(tokenizer.encode_text(text)) == text


def test_vector_quantizer_errors_and_usage() -> None:
    config = TokenizerConfig(frame_dim=4, codebook_size=8, num_stages=1)
    quantizer = VectorQuantizer(config)
    with pytest.raises(TokenizerError):
        quantizer.nearest([0.1, 0.2])
    with pytest.raises(TokenizerError):
        quantizer.decode(99)
    with pytest.raises(TokenizerError):
        quantizer.update([])
    with pytest.raises(TokenizerError):
        quantizer.update([[0.0] * 4], learning_rate=0.0)
    frame = [0.5, -0.5, 0.0, 0.25]
    code, residual = quantizer.encode(frame)
    assert len(quantizer.decode(code)) == 4
    assert len(residual) == 4
    loss = quantizer.update([frame] * 5)
    assert loss > 0.0
    usage = quantizer.usage()
    assert usage["entries_used"] >= 1.0
    assert 0.0 < usage["coverage"] <= 1.0
    assert 0.0 < usage["dominant_share"] <= 1.0
    assert len(quantizer.state_dict()) == 8


def test_tokenizer_errors() -> None:
    tokenizer = NcmTokenizer(TokenizerConfig(frame_dim=4, codebook_size=8, num_stages=2))
    with pytest.raises(TokenizerError):
        tokenizer.encode_frames([])
    with pytest.raises(TokenizerError):
        tokenizer.decode_codes([])
    with pytest.raises(TokenizerError):
        tokenizer.decode_codes([[0]])
    with pytest.raises(TokenizerError):
        tokenizer.train([], epochs=1)
    with pytest.raises(TokenizerError):
        tokenizer.train([[0.0] * 4], epochs=0)
    with pytest.raises(TokenizerError):
        tokenizer.reconstruction_error([])
    with pytest.raises(TokenizerError):
        tokenizer.decode_codes([[0, 99]])


def test_tokenizer_json_and_disk_roundtrip(tmp_path: Path) -> None:
    config = TokenizerConfig(frame_dim=4, codebook_size=8, num_stages=2, seed=3)
    tokenizer = NcmTokenizer(config)
    tokenizer.train_text("abcabc", epochs=3)
    codes = tokenizer.encode_text("abc")
    restored = NcmTokenizer.from_json(tokenizer.to_json())
    assert restored.config == config
    assert restored.encode_text("abc") == codes

    path = tmp_path / "tokenizer.json"
    tokenizer.save(str(path))
    assert NcmTokenizer.load(str(path)).encode_text("abc") == codes

    with pytest.raises(TokenizerError):
        NcmTokenizer.from_json("{}")
    with pytest.raises(TokenizerError):
        NcmTokenizer.from_json('{"config": {}, "codebooks": []}')
    summary = tokenizer.summary()
    assert summary["vocab_size"] == 16
    assert len(tokenizer.codebook_usage()) == 2
