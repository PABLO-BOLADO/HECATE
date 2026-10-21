"""Fragmentos ejecutables del transformer NCM."""

from __future__ import annotations

from hecate.ncm_transformer.layer_fragment import (
    FragmentConfig,
    FragmentError,
    NcmLayerFragment,
    decode_activations,
    encode_activations,
)

__all__ = [
    "FragmentConfig",
    "FragmentError",
    "NcmLayerFragment",
    "decode_activations",
    "encode_activations",
]
