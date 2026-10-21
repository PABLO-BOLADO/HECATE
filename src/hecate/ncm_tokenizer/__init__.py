"""Tokenizador NCM basado en cuantización vectorial residual (VQ-VAE)."""

from __future__ import annotations

from hecate.ncm_tokenizer.tokenizer_wrapper import (
    Frame,
    NcmTokenizer,
    TokenizerConfig,
    TokenizerError,
    VectorQuantizer,
)

__all__ = [
    "Frame",
    "NcmTokenizer",
    "TokenizerConfig",
    "TokenizerError",
    "VectorQuantizer",
]
