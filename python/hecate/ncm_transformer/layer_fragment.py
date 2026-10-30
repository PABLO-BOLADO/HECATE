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
from typing import TYPE_CHECKING, Final, Protocol

import torch
from torch import Tensor, nn
from torch.nn import functional

if TYPE_CHECKING:
    from collections.abc import Mapping


class _CodeDecoder(Protocol):
    """Lo mínimo que :meth:`NcmCodeHead.generate_coarse_to_fine` necesita del tokenizador.

    Se declara como protocolo en vez de importar `NcmTokenizer` para no crear una dependencia
    del transformer hacia el tokenizador: el fragmento no debe saber que existe un libro de
    códigos, y el tokenizador no debe saber que existe un transformer. La cabeza es la única
    pieza que toca los dos, y lo hace a través de esta interfaz de una sola función.
    """

    def decode_levels(self, codes: Tensor, levels: int) -> Tensor:
        """Reconstruye tramas sumando los primeros ``levels`` niveles."""
        ...


class _TextDecoder(_CodeDecoder, Protocol):
    """Lo que hace falta para volver de una trama a texto: el decodificador más el inverso.

    Es un protocolo aparte de :class:`_CodeDecoder` a propósito. ``generate_coarse_to_fine``
    solo necesita reconstruir tramas y hay llamadores que pasan un decodificador mínimo; exigirles
    ``frames_to_text`` habría roto esa interfaz para no usarla.
    """

    def frames_to_text(self, frames: Tensor) -> str:
        """Convierte tramas normalizadas a ``[-1, 1]`` en texto UTF-8."""
        ...


DTYPE: Final[torch.dtype] = torch.float32
"""Tipo de coma flotante del plano de datos (contrato gRPC: `f32` little-endian)."""

STATE_FORMAT_VERSION: Final[int] = 1
"""Versión del formato de checkpoint; se valida al cargar."""

TEXT_RECOVERY_AT_DEFAULTS: Final[float] = 0.0083
"""Fracción de bytes que se recuperan exactos con los códigos **exactos** y la configuración
por omisión del tokenizador (`codebook_size=32`, `num_stages=3`, `frame_dim=16`).

Esta constante no es una promesa: es un **techo medido**. Está aquí para que quien lea
:meth:`NcmCodeHead.forward_and_decode` no crea que el texto que devuelve es legible, y para que
`tests/python/test_ncm_decode.py` falle si alguien cambia la capacidad y no actualiza la cifra.

Medido con `scripts/train_ncm_head.py` sobre `README.md` (2 010 tramas). Ver `docs/ncm.md` §5.
"""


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
        dropout: Probabilidad de descarte en la atención. ``0.0`` lo desactiva, que es el valor por
            omisión histórico: activarlo cambia el resultado de cualquier medida anterior.
    """

    d_model: int = 24
    n_heads: int = 4
    d_ff: int = 48
    layer_start: int = 0
    layer_end: int = 0
    seed: int = 1103
    rms_eps: float = 1e-6
    dropout: float = 0.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.dropout < 1.0:
            raise FragmentError(f"dropout debe estar en [0, 1), vale {self.dropout}")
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
        self.dropout = config.dropout
        self.norm_attn = RMSNorm(config.d_model, config.rms_eps)
        self.qkv = nn.Linear(config.d_model, 3 * config.d_model, bias=False)
        self.out_proj = nn.Linear(config.d_model, config.d_model, bias=False)
        self.norm_ff = RMSNorm(config.d_model, config.rms_eps)
        self.gate = nn.Linear(config.d_model, config.d_ff, bias=False)
        self.up = nn.Linear(config.d_model, config.d_ff, bias=False)
        self.down = nn.Linear(config.d_ff, config.d_model, bias=False)

    def forward(self, hidden: Tensor) -> Tensor:
        """Aplica atención causal y SwiGLU sobre ``hidden`` de forma ``[B, T, D]``.

        El dropout sólo actúa en modo entrenamiento: ``scaled_dot_product_attention`` ya lo ignora
        cuando el módulo está en ``eval``, así que la inferencia no cambia al activarlo.
        """
        batch, tokens, _ = hidden.shape
        normed = self.norm_attn(hidden)
        qkv = self.qkv(normed).view(batch, tokens, 3, self.n_heads, self.head_dim)
        query, key, value = qkv.unbind(dim=2)
        query = query.transpose(1, 2)
        key = key.transpose(1, 2)
        value = value.transpose(1, 2)
        attended: Tensor = functional.scaled_dot_product_attention(
            query, key, value, is_causal=True, dropout_p=self.dropout if self.training else 0.0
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

    def forward_depth(self, activations: Tensor, blocks: int) -> tuple[Tensor, ...]:
        """Ejecuta **sólo los ``blocks`` primeros bloques** y devuelve su salida tras cada uno.

        Esto sí ahorra cómputo: con ``blocks < num_layers`` el resto de bloques no se ejecuta.

        Qué es y qué no es:

        * **Es** una respuesta aproximada. La salida es la activación real del transformer
          truncado en el bloque ``blocks``, y no coincide con :meth:`forward` salvo cuando
          ``blocks == num_layers``. Quien la use tiene que publicar que es una aproximación.
        * **No es** lo mismo que :meth:`forward_levels`. Allí ``levels`` es la granularidad de
          los puntos de control y **siempre se ejecutan todos los bloques** (``levels=1`` tarda
          lo mismo que ``levels=num_layers``, sólo devuelve menos tensores). Aquí ``blocks`` es
          profundidad de verdad: menos bloques, menos cuentas.

        Args:
            activations: Tensor ``[tokens, d_model]`` o ``[batch, tokens, d_model]``.
            blocks: Bloques a ejecutar, en ``[1, num_layers]``.

        Returns:
            Tupla de ``blocks`` tensores, todos con la forma de la entrada; el último es la
            salida del fragmento truncado.

        Raises:
            FragmentError: Si ``blocks`` está fuera de rango o las activaciones no encajan.

        Example:
            >>> fragment = NcmLayerFragment(FragmentConfig(d_model=8, layer_end=3))
            >>> salida = fragment.forward_depth(torch.zeros(2, 8), 2)[-1]
            >>> salida.shape
            torch.Size([2, 8])
        """
        total = len(self.blocks)
        if blocks < 1:
            raise FragmentError(f"blocks debe ser al menos 1, vale {blocks}")
        if blocks > total:
            raise FragmentError(f"blocks no puede pasar de {total} (los bloques del fragmento)")
        hidden, squeeze = self._prepare(activations)
        partials: list[Tensor] = []
        for block in list(self.blocks)[:blocks]:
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


class FrameProjection(nn.Module):
    """Proyección fija de tramas del tokenizador al espacio ``d_model`` del fragmento.

    # Por qué existe

    El tokenizador NCM trabaja con tramas de `frame_dim` dimensiones (16 por defecto) y el
    fragmento transformer con activaciones de `d_model` (24 por defecto). **No hay puente entre
    los dos**: pasarle tramas a :meth:`NcmLayerFragment.forward` lanza `FragmentError` porque
    `16 != 24`. Esta clase es ese puente, y decir que hay que construirlo es parte de la
    descripción honesta del sistema: el tokenizador y el transformer no estaban conectados.

    # Qué es y qué no es

    * **Es** una matriz de proyección **congelada** y determinista, equivalente a la matriz de
      *embedding* de entrada que todo transformer tiene.
    * **No está entrenada.** En un transformer real esa matriz se aprende junto con el resto. Aquí
      el fragmento tiene los pesos congelados (`requires_grad_(False)`) y no hay corpus con
      supervisión para entrenarla, así que se inicializa con una semilla fija y se documenta como
      lo que es: un cambio de base arbitrario pero estable. Dos ejecuciones con la misma semilla
      dan la misma proyección, de modo que los experimentos son reproducibles.

    Args:
        frame_dim: Dimension de las tramas de entrada.
        d_model: Dimensión de salida esperada por el fragmento.
        seed: Semilla de inicialización.
        device: Dispositivo de ejecución.
    """

    def __init__(self, frame_dim: int, d_model: int, seed: int = 4242, device: str = "cpu") -> None:
        super().__init__()
        if frame_dim <= 0 or d_model <= 0:
            raise FragmentError("frame_dim y d_model deben ser positivos")
        generator = torch.Generator(device="cpu").manual_seed(seed)
        # Escalado 1/sqrt(frame_dim): mantiene la varianza de la salida en el mismo orden que la
        # entrada, que es lo que evita que RMSNorm reciba valores diez veces mayores.
        scale = 1.0 / math.sqrt(frame_dim)
        weight = torch.empty(d_model, frame_dim).uniform_(-1.0, 1.0, generator=generator) * scale
        self.projection = nn.Parameter(weight.to(device=device, dtype=DTYPE), requires_grad=False)
        self.frame_dim = frame_dim
        self.d_model = d_model

    @torch.no_grad()
    def forward(self, frames: Tensor) -> Tensor:
        """Proyecta ``[..., frame_dim]`` a ``[..., d_model]``.

        Raises:
            FragmentError: Si la última dimensión no es ``frame_dim`` o no hay elementos.
        """
        if frames.dim() < 1 or frames.shape[-1] != self.frame_dim:
            raise FragmentError(f"se esperaba [..., {self.frame_dim}], llegó {tuple(frames.shape)}")
        if frames.numel() == 0:
            raise FragmentError("no hay tramas que proyectar")
        return frames.to(device=self.projection.device, dtype=DTYPE) @ self.projection.T


@dataclass(frozen=True, slots=True)
class CodeHeadConfig:
    """Hiperparámetros de la cabeza de códigos.

    Attributes:
        d_model: Dimensión de las activaciones de entrada.
        codebook_size: Centroides por etapa del tokenizador.
        num_stages: Etapas del tokenizador (niveles a predecir).
        seed: Semilla de inicialización de la capa.
        nested_dropout: Probabilidad de descartar, durante el entrenamiento, el código del nivel
            anterior al calcular un nivel. ``0.0`` lo desactiva. Ver
            :class:`NcmConditionedCodeHead` para qué aprende el modelo con esto.
    """

    d_model: int = 24
    codebook_size: int = 32
    num_stages: int = 3
    seed: int = 31337
    nested_dropout: float = 0.0

    def __post_init__(self) -> None:
        if self.d_model <= 0 or self.codebook_size < 2 or self.num_stages <= 0:
            raise FragmentError("d_model, codebook_size y num_stages deben ser válidos")
        if not 0.0 <= self.nested_dropout <= 1.0:
            raise FragmentError(f"nested_dropout debe estar en [0, 1], vale {self.nested_dropout}")

    @property
    def num_classes(self) -> int:
        """Logits por trama: un bloque de ``codebook_size`` por etapa."""
        return self.codebook_size * self.num_stages

    def to_dict(self) -> dict[str, float | int]:
        """Serializa la configuración a un diccionario plano."""
        return {
            "d_model": self.d_model,
            "codebook_size": self.codebook_size,
            "num_stages": self.num_stages,
            "seed": self.seed,
            "nested_dropout": self.nested_dropout,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> CodeHeadConfig:
        """Reconstruye la configuración desde un diccionario.

        Raises:
            FragmentError: Si faltan campos o no son enteros.
        """
        return cls(
            d_model=_coerce_int(payload, "d_model"),
            codebook_size=_coerce_int(payload, "codebook_size"),
            num_stages=_coerce_int(payload, "num_stages"),
            seed=_coerce_int(payload, "seed", 31337),
            # Un checkpoint de la 1.4.0 no trae la clave; sin valor por defecto dejaría de cargar.
            nested_dropout=_coerce_float(payload, "nested_dropout", 0.0),
        )


class NcmCodeHead(nn.Module):
    """Cabeza lineal que predice los códigos del tokenizador desde activaciones.

    Una sola ``nn.Linear(d_model, codebook_size * num_stages)`` cuyos logits se reordenan a
    ``[..., num_stages, codebook_size]``: cada etapa es una clasificación independiente sobre la
    misma activación, no una cadena.

    # Qué es y qué no es

    * **Es** un predictor entrenable de verdad: se ajusta con entropía cruzada contra los códigos
      que produce `NcmTokenizer.encode_frames` para el mismo texto. Mide precisión por etapa sobre
      tramas **no vistas** durante el entrenamiento (`scripts/train_ncm_head.py`).
    * **Es** un sondeo lineal del fragmento: si acierta, dice que la información del código de
      cuantización es recuperable de la activación; si falla, dice que no lo es.
    * **No es** la NCM del paper. Faltan las tres piezas que la definen: libros con granularidad
      **distinta** por nivel, *nested dropout* durante el entrenamiento y predicción
      **condicionada** del nivel siguiente. Aquí los tres niveles se predicen **en paralelo**
      desde la misma activación; lo único progresivo es la reconstrucción, que suma centroides
      nivel a nivel (`generate_coarse_to_fine`).
    * **No** sustituye al tokenizador. El tokenizador calcula los códigos en forma cerrada
      (`argmin` de la distancia al libro); esta cabeza los aproxima a partir de la activación. Si
      se quiere el código exacto de una trama, se usa el tokenizador.

    Args:
        config: Hiperparámetros de la cabeza.
        device: Dispositivo de ejecución.
    """

    def __init__(self, config: CodeHeadConfig | None = None, device: str = "cpu") -> None:
        super().__init__()
        self.config = config or CodeHeadConfig()
        self.device_name = device
        torch.manual_seed(self.config.seed)
        self.projection = nn.Linear(self.config.d_model, self.config.num_classes)
        self.to(device=device, dtype=DTYPE)

    # ------------------------------------------------------------------ metadatos
    @property
    def num_stages(self) -> int:
        """Niveles que predice."""
        return self.config.num_stages

    @property
    def codebook_size(self) -> int:
        """Clases por nivel."""
        return self.config.codebook_size

    def __repr__(self) -> str:
        return (
            f"NcmCodeHead(d_model={self.config.d_model}, stages={self.config.num_stages}, "
            f"codebook={self.config.codebook_size})"
        )

    # ------------------------------------------------------------------ ejecución
    def forward(self, activations: Tensor) -> Tensor:
        """Logits con forma ``[..., num_stages, codebook_size]``.

        Raises:
            FragmentError: Si la última dimensión no es ``d_model`` o no hay elementos.
        """
        if activations.dim() < 1 or activations.shape[-1] != self.config.d_model:
            raise FragmentError(
                f"se esperaba [..., {self.config.d_model}], llegó {tuple(activations.shape)}"
            )
        if activations.numel() == 0:
            raise FragmentError("no hay activaciones que clasificar")
        flat: Tensor = self.projection(activations.to(device=self.device_name, dtype=DTYPE))
        return flat.reshape(*flat.shape[:-1], self.config.num_stages, self.config.codebook_size)

    @torch.no_grad()
    def predict(self, activations: Tensor) -> Tensor:
        """Códigos predichos ``[..., num_stages]``, en el rango del libro del tokenizador."""
        return self.forward(activations).argmax(dim=-1)

    @torch.no_grad()
    def generate_coarse_to_fine(
        self, activations: Tensor, tokenizer: _CodeDecoder, levels: int | None = None
    ) -> list[Tensor]:
        """Predice códigos y reconstruye tramas sumando niveles de forma progresiva.

        # La distinción que importa

        Los códigos de **todos** los niveles se predicen en paralelo, de una sola pasada: la
        cabeza ve la activación una vez y emite los ``num_stages`` bloques de logits. Lo que es
        grueso→fino es la **reconstrucción**: con un nivel se obtiene la aproximación más basta
        (un centroide por trama) y cada nivel extra suma el centroide de su etapa, que es el
        residuo que la anterior dejó sin explicar.

        Llamarlo generación coarse-to-fine sin decir esto sería vender una mecánica que no
        existe: en la NCM del paper cada nivel se predice **condicionado** al anterior. Aquí no.

        Args:
            activations: Activaciones ``[N, d_model]`` o ``[B, N, d_model]`` del fragmento.
            tokenizer: Tokenizador con ``decode_levels``; se usa sólo su decodificador.
            levels: Niveles a reconstruir. Por defecto, todos.

        Returns:
            Lista de ``levels`` tensores, uno por nivel acumulado: el primero usa un nivel, el
            segundo dos, etc. La forma es la de la entrada sin la última dimensión más
            ``frame_dim``.

        Raises:
            FragmentError: Si ``levels`` está fuera de ``[1, num_stages]``.
        """
        total = self.config.num_stages if levels is None else levels
        if not 1 <= total <= self.config.num_stages:
            raise FragmentError(f"levels debe estar en [1, {self.config.num_stages}], vale {total}")
        codes = self.predict(activations)
        if codes.dim() == 3:
            batch, tokens, stages = codes.shape
            flat = codes.reshape(batch * tokens, stages)
            batched: list[Tensor] = []
            for level in range(1, total + 1):
                decoded = tokenizer.decode_levels(flat, level)
                batched.append(decoded.reshape(batch, tokens, decoded.shape[-1]))
            return batched
        if codes.dim() != 2:
            raise FragmentError(f"se esperaban códigos [N, stages], llegó {tuple(codes.shape)}")
        return [tokenizer.decode_levels(codes, level) for level in range(1, total + 1)]

    @torch.no_grad()
    def forward_and_decode(
        self,
        activations: Tensor,
        tokenizer: _TextDecoder,
        levels: int | None = None,
    ) -> str:
        """Predice códigos desde activaciones y los devuelve **como texto**.

        Es la composición que faltaba para que el plano de datos pueda contestar algo distinto
        de una matriz de `float32`: :meth:`generate_coarse_to_fine` da tramas y
        ``tokenizer.frames_to_text`` las convierte en UTF-8.

        # Lo que devuelve, y por qué el docstring insiste

        **Con la configuración por omisión del tokenizador, el texto que sale no es legible.**
        No es un fallo de este método: es el techo del cuantizador. Con los códigos *exactos*
        —es decir, con una cabeza perfecta— sólo el **0,83 %** de los bytes se recuperan
        exactos, porque `codebook_size=32` con tres etapas no tiene capacidad para representar
        256 niveles por byte. La constante :data:`TEXT_RECOVERY_AT_DEFAULTS` guarda esa medida.

        El techo sube rápido con la capacidad, y está medido: `K=512` con 4 etapas recupera el
        **13,3 %** de los bytes y `K=2048` con 4 etapas el **25,8 %**. Ver `docs/ncm.md` §5.

        Es decir: este método es **el camino** para que la NCM genere texto, y todavía **no** un
        generador de texto. Llamarlo generación y dejar que el nombre haga el trabajo sería el
        tipo de exageración que este repositorio evita.

        Args:
            activations: Activaciones ``[N, d_model]`` o ``[B, N, d_model]`` del fragmento.
            tokenizer: Tokenizador; se usan ``decode_levels`` y ``frames_to_text``.
            levels: Niveles a acumular en la reconstrucción. Por omisión, todos.

        Returns:
            El texto reconstruido. Con varias ventanas de batch se concatenan en orden.

        Raises:
            FragmentError: Si ``levels`` está fuera de rango o las activaciones están vacías.
        """
        tramas = self.generate_coarse_to_fine(activations, tokenizer, levels)[-1]
        if tramas.dim() <= 2:
            return tokenizer.frames_to_text(tramas)
        # Batch: una ventana por elemento, concatenadas en orden. El texto de cada ventana se
        # decodifica por separado porque `frames_to_text` corta los ceros de relleno del final, y
        # pegarlas antes de decodificar perdería esa frontera.
        return "".join(tokenizer.frames_to_text(ventana) for ventana in tramas)

    # ------------------------------------------------------------------ estado
    def save(self, path: str | Path) -> None:
        """Guarda configuración y pesos de la cabeza."""
        torch.save(
            {
                "format": STATE_FORMAT_VERSION,
                "config": self.config.to_dict(),
                "state_dict": {key: value.cpu() for key, value in self.state_dict().items()},
            },
            path,
        )

    @classmethod
    def load(cls, path: str | Path, device: str = "cpu") -> NcmCodeHead:
        """Carga una cabeza guardada con :meth:`save`.

        Raises:
            FragmentError: Si el fichero no tiene el formato esperado.
        """
        try:
            payload = torch.load(path, map_location="cpu", weights_only=True)
        except (RuntimeError, OSError) as exc:
            raise FragmentError(f"checkpoint ilegible: {exc}") from exc
        if payload.get("format") != STATE_FORMAT_VERSION:
            raise FragmentError(f"versión de checkpoint {payload.get('format')!r} incompatible")
        config_payload = payload.get("config")
        if not isinstance(config_payload, dict):
            raise FragmentError("checkpoint sin configuración")
        state = payload.get("state_dict")
        if not isinstance(state, dict):
            raise FragmentError("checkpoint sin pesos")
        head = cls(CodeHeadConfig.from_dict(config_payload), device=device)
        try:
            head.load_state_dict(state)
        except RuntimeError as exc:
            raise FragmentError(f"pesos incompatibles: {exc}") from exc
        return head


class NcmConditionedCodeHead(nn.Module):
    """Cabeza de códigos con predicción **condicionada** nivel a nivel.

    # Qué cambia respecto a :class:`NcmCodeHead`

    ``NcmCodeHead`` predice los ``num_stages`` bloques de logits de una sola pasada: cada nivel
    ve la misma activación y nada más. Esta cabeza encadena:

    ```text
    nivel 0:  activación                              -> código 0
    nivel 1:  activación ‖ embedding(código 0)        -> código 1
    nivel 2:  activación ‖ embedding(código 1)        -> código 2
    ```

    donde ``‖`` es concatenación. El nivel ``n`` sólo puede calcularse cuando se conoce el código
    ``n - 1``, así que la predicción es **secuencial por construcción**, no por convenio: el
    tensor de entrada del nivel ``n`` mide ``2 * d_model`` y su segunda mitad es el embedding del
    código anterior.

    Esto es lo que la NCM del paper llama predicción condicionada, y es la pieza que faltaba para
    poder llamar coarse-to-fine a la generación.

    # Lo que es paralelo y lo que es secuencial (para no confundir las dos cosas)

    La secuencialidad de esta clase es **entre niveles**, no **dentro** de un nivel. Dentro de un
    nivel ya era paralelo antes de esta clase y sigue siéndolo: :meth:`level_logits` recibe
    ``[..., d_model]`` y devuelve ``[..., codebook_size]`` en **una sola** multiplicación de
    matrices, así que los códigos de todos los tokens de un nivel salen de una pasada. Lo que la
    cadena impone es que el nivel ``n + 1`` no empiece hasta conocer una representación del nivel
    ``n``, que es lo que pide el paper al describir la predicción condicionada.

    # Nested dropout

    Cuando ``config.nested_dropout > 0`` y el módulo está en modo entrenamiento, en
    :meth:`forward_teacher` el condicionamiento de un nivel se sustituye —con esa probabilidad y
    **por muestra**— por un vector nulo aprendido. Es la pieza que el paper pide y que hasta
    ``v1.4.0`` faltaba: sin ella el modelo nunca ve un prefijo incompleto y no aprende a generar
    con menos niveles de los que tiene. Con ella, truncar la cadena en el nivel ``k`` deja de ser
    una entrada que el modelo no ha visto nunca.

    El vector nulo es un ``nn.Parameter`` propio y no ceros: cero es un embedding legítimo del
    código ``0``, así que usarlo como «no hay condicionamiento» haría que las dos situaciones
    fueran indistinguibles para el modelo.

    # Lo que esta clase NO hace todavía (deuda declarada, no disimulada)

    * **Los pesos de condicionamiento no están entrenados.** ``scripts/train_ncm_head.py`` ajusta
      la cabeza lineal en paralelo contra los códigos del tokenizador, y esa cabeza es
      :class:`NcmCodeHead`. No existen todavía pares (activación, códigos por nivel) generados con
      el esquema condicionado, así que el ``nn.Embedding`` y los cabezales por nivel se quedan con
      su inicialización determinista. La mecánica es real y está probada; la calidad de la
      predicción no está medida. Se dice aquí en vez de dejar que un número inventado lo oculte.
    * **Sesgo de exposición.** En inferencia el nivel ``n`` consume el código *predicho* en
      ``n - 1``; en entrenamiento hay que consumir el código *verdadero* (teacher forcing) o la
      cadena aprende a corregir sus propios errores sin haberlos visto nunca. Por eso existe
      :meth:`forward_teacher`: es el camino que debe usar el entrenamiento, y el que permite que
      el gradiente llegue al embedding.
    * **Libros con granularidad distinta por nivel.** Los tres niveles usan el mismo
      ``codebook_size``. En el paper cada nivel tiene su granularidad; el tokenizador de este
      repositorio ya la varía por etapa, pero la cabeza no la conoce.

    Args:
        config: Hiperparámetros de la cabeza, compartidos con :class:`NcmCodeHead`.
        device: Dispositivo de ejecución.
    """

    def __init__(self, config: CodeHeadConfig | None = None, device: str = "cpu") -> None:
        super().__init__()
        self.config = config or CodeHeadConfig()
        self.device_name = device
        torch.manual_seed(self.config.seed)
        # TODO: ajustar estos pesos cuando existan pares (activación, códigos por nivel)  # noqa: TD002, TD003, FIX002
        # generados con el esquema condicionado. Mientras no los haya, el embedding y los
        # cabezales por nivel conservan la inicialización determinista: la mecánica está
        # probada, la calidad de la predicción no está medida. La deuda se registra en
        # `STATUS.md` §4 y no en un gestor de incidencias externo, que es lo que exigen
        # TD002/TD003; de ahí el `noqa` explícito en esa línea.
        self.code_embedding = nn.Embedding(self.config.codebook_size, self.config.d_model)
        # Vector de «sin condicionamiento», aprendido. No son ceros a propósito: cero es un
        # embedding legítimo del código 0 y mezclar ambos haría indistinguibles dos situaciones
        # que significan cosas distintas.
        self.null_conditioning = nn.Parameter(
            torch.zeros(self.config.d_model, dtype=DTYPE, device=device)
        )
        self.level_heads = nn.ModuleList(
            nn.Linear(
                self.config.d_model if level == 0 else 2 * self.config.d_model,
                self.config.codebook_size,
            )
            for level in range(self.config.num_stages)
        )
        self.to(device=device, dtype=DTYPE)

    # ------------------------------------------------------------------ metadatos
    @property
    def num_stages(self) -> int:
        """Niveles que predice."""
        return self.config.num_stages

    @property
    def codebook_size(self) -> int:
        """Clases por nivel."""
        return self.config.codebook_size

    def __repr__(self) -> str:
        return (
            f"NcmConditionedCodeHead(d_model={self.config.d_model}, "
            f"stages={self.config.num_stages}, codebook={self.config.codebook_size})"
        )

    # ------------------------------------------------------------------ ejecución
    def _check(self, activations: Tensor) -> Tensor:
        """Valida la entrada y la mueve al dispositivo y tipo del módulo.

        Raises:
            FragmentError: Si la última dimensión no es ``d_model`` o no hay elementos.
        """
        if activations.dim() < 1 or activations.shape[-1] != self.config.d_model:
            raise FragmentError(
                f"se esperaba [..., {self.config.d_model}], llegó {tuple(activations.shape)}"
            )
        if activations.numel() == 0:
            raise FragmentError("no hay activaciones que clasificar")
        return activations.to(device=self.device_name, dtype=DTYPE)

    def level_logits(self, activations: Tensor, level: int, previous: Tensor | None) -> Tensor:
        """Logits de un nivel, condicionados al código del nivel anterior.

        Args:
            activations: Activaciones ``[..., d_model]``.
            level: Índice del nivel, en ``[0, num_stages)``.
            previous: Códigos del nivel ``level - 1`` con forma ``[...]``. Debe ser ``None``
                sólo para ``level == 0``.

        Returns:
            Logits con forma ``[..., codebook_size]``.

        Raises:
            FragmentError: Si ``level`` está fuera de rango o ``previous`` no cuadra con él.
        """
        if not 0 <= level < self.config.num_stages:
            raise FragmentError(f"level debe estar en [0, {self.config.num_stages}), vale {level}")
        flat = self._check(activations)
        head = self.level_heads[level]
        if level == 0:
            if previous is not None:
                raise FragmentError("el nivel 0 no se condiciona a ningún código")
            sin_condicionar: Tensor = head(flat).to(dtype=DTYPE)
            return sin_condicionar
        if previous is None:
            raise FragmentError(f"el nivel {level} necesita el código del nivel {level - 1}")
        if previous.shape != flat.shape[:-1]:
            raise FragmentError(
                f"previous debe tener forma {tuple(flat.shape[:-1])}, llegó {tuple(previous.shape)}"
            )
        embedded = self._conditioning(previous.to(device=self.device_name))
        return self._apply_head(flat, level, embedded)

    def _apply_head(self, flat: Tensor, level: int, conditioning: Tensor | None) -> Tensor:
        """Aplica el cabezal del nivel a una activación ya validada y un condicionamiento dado.

        Existe para que el condicionamiento pueda venir del embedding de un código (inferencia) o
        del mismo embedding sustituido por el vector nulo (*nested dropout*), sin duplicar la
        comprobación de formas ni la concatenación.

        Args:
            flat: Activaciones ``[..., d_model]`` ya validadas y convertidas.
            level: Nivel cuyo cabezal se aplica.
            conditioning: Vector ``[..., d_model]`` que se concatena, o ``None`` para el nivel 0.

        Returns:
            Logits ``[..., codebook_size]``.
        """
        head = self.level_heads[level]
        if conditioning is None:
            sin_condicionar: Tensor = head(flat).to(dtype=DTYPE)
            return sin_condicionar
        concatenated = torch.cat((flat, conditioning.to(dtype=DTYPE)), dim=-1)
        condicionado: Tensor = head(concatenated).to(dtype=DTYPE)
        return condicionado

    def _conditioning(self, codes: Tensor, drop: Tensor | None = None) -> Tensor:
        """Embedding de los códigos, sustituido por el vector nulo donde ``drop`` lo pida.

        Args:
            codes: Códigos ``[...]`` en el rango del libro.
            drop: Máscara booleana ``[...]``; ``True`` significa «descarta este condicionamiento».

        Returns:
            Tensor ``[..., d_model]`` con el embedding de cada código o el vector nulo.
        """
        embedded = self.code_embedding(codes.to(device=self.device_name))
        if drop is None:
            sin_descarte: Tensor = embedded.to(dtype=DTYPE)
            return sin_descarte
        nulo = self.null_conditioning.to(dtype=DTYPE).expand_as(embedded)
        sustituido: Tensor = torch.where(drop.unsqueeze(-1), nulo, embedded).to(dtype=DTYPE)
        return sustituido

    def _nested_mask(self, shape: torch.Size) -> Tensor:
        """Máscara de descarte por muestra para un nivel.

        Se sortea por muestra y no por lote: con un lote entero compartiendo máscara, el modelo
        nunca vería la combinación «esta muestra con prefijo, aquella sin él» en la misma pasada,
        que es justo la variedad que hace útil al *nested dropout*.

        Args:
            shape: Forma de los códigos del nivel anterior (``[...]``).

        Returns:
            Booleano de la misma forma.
        """
        probabilidad = self.config.nested_dropout
        if probabilidad <= 0.0 or not self.training:
            return torch.zeros(shape, dtype=torch.bool, device=self.device_name)
        azar = torch.rand(shape, device=self.device_name)
        return azar < probabilidad

    def forward_teacher(self, activations: Tensor, teacher_codes: Tensor) -> Tensor:
        """Logits de todos los niveles usando los códigos **verdaderos** como condicionamiento.

        Es el camino de entrenamiento: no hay ``argmax`` intermedio, así que el gradiente
        atraviesa el embedding y la cadena se ajusta con los códigos reales en lugar de con sus
        propias predicciones.

        Con ``config.nested_dropout > 0`` y el módulo en modo entrenamiento, el condicionamiento
        de cada nivel se sustituye por el vector nulo en una fracción de las muestras. Así el
        nivel aprende a predecir también cuando el prefijo no está completo, que es lo que
        permite truncar la cadena en inferencia sin que el modelo vea una entrada nueva.

        Args:
            activations: Activaciones ``[..., d_model]``.
            teacher_codes: Códigos verdaderos ``[..., num_stages]`` en el rango del libro.

        Returns:
            Logits con forma ``[..., num_stages, codebook_size]``.

        Raises:
            FragmentError: Si ``teacher_codes`` no tiene la forma esperada.
        """
        flat = self._check(activations)
        expected = (*flat.shape[:-1], self.config.num_stages)
        if tuple(teacher_codes.shape) != expected:
            raise FragmentError(
                f"teacher_codes debe tener forma {expected}, llegó {tuple(teacher_codes.shape)}"
            )
        if teacher_codes.numel() > 0:
            lowest = int(teacher_codes.min())
            highest = int(teacher_codes.max())
            if lowest < 0 or highest >= self.config.codebook_size:
                raise FragmentError(
                    f"teacher_codes fuera del libro [0, {self.config.codebook_size}): "
                    f"mínimo {lowest}, máximo {highest}"
                )
        logits: list[Tensor] = [self._apply_head(flat, 0, None)]
        for level in range(1, self.config.num_stages):
            condicion = teacher_codes[..., level - 1].to(device=self.device_name)
            condicionado = self._conditioning(condicion, self._nested_mask(condicion.shape))
            logits.append(self._apply_head(flat, level, condicionado))
        return torch.stack(logits, dim=-2)

    @torch.no_grad()
    def predict_steps(self, activations: Tensor) -> list[Tensor]:
        """Códigos por nivel, calculados **en orden** y realimentando el anterior.

        Args:
            activations: Activaciones ``[..., d_model]``.

        Returns:
            Lista de ``num_stages`` tensores ``[...]`` con los códigos de cada nivel.

        Raises:
            FragmentError: Si la entrada no es válida (la propaga :meth:`level_logits`).
        """
        flat = self._check(activations)
        codes: list[Tensor] = []
        previous: Tensor | None = None
        for level in range(self.config.num_stages):
            logits = self.level_logits(flat, level, previous)
            previous = logits.argmax(dim=-1)
            codes.append(previous)
        return codes

    def forward(self, activations: Tensor) -> Tensor:
        """Logits ``[..., num_stages, codebook_size]`` de la cadena en inferencia.

        Cada nivel consume el código **predicho** del anterior, que es lo que hará en producción.
        Para entrenar se usa :meth:`forward_teacher`.

        Args:
            activations: Activaciones ``[..., d_model]``.

        Returns:
            Logits con forma ``[..., num_stages, codebook_size]``.

        Raises:
            FragmentError: Si la entrada no es válida (la propaga :meth:`level_logits`).
        """
        flat = self._check(activations)
        logits: list[Tensor] = []
        previous: Tensor | None = None
        for level in range(self.config.num_stages):
            current = self.level_logits(flat, level, previous)
            previous = current.detach().argmax(dim=-1)
            logits.append(current)
        return torch.stack(logits, dim=-2)

    @torch.no_grad()
    def predict(self, activations: Tensor) -> Tensor:
        """Códigos predichos ``[..., num_stages]``, apilados en el orden de los niveles."""
        return torch.stack(self.predict_steps(activations), dim=-1)

    @torch.no_grad()
    def generate_coarse_to_fine(
        self, activations: Tensor, tokenizer: _CodeDecoder, levels: int | None = None
    ) -> list[Tensor]:
        """Predice la cadena y reconstruye tramas sumando niveles de forma progresiva.

        A diferencia de la versión paralela, aquí la reconstrucción **no** puede adelantarse a la
        predicción: el código de cada nivel depende del anterior, así que no existe una pasada
        única de la que salgan los tres.

        Args:
            activations: Activaciones ``[N, d_model]`` o ``[B, N, d_model]`` del fragmento.
            tokenizer: Tokenizador con ``decode_levels``; se usa sólo su decodificador.
            levels: Niveles a reconstruir. Por defecto, todos.

        Returns:
            Lista de ``levels`` tensores, uno por nivel acumulado.

        Raises:
            FragmentError: Si ``levels`` está fuera de ``[1, num_stages]``.
        """
        total = self.config.num_stages if levels is None else levels
        if not 1 <= total <= self.config.num_stages:
            raise FragmentError(f"levels debe estar en [1, {self.config.num_stages}], vale {total}")
        codes = torch.stack(self.predict_steps(activations), dim=-1)
        if codes.dim() == 3:
            batch, tokens, stages = codes.shape
            flat = codes.reshape(batch * tokens, stages)
            batched: list[Tensor] = []
            for level in range(1, total + 1):
                decoded = tokenizer.decode_levels(flat, level)
                batched.append(decoded.reshape(batch, tokens, decoded.shape[-1]))
            return batched
        if codes.dim() != 2:
            raise FragmentError(f"se esperaban códigos [N, stages], llegó {tuple(codes.shape)}")
        return [tokenizer.decode_levels(codes, level) for level in range(1, total + 1)]

    @torch.no_grad()
    def forward_and_decode(
        self,
        activations: Tensor,
        tokenizer: _TextDecoder,
        levels: int | None = None,
    ) -> str:
        """Predice la cadena de códigos desde activaciones y los devuelve **como texto**.

        Igual que :meth:`NcmCodeHead.forward_and_decode` en el contrato, y distinto en la
        mecánica: aquí el código de cada nivel se predice **condicionado** al anterior, así que
        no existe una pasada única de la que salgan todos.

        El aviso del otro método vale palabra por palabra: **con la configuración por omisión
        del tokenizador el texto no es legible**, porque el techo está en el cuantizador
        (:data:`TEXT_RECOVERY_AT_DEFAULTS`) y no en la cabeza. Ver `docs/ncm.md` §5.

        Args:
            activations: Activaciones ``[N, d_model]`` o ``[B, N, d_model]`` del fragmento.
            tokenizer: Tokenizador; se usan ``decode_levels`` y ``frames_to_text``.
            levels: Niveles a acumular en la reconstrucción. Por omisión, todos.

        Returns:
            El texto reconstruido. Con varias ventanas de batch se concatenan en orden.

        Raises:
            FragmentError: Si ``levels`` está fuera de rango o las activaciones están vacías.
        """
        tramas = self.generate_coarse_to_fine(activations, tokenizer, levels)[-1]
        if tramas.dim() <= 2:
            return tokenizer.frames_to_text(tramas)
        return "".join(tokenizer.frames_to_text(ventana) for ventana in tramas)

    # ------------------------------------------------------------------ estado
    def save(self, path: str | Path) -> None:
        """Guarda configuración y pesos de la cabeza condicionada."""
        torch.save(
            {
                "format": STATE_FORMAT_VERSION,
                "kind": "conditioned-code-head",
                "config": self.config.to_dict(),
                "state_dict": {key: value.cpu() for key, value in self.state_dict().items()},
            },
            path,
        )

    @classmethod
    def load(cls, path: str | Path, device: str = "cpu") -> NcmConditionedCodeHead:
        """Carga una cabeza guardada con :meth:`save`.

        Raises:
            FragmentError: Si el fichero no tiene el formato esperado.
        """
        try:
            payload = torch.load(path, map_location="cpu", weights_only=True)
        except (RuntimeError, OSError) as exc:
            raise FragmentError(f"checkpoint ilegible: {exc}") from exc
        if payload.get("format") != STATE_FORMAT_VERSION:
            raise FragmentError(f"versión de checkpoint {payload.get('format')!r} incompatible")
        config_payload = payload.get("config")
        if not isinstance(config_payload, dict):
            raise FragmentError("checkpoint sin configuración")
        state = payload.get("state_dict")
        if not isinstance(state, dict):
            raise FragmentError("checkpoint sin pesos")
        head = cls(CodeHeadConfig.from_dict(config_payload), device=device)
        try:
            head.load_state_dict(state)
        except RuntimeError as exc:
            raise FragmentError(f"pesos incompatibles: {exc}") from exc
        return head
