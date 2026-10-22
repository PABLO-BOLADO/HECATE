"""Genera el fixture de paridad de cuantización Python → Rust.

HECATE cuantiza únicamente en Python (`hecate.model_zoo.quantization`). Rust no tiene
cuantizador propio: consume las variantes ya cuantizadas. Por eso "comparar la capa
cuantizada en Rust con la misma capa en Python" no se puede hacer llamando a dos
implementaciones de producción —sólo hay una—, pero sí se puede hacer lo que de verdad
protege la garantía: **congelar la salida del algoritmo Python en un fixture** y exigir que
la reimplementación de referencia en Rust produzca los mismos tensores con un épsilon
documentado.

Si alguien cambia el algoritmo de Python (el signo del redondeo, el tamaño de grupo, el orden
de los nibbles), este fixture deja de coincidir con lo que produce el código y el test de
paridad falla. Es la forma de detectar divergencia entre lo que el zoo *declara* y lo que el
código *hace*.

Uso:
    .venv\\Scripts\\python.exe scripts\\emit_quant_fixture.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parent.parent
# El paquete vive en `python/`, igual que en la configuración de pytest y mypy.
sys.path.insert(0, str(ROOT / "python"))

from hecate.model_zoo.quantization import (  # noqa: E402
    DEFAULT_GROUP_SIZE,
    dequantize_int4,
    dequantize_ternary,
    quantize_int4,
    quantize_ternary,
    unpack_int4,
    unpack_ternary,
)

FIXTURE = ROOT / "tests" / "fixtures" / "quantization-parity.json"

# Semilla fija: el fixture tiene que ser reproducible byte a byte o no sirve como referencia.
SEED = 20260214
ROWS = 4
COLUMNS = 72  # No múltiplo de 32 ni de 4 → ejercita el relleno de ambos empaquetados.


def _matrix() -> torch.Tensor:
    generator = torch.Generator().manual_seed(SEED)
    # Rango amplio + un grupo casi nulo para forzar el `clamp(min=1e-8)` de la escala.
    weights = torch.randn((ROWS, COLUMNS), generator=generator) * 3.5
    weights[1, 32:64] = 1e-9
    weights[2, 0] = -41.0
    weights[3, 5] = 19.5
    return weights.contiguous()


def _hex(rows: list[list[int]]) -> list[list[str]]:
    return [[f"{value:02x}" for value in row] for row in rows]


def build_payload() -> dict[str, object]:
    """Calcula el fixture completo sin escribir nada en disco."""
    weights = _matrix()

    packed_int4, scale_int4, groups = quantize_int4(weights, DEFAULT_GROUP_SIZE)
    codes_int4 = unpack_int4(packed_int4, COLUMNS)
    rebuilt_int4 = dequantize_int4(packed_int4, scale_int4, COLUMNS, DEFAULT_GROUP_SIZE)

    packed_ternary, scale_ternary = quantize_ternary(weights)
    codes_ternary = unpack_ternary(packed_ternary, COLUMNS)
    rebuilt_ternary = dequantize_ternary(packed_ternary, scale_ternary, COLUMNS)

    return {
        "_comment": (
            "Fixture de paridad generado por scripts/emit_quant_fixture.py. No editar a mano: "
            "regenerar con el venv si cambia el algoritmo de Python."
        ),
        "algorithm": {
            "int4_min": -8,
            "int4_max": 7,
            "group_size": DEFAULT_GROUP_SIZE,
            "columns": COLUMNS,
            "rows": ROWS,
            "rounding": "round-half-to-even (torch.round)",
            "nibble_order": "high_nibble_first",
            "ternary_threshold": "0.5 * mean(|row|)",
        },
        "input": weights.tolist(),
        "int4": {
            "groups_per_row": groups,
            "padded_columns": packed_int4.shape[1] * 2,
            "packed": _hex(packed_int4.tolist()),
            "scale": scale_int4.tolist(),
            "codes": codes_int4.tolist(),
            "dequantized": rebuilt_int4.tolist(),
        },
        "ternary": {
            "padded_columns": packed_ternary.shape[1] * 4,
            "packed": _hex(packed_ternary.tolist()),
            "scale": scale_ternary.tolist(),
            "codes": codes_ternary.tolist(),
            "dequantized": rebuilt_ternary.tolist(),
        },
        "_measured": {
            "int4_max_abs_error": float((rebuilt_int4 - weights).abs().max()),
            "ternary_max_abs_error": float((rebuilt_ternary - weights).abs().max()),
            "int4_bytes": int(packed_int4.numel()),
            "ternary_bytes": int(packed_ternary.numel()),
        },
    }


def main(argv: list[str]) -> int:
    check = "--check" in argv
    payload = build_payload()
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    if check:
        if not FIXTURE.is_file():
            print(f"falta el fixture {FIXTURE}", file=sys.stderr)
            return 1
        current = FIXTURE.read_text(encoding="utf-8")
        if current != text:
            print(
                "el fixture de paridad NO coincide con lo que produce el algoritmo de Python:\n"
                "  regenera con: scripts/emit_quant_fixture.py\n"
                "  y revisa si el cambio de cuantización es intencionado.",
                file=sys.stderr,
            )
            return 1
        print(f"fixture de paridad al día: {FIXTURE.relative_to(ROOT)}")
        return 0

    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_text(text, encoding="utf-8")

    measured = payload["_measured"]
    assert isinstance(measured, dict)
    print(f"fixture: {FIXTURE.relative_to(ROOT)}")
    print(f"int4    error máximo de reconstrucción: {measured['int4_max_abs_error']:.6f}")
    print(f"ternary error máximo de reconstrucción: {measured['ternary_max_abs_error']:.6f}")
    print(f"int4    bytes: {measured['int4_bytes']} (desde {ROWS * COLUMNS} floats de 4 bytes)")
    print(f"ternary bytes: {measured['ternary_bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
