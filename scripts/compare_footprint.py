"""Compara la huella declarada por el catálogo con la que ocupan los códigos empaquetados."""

from __future__ import annotations

import sys

from hecate.model_zoo.catalog import ModelZoo, Quantization

GROUP = 32
SCALE_BYTES = 4.0


def real_bits_per_weight(quantization: Quantization) -> float:
    """Bits por peso contando códigos empaquetados **y** la escala del grupo."""
    codes = {Quantization.FP16: 16.0, Quantization.INT8: 8.0, Quantization.INT4: 4.0}.get(
        quantization
    )
    if codes is None:  # ternario: 2 bits por peso empaquetado
        codes = 2.0
    if quantization in (Quantization.FP16, Quantization.INT8):
        return codes
    return (GROUP * codes + SCALE_BYTES * 8) / GROUP


def main() -> int:
    zoo = ModelZoo.reference()
    print(f"{'variante':22} {'params(M)':>10} {'declarado':>10} {'real':>8} {'error':>7}")
    for variant in zoo.variants:
        params = variant.params_millions * 1e6
        declared = params * variant.quantization.bytes_per_weight / 1e9
        real = params * real_bits_per_weight(variant.quantization) / 8 / 1e9
        error = (real - declared) / declared * 100 if declared else 0.0
        print(
            f"{variant.variant_id:22} {variant.params_millions:10.1f} "
            f"{declared:10.4f} {real:8.4f} {error:6.1f}%"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
