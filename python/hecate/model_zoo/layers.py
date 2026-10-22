"""Módulos PyTorch con la cuantización de la variante aplicada de verdad.

`load_variant` no devuelve un objeto decorativo: construye una pila de bloques transformer
con la anchura y la profundidad de la variante, y guarda los pesos **cuantizados y
empaquetados** en buffers. Al hacer `forward`, los pesos se reconstruyen al vuelo.

# El compromiso, dicho claro

El repositorio no contiene pesos entrenados del NCM: el modelo se genera de forma sintética y
determinista a partir de una semilla, igual que hace `hecate.ncm_transformer`. Estos módulos
siguen esa misma convención: son funcionales, reproducibles y ejecutables, pero **no son los
pesos de un modelo entrenado**, y por eso su tamaño es de kilobytes y no de gigabytes. Lo que
sí es real —y es lo que este paquete debe demostrar— es la cuantización, el empaquetado y la
reducción de huella asociada.
"""

from __future__ import annotations

import hashlib

import torch
from torch import Tensor, nn

from hecate.model_zoo.catalog import ModelVariant, Quantization
from hecate.model_zoo.quantization import (
    dequantize_int4,
    dequantize_int8,
    dequantize_ternary,
    quantize_int4,
    quantize_int8,
    quantize_ternary,
)

#: Dimensión base del modelo de referencia, antes de aplicar la anchura de la variante.
BASE_D_MODEL: int = 64

#: Dimensión base del bloque feed-forward.
BASE_D_FF: int = 256

#: Grupos de la cuantización `int4`.
INT4_GROUP_SIZE: int = 32


class QuantizedLinear(nn.Module):
    """Capa lineal con pesos cuantizados y empaquetados.

    Los pesos se guardan como buffers (no como parámetros entrenables): cargar una variante
    no pretender ofrecer entrenamiento. `forward` reconstruye la matriz y aplica la
    proyección.
    """

    codes: Tensor
    scale: Tensor
    bias: Tensor
    group_columns: int
    group_size: int

    def __init__(
        self,
        in_features: int,
        out_features: int,
        quantization: Quantization,
        seed: int,
    ) -> None:
        """Crea la capa, cuantiza los pesos y libera el tensor de precisión completa."""
        super().__init__()
        self.in_features = in_features
        self.out_features = out_features
        self.quantization = quantization
        generator = torch.Generator().manual_seed(seed)
        weights = torch.randn(out_features, in_features, generator=generator, dtype=torch.float32)

        self.register_buffer("bias", torch.zeros(out_features, dtype=torch.float32))
        if quantization is Quantization.FP16:
            self.register_buffer("codes", weights.to(torch.float16))
            self.register_buffer("scale", torch.ones(1, dtype=torch.float32))
            self.group_columns = 0
            self.group_size = 0
        elif quantization is Quantization.INT8:
            codes, scale = quantize_int8(weights)
            self.register_buffer("codes", codes)
            self.register_buffer("scale", scale)
            self.group_columns = 0
            self.group_size = 0
        elif quantization is Quantization.INT4:
            packed, scale, groups = quantize_int4(weights, INT4_GROUP_SIZE)
            self.register_buffer("codes", packed)
            self.register_buffer("scale", scale)
            self.group_columns = groups
            self.group_size = INT4_GROUP_SIZE
        else:
            packed, scale = quantize_ternary(weights)
            self.register_buffer("codes", packed)
            self.register_buffer("scale", scale)
            self.group_columns = 0
            self.group_size = 0

    def dequantized_weights(self) -> Tensor:
        """Reconstruye la matriz de pesos en ``float32``."""
        if self.quantization is Quantization.FP16:
            return self.codes.to(torch.float32)
        if self.quantization is Quantization.INT8:
            return dequantize_int8(self.codes, self.scale)
        if self.quantization is Quantization.INT4:
            return dequantize_int4(self.codes, self.scale, self.in_features, self.group_size)
        return dequantize_ternary(self.codes, self.scale, self.in_features)

    def forward(self, hidden: Tensor) -> Tensor:
        """Proyecta la entrada con los pesos reconstruidos."""
        return hidden @ self.dequantized_weights().T + self.bias

    @property
    def storage_bytes(self) -> int:
        """Bytes ocupados por los pesos cuantizados, sus escalas y el sesgo."""
        total = self.codes.numel() * self.codes.element_size()
        total += self.scale.numel() * self.scale.element_size()
        total += self.bias.numel() * self.bias.element_size()
        return total


class VariantBlock(nn.Module):
    """Bloque transformer mínimo: norma, atención lineal y FFN con activación."""

    def __init__(self, d_model: int, d_ff: int, quantization: Quantization, seed: int) -> None:
        """Construye el bloque con todas sus capas cuantizadas."""
        super().__init__()
        self.norm = nn.LayerNorm(d_model)
        self.qkv = QuantizedLinear(d_model, d_model * 3, quantization, seed)
        self.out_proj = QuantizedLinear(d_model, d_model, quantization, seed + 1)
        self.up = QuantizedLinear(d_model, d_ff, quantization, seed + 2)
        self.down = QuantizedLinear(d_ff, d_model, quantization, seed + 3)
        self.block_id = seed

    def forward(self, hidden: Tensor) -> Tensor:
        """Aplica atención de un solo paso más el FFN con conexión residual."""
        normed = self.norm(hidden)
        qkv: Tensor = self.qkv(normed)
        q, k, v = qkv.chunk(3, dim=-1)
        scale = float(q.shape[-1]) ** 0.5
        scores = torch.softmax(q @ k.transpose(-2, -1) / scale, dim=-1)
        attended: Tensor = scores @ v
        projected: Tensor = self.out_proj(attended)
        hidden = hidden + projected
        activated: Tensor = self.up(self.norm(hidden))
        gated: Tensor = torch.nn.functional.gelu(activated)
        reduced: Tensor = self.down(gated)
        return hidden + reduced


class VariantTransformer(nn.Module):
    """Pila de bloques transformer con la topología de una variante del catálogo."""

    def __init__(self, variant: ModelVariant, quantization: Quantization | None = None) -> None:
        """Construye el modelo a partir de los metadatos de la variante.

        Args:
            variant: Variante del catálogo; de ella salen profundidad, anchura y tarea.
            quantization: Cuantización a aplicar; por defecto, la de la variante.
        """
        super().__init__()
        self.variant_id = variant.variant_id
        self.quantization = quantization or variant.quantization
        d_model = max(16, int(BASE_D_MODEL * variant.width_multiplier) // 8 * 8)
        d_ff = max(32, int(BASE_D_FF * variant.width_multiplier) // 8 * 8)
        self.d_model = d_model
        seed = _seed_for(variant.variant_id)
        self.embedding = nn.Embedding(64, d_model)
        blocks = [
            VariantBlock(d_model, d_ff, self.quantization, seed + index * 10)
            for index in range(variant.depth)
        ]
        # `ModuleList` registra los módulos; la tupla tipada permite a mypy seguir el
        # `forward` sin convertir la salida en `Any`.
        self.blocks = nn.ModuleList(blocks)
        self._typed_blocks: tuple[VariantBlock, ...] = tuple(blocks)
        self.head = QuantizedLinear(d_model, 8, self.quantization, seed + 999)

    def forward(self, tokens: Tensor) -> Tensor:
        """Ejecuta el modelo sobre una secuencia de tokens y devuelve logits."""
        hidden: Tensor = self.embedding(tokens)
        for block in self._typed_blocks:
            hidden = block(hidden)
        pooled: Tensor = hidden.mean(dim=1)
        logits: Tensor = self.head(pooled)
        return logits

    @property
    def storage_bytes(self) -> int:
        """Bytes ocupados por los pesos cuantizados de todo el modelo."""
        total = 0
        for module in self.modules():
            if isinstance(module, QuantizedLinear):
                total += module.storage_bytes
            elif isinstance(module, nn.Embedding):
                total += module.weight.numel() * module.weight.element_size()
            elif isinstance(module, nn.LayerNorm):
                total += module.weight.numel() * module.weight.element_size()
                total += module.bias.numel() * module.bias.element_size()
        return total

    @property
    def storage_mb(self) -> float:
        """Huella del modelo en MB."""
        return self.storage_bytes / 1e6

    def describe(self) -> dict[str, object]:
        """Resumen publicable de la variante cargada."""
        return {
            "variant_id": self.variant_id,
            "quantization": self.quantization.value,
            "depth": len(self._typed_blocks),
            "d_model": self.d_model,
            "storage_bytes": self.storage_bytes,
        }


def _seed_for(name: str) -> int:
    """Semilla estable derivada del identificador, para que el modelo sea reproducible."""
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % (2**31 - 1)


def build_variant_module(variant: ModelVariant) -> VariantTransformer:
    """Construye el módulo de una variante, en modo evaluación."""
    module = VariantTransformer(variant)
    module.eval()
    return module
