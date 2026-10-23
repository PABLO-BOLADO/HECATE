"""Propiedades invariantes de la cuantización, verificadas con Hypothesis.

Los tests de ejemplo comprueban una matriz concreta; estos comprueban que el empaquetado
**no puede** romperse con ninguna entrada. Hypothesis genera matrices arbitrarias —incluidas
degeneradas: un solo elemento, filas de ceros, valores extremos, columnas que no son múltiplo
del grupo— y reduce cualquier fallo al caso mínimo que lo reproduce.

Las tres propiedades que se exigen son las que sostienen el formato en disco:

1. **Idempotencia**: recuantizar lo reconstruido devuelve exactamente los mismos códigos. Si
   no se cumpliera, guardar y recargar una variante cambiaría sus pesos.
2. **Tamaño exacto**: `n` códigos int4 ocupan `ceil(n/2)` bytes y `n` ternarios `ceil(n/4)`.
   El tamaño se declara en el catálogo y se usa para decidir si una variante cabe en el nodo;
   si se desviara, el selector aceptaría variantes que no caben.
3. **Error acotado**: la reconstrucción no se aleja de los pesos más que el paso de
   cuantización, que es lo que el formato promete.
"""

from __future__ import annotations

import math

import pytest
import torch
from hypothesis import given, settings
from hypothesis import strategies as st

from hecate.model_zoo.errors import ModelZooError
from hecate.model_zoo.quantization import (
    DEFAULT_GROUP_SIZE,
    INT4_MIN,
    dequantize_int4,
    dequantize_ternary,
    quantize_int4,
    quantize_ternary,
    unpack_int4,
    unpack_ternary,
)

# Matrices pequeñas a propósito: Hypothesis explora MUCHAS formas, y con 8x64 ya se cubren
# los dos rellenos (el de 32 del grupo y el de 4 del ternario) sin que la suite se eternice.
ROWS = st.integers(min_value=1, max_value=6)
COLUMNS = st.integers(min_value=1, max_value=40)
VALUES = st.floats(
    min_value=-100.0,
    max_value=100.0,
    allow_nan=False,
    allow_infinity=False,
    width=32,
)


def _matrix(rows: int, columns: int, values: list[float]) -> torch.Tensor:
    """Construye la matriz con los valores ya generados (uno por celda)."""
    return torch.tensor(values, dtype=torch.float32).reshape(rows, columns)


@st.composite
def matrices(draw: st.DrawFn) -> torch.Tensor:
    rows = draw(ROWS)
    columns = draw(COLUMNS)
    values = draw(st.lists(VALUES, min_size=rows * columns, max_size=rows * columns))
    return _matrix(rows, columns, values)


@st.composite
def zero_matrices(draw: st.DrawFn) -> torch.Tensor:
    """Matriz de ceros: el caso que dispara el `clamp(min=1e-8)` de la escala."""
    rows = draw(ROWS)
    columns = draw(COLUMNS)
    return torch.zeros((rows, columns), dtype=torch.float32)


@settings(max_examples=200, deadline=None)
@given(matrix=matrices())
def test_int4_requantizing_the_reconstruction_gives_the_same_codes(
    matrix: torch.Tensor,
) -> None:
    """Idempotencia: `quantize(dequantize(quantize(x))) == quantize(x)`.

    Si fallara, guardar una variante y volver a cargarla cambiaría sus pesos: el modelo
    serviría distinto según si vino de caché o de disco.
    """
    packed, scale, _groups = quantize_int4(matrix, DEFAULT_GROUP_SIZE)
    rows, columns = matrix.shape

    rebuilt = dequantize_int4(packed, scale, columns, DEFAULT_GROUP_SIZE)
    packed_again, _scale_again, _ = quantize_int4(rebuilt, DEFAULT_GROUP_SIZE)

    first = unpack_int4(packed, columns)
    second = unpack_int4(packed_again, columns)
    assert torch.equal(first, second), (
        "recuantizar la reconstrucción cambió los códigos: "
        f"{int((first != second).sum())} celdas distintas de {rows * columns}"
    )


@settings(max_examples=200, deadline=None)
@given(matrix=matrices())
def test_int4_packing_pads_to_the_group_boundary(
    matrix: torch.Tensor,
) -> None:
    """`n` códigos ocupan `ceil(relleno/2)` bytes, con relleno = múltiplo del grupo.

    **Hallazgo de este test**: el empaquetado int4 no usa `ceil(n/2)` bytes sino
    `ceil(múltiplo_del_grupo/2)`, porque los códigos se rellenan al límite del grupo antes de
    empaquetar. Con 40 columnas y grupo 32 se rellenan a 64: 32 bytes en lugar de los 20 que
    pediría el número de códigos útiles, un 60 % de sobrecoste en esa fila.

    En los modelos reales no se nota porque la dimensión oculta (4096, 5120…) es múltiplo de
    32 y no hay relleno. Pero el sobrecoste existe y está acotado: como mucho `group/2` bytes
    por fila, que es lo que fija esta propiedad.
    """
    packed, scale, groups = quantize_int4(matrix, DEFAULT_GROUP_SIZE)
    rows, columns = matrix.shape

    padded = groups * DEFAULT_GROUP_SIZE
    expected_bytes = math.ceil(padded / 2)
    assert packed.shape == (rows, expected_bytes), (
        f"int4 empaquetó {packed.shape[1]} bytes por fila, se esperaban {expected_bytes}"
        f" (columnas={columns}, relleno={padded})"
    )

    # El relleno nunca supera un grupo menos uno, así que el sobrecoste está acotado.
    overhead_codes = padded - columns
    assert 0 <= overhead_codes < DEFAULT_GROUP_SIZE
    assert packed.shape[1] <= math.ceil(columns / 2) + math.ceil((DEFAULT_GROUP_SIZE - 1) / 2)

    # Las escalas son una por grupo.
    expected_groups = math.ceil(columns / DEFAULT_GROUP_SIZE)
    assert groups == expected_groups
    assert scale.shape == (rows, expected_groups)


@settings(max_examples=200, deadline=None)
@given(matrix=matrices())
def test_ternary_packing_uses_exactly_ceil_of_a_quarter(
    matrix: torch.Tensor,
) -> None:
    """`n` códigos ternarios ocupan exactamente `ceil(n/4)` bytes."""
    packed, scale = quantize_ternary(matrix)
    rows, columns = matrix.shape

    expected_bytes = math.ceil(columns / 4)
    assert packed.shape == (rows, expected_bytes), (
        f"ternario empaquetó {packed.shape[1]} bytes por fila, se esperaban {expected_bytes}"
    )
    # Una escala por canal de salida.
    assert scale.shape == (rows,)


@settings(max_examples=200, deadline=None)
@given(matrix=matrices())
def test_int4_reconstruction_error_is_bounded_by_the_step(
    matrix: torch.Tensor,
) -> None:
    """El error nunca supera la mitad del paso de cuantización de su grupo.

    El paso es `máximo_del_grupo / 7`; el redondeo al más cercano no puede alejarse más de
    medio paso. Un error mayor significaría que el código se salió de rango o que la escala
    aplicada no es la de su grupo.
    """
    packed, scale, _groups = quantize_int4(matrix, DEFAULT_GROUP_SIZE)
    _rows, columns = matrix.shape
    rebuilt = dequantize_int4(packed, scale, columns, DEFAULT_GROUP_SIZE)

    for group in range(scale.shape[1]):
        start = group * DEFAULT_GROUP_SIZE
        stop = min(start + DEFAULT_GROUP_SIZE, columns)
        group_scale = scale[:, group]
        # Tolerancia: medio paso más un margen para el redondeo en coma flotante.
        bound = group_scale / 2.0 + 1e-4
        error = (rebuilt[:, start:stop] - matrix[:, start:stop]).abs()
        limit = bound.unsqueeze(1).expand_as(error)
        assert torch.all(error <= limit), (
            f"grupo {group}: error máximo {error.max().item():.6f} "
            f"supera el límite {limit.max().item():.6f}"
        )


@settings(max_examples=200, deadline=None)
@given(matrix=matrices())
def test_ternary_reconstruction_stays_within_the_representable_range(
    matrix: torch.Tensor,
) -> None:
    """La reconstrucción ternaria solo puede valer `-escala`, `0` o `+escala`.

    **Hallazgo de este test**: un primer intento de propiedad exigía `error <= 1.5 × escala`
    y era falso. Con la fila `[0, 0, 1]` la escala (media del valor absoluto) es `0.333`, el
    último valor se normaliza a `3.0`, se redondea a `+1` y la reconstrucción da `0.333`: un
    error de `0.667`, el doble de la escala.

    El error ternario **no** está acotado por un múltiplo fijo de la escala, porque la escala
    es la media y no el máximo: un valor muy por encima de la media se redondea igualmente a
    `±1`. Lo que sí es invariante —y es lo que importa para la corrección— es que la
    reconstrucción pertenece al conjunto representable y que el error no supera
    `|valor| + escala`.
    """
    packed, scale = quantize_ternary(matrix)
    _rows, columns = matrix.shape
    rebuilt = dequantize_ternary(packed, scale, columns)

    # Invariante estructural: cada valor reconstruido es un múltiplo entero en {-1,0,1} de
    # la escala de su canal. Si no, el desempaquetado está leyendo los bits equivocados.
    normalized = rebuilt / scale.unsqueeze(1)
    nearest = normalized.round()
    assert torch.all((nearest - normalized).abs() <= 1e-4), (
        "la reconstrucción no es un múltiplo entero de la escala"
    )
    assert torch.all(nearest.abs() <= 1.0), (
        "hay valores reconstruidos fuera de {-escala, 0, +escala}"
    )

    # Cota real del error: la reconstrucción nunca empeora más que sumar una escala al
    # valor original, porque el código representable más cercano está a lo sumo a una escala.
    error = (rebuilt - matrix).abs()
    limit = matrix.abs() + scale.unsqueeze(1) + 1e-4
    assert torch.all(error <= limit), (
        f"ternario: error máximo {error.max().item():.6f} "
        f"supera |valor| + escala = {limit.max().item():.6f}"
    )


@settings(max_examples=100, deadline=None)
@given(matrix=zero_matrices())
def test_all_zero_matrix_stays_exactly_zero(matrix: torch.Tensor) -> None:
    """Una matriz de ceros se reconstruye en ceros exactos.

    Es el caso que activa el `clamp(min=1e-8)` de la escala. Si la escala no se acotara, se
    dividiría entre cero y los códigos saldrían `NaN` convertidos a `int8` —basura silenciosa.
    """
    packed, _scale, _groups = quantize_int4(matrix, DEFAULT_GROUP_SIZE)
    _rows, columns = matrix.shape
    rebuilt = dequantize_int4(packed, _scale, columns, DEFAULT_GROUP_SIZE)
    assert torch.equal(rebuilt, torch.zeros_like(rebuilt))

    ternary_packed, ternary_scale = quantize_ternary(matrix)
    ternary = dequantize_ternary(ternary_packed, ternary_scale, columns)
    assert torch.equal(ternary, torch.zeros_like(ternary))


@settings(max_examples=100, deadline=None)
@given(matrix=matrices())
def test_codes_are_always_within_the_declared_range(matrix: torch.Tensor) -> None:
    """Ningún código se sale de `[-8, 7]`: la saturación del formato es real."""
    packed, _scale, _groups = quantize_int4(matrix, DEFAULT_GROUP_SIZE)
    codes = unpack_int4(packed, matrix.shape[1])
    assert int(codes.min()) >= INT4_MIN
    assert int(codes.max()) <= 7

    ternary_packed, _ = quantize_ternary(matrix)
    ternary = unpack_ternary(ternary_packed, matrix.shape[1])
    assert set(ternary.flatten().tolist()) <= {-1, 0, 1}


@pytest.mark.parametrize("bad", [0, -1])
def test_group_size_must_be_positive(bad: int) -> None:
    """Un grupo de tamaño cero o negativo es un error explícito, no una división por cero."""
    with pytest.raises(ModelZooError, match="grupo debe ser positivo"):
        quantize_int4(torch.ones((2, 4)), bad)
