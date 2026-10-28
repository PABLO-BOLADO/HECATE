"""Fragmento de capas del transformer NCM, implementado con PyTorch.

Un *fragmento* es la unidad distribuible del modelo: un conjunto contiguo de bloques
transformer con sus pesos, capaz de recibir activaciones ``[tokens, d_model]`` y
devolver activaciones de la misma forma para el nodo siguiente del pipeline.

Este módulo es **plano de datos**: solo hace matemáticas de tensor. No abre sockets, no
sabe nada del clúster y no importa nada del plano de control. El worker en Rust lo
invoca por gRPC una vez por salto y por fragmento.

Elección de ``float32``: es el formato del contrato gRPC (`bytes` little-endian, 4
bytes por elemento). Los pesos se inicializan de forma determinista a partir de una
semilla para que dos nodos que carguen la misma configuración obtengan exactamente el
mismo fragmento, lo que permite comparar la ejecución distribuida con la local.
"""

from __future__ import annotations

import io
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import torch
from torch import Tensor, nn
from torch.nn import functional

if TYPE_CHECKING:
    from collections.abc import Mapping

DTYPE: Final[torch.dtype] = torch.float32
"""Tipo de coma flotante del plano de datos (contrato gRPC: `f32` little-endian)."""

STATE_FORMAT_VERSION: Final[int] = 1
"""Versión del formato de checkpoint; se valida al cargar."""


class FragmentError(ValueError):
    """Configuración o activaciones incompatibles con el fragmento."""


def _level_boundaries(num_blocks: int, levels: int) -> list[tuple[int, int]]:
    """Reparte ``num_blocks`` bloques en ``levels`` tramos contiguos lo más iguales posible.

    Los ``num_blocks % levels`` primeros tramos reciben un bloque extra, que es el reparto
    canónico: 7 bloques en 3 niveles dan 3-2-2, no 2-2-3 (el tramo más profundo se deja al
    final, que es donde el refinamiento vale más). Ningún tramo queda vacío porque
    ``levels <= num_blocks`` lo garantiza.

    Args:
        num_blocks: Bloques disponibles en el fragmento.
        levels: Tramos pedidos.

    Returns:
        Lista de ``(inicio, fin)`` con ``fin`` exclusivo.

    Raises:
        FragmentError: Si ``levels`` no está en ``[1, num_blocks]``.
    """
    if levels < 1:
        raise FragmentError(f"levels debe ser al menos 1, vale {levels}")
    if levels > num_blocks:
        raise FragmentError(
            f"levels={levels} supera los {num_blocks} bloques del fragmento: un nivel no puede "
            "ser una fracción de capa"
        )
    base, extra = divmod(num_blocks, levels)
    boundaries: list[tuple[int, int]] = []
    cursor = 0
    for index in range(levels):
        size = base + (1 if index < extra else 0)
        boundaries.append((cursor, cursor + size))
        cursor += size
    return boundaries


def _coerce_int(payload: Mapping[str, object], key: str, default: int | None = None) -> int:
    """Lee un entero del payload validando el tipo en tiempo de ejecución."""
    value = payload.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise FragmentError(f"campo {key!r} ausente o no numérico: {value!r}")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise FragmentError(f"campo {key!r} no es un entero válido: {value!r}") from exc


def _coerce_float(payload: Mapping[str, object], key: str, default: float) -> float:
    """Lee un flotante del payload validando el tipo en tiempo de ejecución."""
    value = payload.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise FragmentError(f"campo {key!r} ausente o no numérico: {value!r}")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise FragmentError(f"campo {key!r} no es un número válido: {value!r}") from exc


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
        if not math.isfinite(self.rms_eps) or self.rms_eps <= 0:
            raise FragmentError("rms_eps debe ser positivo y finito")

    @property
    def num_layers(self) -> int:
        """Número de bloques transformer del fragmento."""
        return self.layer_end - self.layer_start + 1

    @property
    def head_dim(self) -> int:
        """Dimensión de cada cabeza de atención."""
        return self.d_model // self.n_heads

    def to_dict(self) -> dict[str, float | int]:
        """Serializa la configuración a un diccionario plano."""
        return dict(asdict(self))

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> FragmentConfig:
        """Reconstruye la configuración desde un diccionario.

        Raises:
            FragmentError: Si faltan campos o los tipos no encajan.
        """
        return cls(
            d_model=_coerce_int(payload, "d_model"),
            n_heads=_coerce_int(payload, "n_heads"),
            d_ff=_coerce_int(payload, "d_ff"),
            layer_start=_coerce_int(payload, "layer_start"),
            layer_end=_coerce_int(payload, "layer_end"),
            seed=_coerce_int(payload, "seed", 1103),
            rms_eps=_coerce_float(payload, "rms_eps", 1e-6),
        )


class RMSNorm(nn.Module):
    """Normalización por raíz de la media cuadrática.

    ``y = x / sqrt(mean(x^2) + eps) * weight``
    """

    def __init__(self, d_model: int, eps: float = 1e-6) -> None:
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(d_model))

    def forward(self, hidden: Tensor) -> Tensor:
        """Normaliza la última dimensión escalando por ``weight``."""
        variance = hidden.pow(2).mean(dim=-1, keepdim=True)
        return hidden * torch.rsqrt(variance + self.eps) * self.weight


class NcmBlock(nn.Module):
    """Bloque transformer pre-norm: atención causal + SwiGLU, ambos con residual."""

    def __init__(self, config: FragmentConfig) -> None:
        super().__init__()
        self.n_heads = config.n_heads
        self.head_dim = config.head_dim
        self.d_model = config.d_model
        self.norm_attn = RMSNorm(config.d_model, config.rms_eps)
        self.qkv = nn.Linear(config.d_model, 3 * config.d_model, bias=False)
        self.out_proj = nn.Linear(config.d_model, config.d_model, bias=False)
        self.norm_ff = RMSNorm(config.d_model, config.rms_eps)
        self.gate = nn.Linear(config.d_model, config.d_ff, bias=False)
        self.up = nn.Linear(config.d_model, config.d_ff, bias=False)
        self.down = nn.Linear(config.d_ff, config.d_model, bias=False)

    def forward(self, hidden: Tensor) -> Tensor:
        """Aplica atención causal y SwiGLU sobre ``hidden`` de forma ``[B, T, D]``."""
        batch, tokens, _ = hidden.shape
        normed = self.norm_attn(hidden)
        qkv = self.qkv(normed).view(batch, tokens, 3, self.n_heads, self.head_dim)
        query, key, value = qkv.unbind(dim=2)
        query = query.transpose(1, 2)
        key = key.transpose(1, 2)
        value = value.transpose(1, 2)
        attended: Tensor = functional.scaled_dot_product_attention(
            query, key, value, is_causal=True, dropout_p=0.0
        )
        attended = attended.transpose(1, 2).reshape(batch, tokens, self.d_model)
        after_attention = hidden + self.out_proj(attended)
        gate: Tensor = functional.silu(self.gate(self.norm_ff(after_attention)))
        output: Tensor = after_attention + self.down(gate * self.up(self.norm_ff(after_attention)))
        return output


class NcmLayerFragment(nn.Module):
    """Fragmento ejecutable del modelo NCM.

    Args:
        config: Hiperparámetros y rango de capas del fragmento.
        device: Dispositivo de ejecución (``cpu``, ``cuda``...). Por defecto ``cpu``.

    Raises:
        FragmentError: Si la configuración es inconsistente.

    Example:
        >>> fragment = NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=1))
        >>> output = fragment(torch.zeros(2, 24))
        >>> tuple(output.shape)
        (2, 24)
    """

    def __init__(self, config: FragmentConfig | None = None, device: str = "cpu") -> None:
        super().__init__()
        self.config = config or FragmentConfig()
        self.device_name = device
        torch.manual_seed(self.config.seed)
        self.blocks = nn.ModuleList(NcmBlock(self.config) for _ in range(self.config.num_layers))
        self.to(device=device, dtype=DTYPE)
        self.eval()
        for parameter in self.parameters():
            parameter.requires_grad_(False)

    # ------------------------------------------------------------------ metadatos
    @property
    def d_model(self) -> int:
        """Dimensión esperada de las activaciones de entrada y salida."""
        return self.config.d_model

    @property
    def layer_start(self) -> int:
        """Primera capa global del fragmento."""
        return self.config.layer_start

    @property
    def layer_end(self) -> int:
        """Última capa global del fragmento (inclusive)."""
        return self.config.layer_end

    def __repr__(self) -> str:
        return (
            f"NcmLayerFragment(layers={self.layer_start}-{self.layer_end}, "
            f"d_model={self.d_model}, n_heads={self.config.n_heads}, "
            f"device={self.device_name})"
        )

    def checksum(self) -> float:
        """Suma de cuadrados de todos los parámetros (verificación de integridad barata)."""
        with torch.no_grad():
            return sum(float(parameter.pow(2).sum()) for parameter in self.parameters())

    # ------------------------------------------------------------------ ejecución
    def _prepare(self, activations: Tensor) -> tuple[Tensor, bool]:
        """Valida las activaciones y las normaliza a ``[batch, tokens, d_model]``.

        Returns:
            El tensor listo para ejecutar y si la entrada venía en 2-D, para poder aplanar
            la salida igual que llegó.

        Raises:
            FragmentError: Si el rango, la dimensión o el número de tokens no sirven.
        """
        if activations.dim() == 2:
            hidden = activations.unsqueeze(0)
            squeeze = True
        elif activations.dim() == 3:
            hidden = activations
            squeeze = False
        else:
            raise FragmentError(
                "se esperaba [tokens, d_model] o [batch, tokens, d_model], "
                f"llegó {tuple(activations.shape)}"
            )
        if hidden.shape[-1] != self.d_model:
            raise FragmentError(f"dimensión {hidden.shape[-1]} != d_model {self.d_model}")
        if hidden.shape[1] == 0:
            raise FragmentError("se necesita al menos un token")
        return hidden.to(device=self.device_name, dtype=DTYPE), squeeze

    @torch.no_grad()
    def forward(self, activations: Tensor) -> Tensor:
        """Ejecuta el fragmento sobre las activaciones.

        Args:
            activations: Tensor ``[tokens, d_model]`` o ``[batch, tokens, d_model]``.

        Returns:
            Tensor de la misma forma que la entrada.

        Raises:
            FragmentError: Si la forma o la dimensión no coinciden.
        """
        hidden, squeeze = self._prepare(activations)
        for block in self.blocks:
            hidden = block(hidden)
        return hidden.squeeze(0) if squeeze else hidden

    @torch.no_grad()
    def forward_levels(self, activations: Tensor, levels: int) -> tuple[Tensor, ...]:
        """Ejecuta sólo ``levels`` tramos del fragmento y devuelve la salida de cada tramo.

        Los ``num_layers`` bloques del fragmento se reparten en ``levels`` grupos contiguos lo
        más iguales posible y se devuelve el tensor de salida **después de cada grupo**. Es
        ejecución con profundidad incremental: sirve para que un nodo conteste barato con
        ``levels=1`` y afine con ``levels=num_layers`` sin repetir el cómputo desde cero.

        Qué es y qué no es:

        * **Es** cómputo real del transformer. Cada tensor devuelto es la activación que
          produciría :meth:`forward` truncado en ese punto, y el último coincide **bit a bit**
          con :meth:`forward` cuando ``levels == num_layers``.
        * **No es** la predicción de códigos por niveles de la NCM del paper. Aquí no hay
          cabezas de código, ni libros con granularidad distinta por nivel, ni *nested
          dropout*: sólo se corta la profundidad. La deuda está listada en
          ``docs/architecture/v2-scalability.md``; llamar «NCM» a esto sería el tipo de
          exageración que este repositorio documenta y evita.

        Args:
            activations: Tensor ``[tokens, d_model]`` o ``[batch, tokens, d_model]``.
            levels: Tramos a ejecutar, en ``[1, num_layers]``.

        Returns:
            Tupla de ``levels`` tensores, todos con la forma de la entrada.

        Raises:
            FragmentError: Si ``levels`` está fuera de rango o las activaciones no encajan.
        """
        boundaries = _level_boundaries(len(self.blocks), levels)
        hidden, squeeze = self._prepare(activations)
        partials: list[Tensor] = []
        for start, end in boundaries:
            for block in list(self.blocks)[start:end]:
                hidden = block(hidden)
            partials.append(hidden.squeeze(0) if squeeze else hidden)
        return tuple(partials)

    # ------------------------------------------------------------------ estado
    def save(self, path: str | Path) -> None:
        """Guarda configuración y pesos en un ``.pt`` con ``torch.save``."""
        payload = {
            "format": STATE_FORMAT_VERSION,
            "config": self.config.to_dict(),
            "state_dict": {key: value.cpu() for key, value in self.state_dict().items()},
        }
        torch.save(payload, path)

    @classmethod
    def load(cls, path: str | Path, device: str = "cpu") -> NcmLayerFragment:
        """Carga un fragmento guardado con :meth:`save`.

        Raises:
            FragmentError: Si el fichero no tiene el formato esperado.
        """
        try:
            payload = torch.load(path, map_location="cpu", weights_only=True)
        except (RuntimeError, OSError) as exc:
            raise FragmentError(f"checkpoint ilegible: {exc}") from exc
        return cls.from_payload(payload, device=device)

    @classmethod
    def from_payload(cls, payload: dict[str, object], device: str = "cpu") -> NcmLayerFragment:
        """Reconstruye el fragmento desde el diccionario de :meth:`save`.

        Raises:
            FragmentError: Si la versión o las claves no coinciden.
        """
        version = payload.get("format")
        if version != STATE_FORMAT_VERSION:
            raise FragmentError(
                f"versión de checkpoint {version!r} incompatible con {STATE_FORMAT_VERSION}"
            )
        config_payload = payload.get("config")
        if not isinstance(config_payload, dict):
            raise FragmentError("checkpoint sin configuración")
        state = payload.get("state_dict")
        if not isinstance(state, dict):
            raise FragmentError("checkpoint sin pesos")
        fragment = cls(FragmentConfig.from_dict(config_payload), device=device)
        try:
            fragment.load_state_dict(state)
        except RuntimeError as exc:
            raise FragmentError(f"pesos incompatibles: {exc}") from exc
        return fragment

    def to_bytes(self) -> bytes:
        """Serializa el fragmento a memoria (útil para transportarlo o hashearlo)."""
        buffer = io.BytesIO()
        torch.save(
            {
                "format": STATE_FORMAT_VERSION,
                "config": self.config.to_dict(),
                "state_dict": {key: value.cpu() for key, value in self.state_dict().items()},
            },
            buffer,
        )
        return buffer.getvalue()

    @classmethod
    def from_bytes(cls, payload: bytes, device: str = "cpu") -> NcmLayerFragment:
        """Reconstruye un fragmento serializado con :meth:`to_bytes`.

        Raises:
            FragmentError: Si el contenido no es un checkpoint válido.
        """
        try:
            state = torch.load(io.BytesIO(payload), map_location="cpu", weights_only=True)
        except (RuntimeError, OSError) as exc:
            raise FragmentError(f"checkpoint ilegible: {exc}") from exc
        return cls.from_payload(state, device=device)
