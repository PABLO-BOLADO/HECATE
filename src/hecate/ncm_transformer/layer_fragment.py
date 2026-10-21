"""HECATE · fragmento de capas del transformer NCM.

Un *fragmento* es la unidad distribuible del modelo: un conjunto contiguo de bloques
transformer con sus pesos, capaz de recibir activaciones ``[tokens, d_model]`` y
devolver activaciones de la misma forma para el nodo siguiente del pipeline.

La implementación es intencionadamente autocontenida (solo biblioteca estándar):

* RMSNorm pre-norm + atención causal multi-cabeza + SwiGLU, el mismo esqueleto que
  usan las NCM reales.
* Pesos inicializados de forma determinista a partir de una semilla, de modo que dos
  nodos que carguen la misma configuración obtienen exactamente el mismo fragmento.
* Serialización JSON del estado y empaquetado binario de activaciones para la red.
"""

from __future__ import annotations

import json
import math
import random
import sys
from array import array
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Final

Matrix = list[float]
"""Matriz aplanada en orden de filas (``rows * cols`` elementos)."""


class FragmentError(ValueError):
    """Configuración o activaciones incompatibles con el fragmento."""


@dataclass(frozen=True, slots=True)
class FragmentConfig:
    """Hiperparámetros de un fragmento NCM.

    Attributes:
        d_model: Dimensión del modelo (debe ser divisible por ``n_heads``).
        n_heads: Número de cabezas de atención.
        d_ff: Dimensión de la capa SwiGLU.
        layer_start: Primera capa global que cubre este fragmento (inclusive).
        layer_end: Última capa global que cubre este fragmento (inclusive).
        seed: Semilla de inicialización determinista.
        rms_eps: Epsilon numérico de RMSNorm.
    """

    d_model: int = 24
    n_heads: int = 4
    d_ff: int = 48
    layer_start: int = 0
    layer_end: int = 0
    seed: int = 1103
    rms_eps: float = 1e-6

    def __post_init__(self) -> None:
        if self.d_model <= 0 or self.d_ff <= 0 or self.n_heads <= 0:
            raise FragmentError("d_model, d_ff y n_heads deben ser positivos")
        if self.d_model % self.n_heads != 0:
            raise FragmentError("d_model debe ser divisible por n_heads")
        if self.layer_end < self.layer_start:
            raise FragmentError("layer_end no puede ser menor que layer_start")
        if self.rms_eps <= 0:
            raise FragmentError("rms_eps debe ser positivo")

    @property
    def num_layers(self) -> int:
        """Número de bloques transformer del fragmento."""
        return self.layer_end - self.layer_start + 1

    @property
    def head_dim(self) -> int:
        """Dimensión de cada cabeza de atención."""
        return self.d_model // self.n_heads


def _init_matrix(rng: random.Random, rows: int, cols: int, scale: float) -> Matrix:
    """Inicializa una matriz aplanada con distribución uniforme centrada en cero."""
    return [rng.uniform(-scale, scale) for _ in range(rows * cols)]


def _matvec(matrix: Sequence[float], rows: int, cols: int, vector: Sequence[float]) -> list[float]:
    """Multiplica una matriz aplanada ``(rows, cols)`` por un vector columna."""
    if len(vector) != cols:
        raise FragmentError(f"dimensión incompatible: vector {len(vector)} vs matriz {cols}")
    return [
        math.fsum(matrix[row * cols + col] * vector[col] for col in range(cols))
        for row in range(rows)
    ]


def _rms_norm(vector: Sequence[float], weight: Sequence[float], eps: float) -> list[float]:
    """RMSNorm: normaliza por la raíz de la media cuadrática y escala por ``weight``."""
    mean_square = math.fsum(value * value for value in vector) / len(vector)
    scale = 1.0 / math.sqrt(mean_square + eps)
    return [weight[index] * value * scale for index, value in enumerate(vector)]


def _silu(value: float) -> float:
    """SiLU/Swish numéricamente estable."""
    if value >= 0:
        return value / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return value * exp_value / (1.0 + exp_value)


def _softmax(scores: Sequence[float]) -> list[float]:
    """Softmax estable (resta el máximo antes de exponenciar)."""
    peak = max(scores)
    exps = [math.exp(score - peak) for score in scores]
    total = math.fsum(exps)
    return [value / total for value in exps]


class NcmLayerFragment:
    """Fragmento ejecutable de la red NCM.

    Args:
        config: Hiperparámetros y rango de capas del fragmento.

    Raises:
        FragmentError: Si la configuración es inconsistente.

    Example:
        >>> fragment = NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=1))
        >>> len(fragment.forward([[0.1] * 24, [0.2] * 24]))
        2
    """

    def __init__(self, config: FragmentConfig | None = None) -> None:
        self.config = config or FragmentConfig()
        rng = random.Random(self.config.seed)
        d_model, d_ff = self.config.d_model, self.config.d_ff
        proj_scale = 1.0 / math.sqrt(d_model)
        ff_scale = 1.0 / math.sqrt(d_ff)
        self._blocks: list[dict[str, Matrix]] = []
        for _ in range(self.config.num_layers):
            self._blocks.append(
                {
                    "ln1": [1.0] * d_model,
                    "wq": _init_matrix(rng, d_model, d_model, proj_scale),
                    "wk": _init_matrix(rng, d_model, d_model, proj_scale),
                    "wv": _init_matrix(rng, d_model, d_model, proj_scale),
                    "wo": _init_matrix(rng, d_model, d_model, proj_scale),
                    "ln2": [1.0] * d_model,
                    "w1": _init_matrix(rng, d_ff, d_model, proj_scale),
                    "w2": _init_matrix(rng, d_model, d_ff, ff_scale),
                    "w3": _init_matrix(rng, d_ff, d_model, proj_scale),
                }
            )

    # ------------------------------------------------------------------ metadatos
    @property
    def num_layers(self) -> int:
        """Número de capas que ejecuta el fragmento."""
        return len(self._blocks)

    @property
    def d_model(self) -> int:
        """Dimensión esperada de las activaciones de entrada y salida."""
        return self.config.d_model

    def __repr__(self) -> str:
        return (
            f"NcmLayerFragment(layers={self.config.layer_start}-{self.config.layer_end}, "
            f"d_model={self.d_model}, n_heads={self.config.n_heads})"
        )

    def checksum(self) -> float:
        """Suma de cuadrados de todos los pesos (verificación de integridad barata)."""
        return math.fsum(
            math.fsum(value * value for value in matrix)
            for block in self._blocks
            for matrix in block.values()
        )

    # ------------------------------------------------------------------ ejecución
    def forward(self, activations: Sequence[Sequence[float]]) -> list[list[float]]:
        """Ejecuta el fragmento sobre una secuencia de activaciones.

        Args:
            activations: Secuencia ``[tokens][d_model]``.

        Returns:
            Activaciones de salida con la misma forma.

        Raises:
            FragmentError: Si la secuencia está vacía o la dimensión no coincide.
        """
        if not activations:
            raise FragmentError("se necesita al menos un token")
        hidden = [list(token) for token in activations]
        for index, token in enumerate(hidden):
            if len(token) != self.d_model:
                raise FragmentError(
                    f"token {index}: dimensión {len(token)} != d_model {self.d_model}"
                )
        for block in self._blocks:
            hidden = self._block_forward(hidden, block)
        return hidden

    def _block_forward(
        self, hidden: list[list[float]], block: dict[str, Matrix]
    ) -> list[list[float]]:
        """Aplica pre-norm + atención + pre-norm + SwiGLU con residuales."""
        eps = self.config.rms_eps
        d_model = self.d_model
        normed = [_rms_norm(token, block["ln1"], eps) for token in hidden]
        attended = self._attention(normed, block)
        after_attention = [
            [hidden[t][d] + attended[t][d] for d in range(d_model)] for t in range(len(hidden))
        ]
        normed_2 = [_rms_norm(token, block["ln2"], eps) for token in after_attention]
        outputs: list[list[float]] = []
        for position, token in enumerate(after_attention):
            delta = self._mlp(normed_2[position], block)
            outputs.append([token[d] + delta[d] for d in range(d_model)])
        return outputs

    def _attention(
        self, hidden: Sequence[Sequence[float]], block: dict[str, Matrix]
    ) -> list[list[float]]:
        """Atención causal multi-cabeza seguida de proyección de salida."""
        d_model = self.d_model
        head_dim = self.config.head_dim
        n_heads = self.config.n_heads
        tokens = len(hidden)
        queries = [_matvec(block["wq"], d_model, d_model, token) for token in hidden]
        keys = [_matvec(block["wk"], d_model, d_model, token) for token in hidden]
        values = [_matvec(block["wv"], d_model, d_model, token) for token in hidden]
        scale = 1.0 / math.sqrt(head_dim)
        heads: list[list[list[float]]] = [
            [[0.0] * head_dim for _ in range(n_heads)] for _ in range(tokens)
        ]
        for position in range(tokens):
            for head in range(n_heads):
                start = head * head_dim
                stop = start + head_dim
                query = queries[position][start:stop]
                scores = [
                    math.fsum(query[d] * keys[source][start + d] for d in range(head_dim)) * scale
                    for source in range(position + 1)
                ]
                weights = _softmax(scores)
                for source in range(position + 1):
                    weight = weights[source]
                    for d in range(head_dim):
                        heads[position][head][d] += weight * values[source][start + d]
        flattened = [
            [component for head in heads[position] for component in head]
            for position in range(tokens)
        ]
        return [_matvec(block["wo"], d_model, d_model, vector) for vector in flattened]

    def _mlp(self, vector: Sequence[float], block: dict[str, Matrix]) -> list[float]:
        """Capa SwiGLU: ``w2(silu(w1 x) * w3 x)``."""
        gate = _matvec(block["w1"], self.config.d_ff, self.d_model, vector)
        up = _matvec(block["w3"], self.config.d_ff, self.d_model, vector)
        activated = [_silu(gate[i]) * up[i] for i in range(len(gate))]
        return _matvec(block["w2"], self.d_model, self.config.d_ff, activated)

    # ------------------------------------------------------------------ estado
    def state_dict(self) -> dict[str, list[float]]:
        """Estado plano del fragmento (clave ``block{i}.{matriz}`` → lista de floats)."""
        state: dict[str, list[float]] = {}
        for index, block in enumerate(self._blocks):
            for name, matrix in block.items():
                state[f"block{index}.{name}"] = list(matrix)
        return state

    def load_state_dict(self, state: dict[str, list[float]]) -> None:
        """Carga el estado validando que todas las formas coincidan.

        Raises:
            FragmentError: Si falta una clave o su longitud es incorrecta.
        """
        expected = self.state_dict()
        if set(state) != set(expected):
            missing = sorted(set(expected) - set(state))
            extra = sorted(set(state) - set(expected))
            raise FragmentError(f"estado incompatible: faltan {missing}, sobran {extra}")
        for key, target in expected.items():
            if len(state[key]) != len(target):
                raise FragmentError(f"{key}: {len(state[key])} valores != {len(target)} esperados")
            if not all(math.isfinite(value) for value in state[key]):
                raise FragmentError(f"{key}: contiene valores no finitos")
        for index, block in enumerate(self._blocks):
            for name in block:
                block[name] = list(state[f"block{index}.{name}"])

    def to_json(self, *, indent: int | None = None) -> str:
        """Serializa configuración y pesos a JSON (checkpoints portables)."""
        return json.dumps(
            {"config": asdict(self.config), "weights": self.state_dict()},
            indent=indent,
            sort_keys=True,
        )

    @classmethod
    def from_json(cls, payload: str) -> NcmLayerFragment:
        """Reconstruye un fragmento desde :meth:`to_json`.

        Raises:
            FragmentError: Si el JSON no contiene configuración o pesos válidos.
        """
        try:
            data = json.loads(payload)
            config = FragmentConfig(**data["config"])
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise FragmentError(f"checkpoint inválido: {exc}") from exc
        fragment = cls(config)
        fragment.load_state_dict(
            {key: [float(value) for value in values] for key, values in data["weights"].items()}
        )
        return fragment

    def save(self, path: str) -> None:
        """Guarda el fragmento en disco como JSON UTF-8."""
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.to_json())

    @classmethod
    def load(cls, path: str) -> NcmLayerFragment:
        """Carga un fragmento guardado con :meth:`save`."""
        with open(path, encoding="utf-8") as handle:
            return cls.from_json(handle.read())


def encode_activations(tokens: Sequence[Sequence[float]]) -> tuple[bytes, int, int]:
    """Empaqueta activaciones como ``float32`` big-endian para el transporte.

    Args:
        tokens: Secuencia ``[tokens][d_model]`` (todas las filas del mismo tamaño).

    Returns:
        ``(payload, filas, columnas)``.

    Raises:
        FragmentError: Si la secuencia está vacía o es irregular.
    """
    if not tokens:
        raise FragmentError("no hay activaciones que empaquetar")
    cols = len(tokens[0])
    if any(len(row) != cols for row in tokens):
        raise FragmentError("activaciones irregulares: todas las filas deben tener igual longitud")
    values = array("f", [component for row in tokens for component in row])
    if sys.byteorder == "little":
        values.byteswap()
    return values.tobytes(), len(tokens), cols


def decode_activations(payload: bytes, rows: int, cols: int) -> list[list[float]]:
    """Desempaqueta activaciones generadas por :func:`encode_activations`.

    Raises:
        FragmentError: Si el tamaño del payload no coincide con ``rows * cols``.
    """
    if rows <= 0 or cols <= 0:
        raise FragmentError("filas y columnas deben ser positivas")
    if len(payload) != rows * cols * 4:
        raise FragmentError(
            f"payload de {len(payload)} bytes incompatible con {rows}x{cols} float32"
        )
    values = array("f")
    values.frombytes(payload)
    if sys.byteorder == "little":
        values.byteswap()
    flat = values.tolist()
    return [flat[row * cols : (row + 1) * cols] for row in range(rows)]


DEFAULT_FRAGMENT_LAYERS: Final[int] = 1
"""Capas por defecto de un fragmento mínimo (útil en pruebas y nodos autónomos)."""
