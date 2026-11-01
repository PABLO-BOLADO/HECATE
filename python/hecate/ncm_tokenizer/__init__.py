"""Tokenizador NCM: cuantización vectorial residual y BPE guiado por predicción.

# Dos tokenizadores, dos contratos

* :class:`NcmTokenizer` va de texto a tramas a códigos de libro y **puede perder información**.
* :class:`TokenizadorGuiado` envuelve el BPE y **no pierde nada**: agrupa posiciones y devuelve los
  ids intactos dentro de cada grupo.

Se exportan los dos con nombres distintos a propósito. Tener dos clases llamadas igual con contratos
distintos en el mismo paquete es la clase de error que un import no detecta.
"""

from __future__ import annotations

from hecate.ncm_tokenizer.predictor_ncm import PredictorNcm
from hecate.ncm_tokenizer.subword import SubwordTokenizer, TokenizadorGuiado
from hecate.ncm_tokenizer.tokenizer_wrapper import (
    DTYPE,
    NcmTokenizer,
    TokenizerConfig,
    TokenizerError,
    VectorQuantizer,
)

__all__ = [
    "DTYPE",
    "NcmTokenizer",
    "PredictorNcm",
    "SubwordTokenizer",
    "TokenizadorGuiado",
    "TokenizerConfig",
    "TokenizerError",
    "VectorQuantizer",
]
