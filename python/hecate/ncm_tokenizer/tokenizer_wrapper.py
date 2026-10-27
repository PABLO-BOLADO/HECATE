"""Tokenizador NCM basado en cuantización vectorial residual (VQ-VAE) con PyTorch.

Una NCM no tokeniza texto en *subpalabras*: convierte la señal en tramas continuas y las
cuantiza contra un libro de códigos aprendido. Este módulo implementa esa interfaz
completa con tensores: codificar, decodificar, entrenar el libro por EMA, medir uso y
persistir.

Cuantización residual de varias etapas::

    trama -> [VQ 0] -> residuo -> [VQ 1] -> residuo -> [VQ 2]

Cada etapa corrige el error de la anterior, de modo que ``num_stages`` etapas
multiplican la resolución efectiva del libro sin aumentar su tamaño.

Como el fragmento transformer, esto es **plano de datos**: tensores y nada más.
"""

from __future__ import annotations

import io
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import torch
from torch import Tensor, nn

if TYPE_CHECKING:
    from collections.abc import Mapping

DTYPE: Final[torch.dtype] = torch.float32
"""Tipo de coma flotante del tokenizador."""

STATE_FORMAT_VERSION: Final[int] = 1
"""Versión del formato de checkpoint del tokenizador."""


class TokenizerError(ValueError):
    """Trama, código o configuración inválidos."""


def _coerce_int(payload: Mapping[str, object], key: str, default: int | None = None) -> int:
    """Lee un entero del payload validando el tipo en tiempo de ejecución."""
    value = payload.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise TokenizerError(f"campo {key!r} ausente o no numérico: {value!r}")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise TokenizerError(f"campo {key!r} no es un entero válido: {value!r}") from exc


def _coerce_float(payload: Mapping[str, object], key: str, default: float) -> float:
    """Lee un flotante del payload validando el tipo en tiempo de ejecución."""
    value = payload.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise TokenizerError(f"campo {key!r} ausente o no numérico: {value!r}")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise TokenizerError(f"campo {key!r} no es un número válido: {value!r}") from exc


@dataclass(frozen=True, slots=True)
class TokenizerConfig:
    """Configuración del tokenizador VQ-VAE.

    Attributes:
        frame_dim: Dimensión de cada trama (bytes por trama en el frontend de texto).
        codebook_size: Número de centroides por etapa.
        num_stages: Etapas de cuantización residual.
        commitment: Peso del reinicio de códigos muertos en ``[0, 1]``.
        seed: Semilla de inicialización del libro de códigos.
        learning_rate: Tasa de actualización de centroides (EMA).
    """

    frame_dim: int = 16
    codebook_size: int = 32
    num_stages: int = 3
    commitment: float = 0.25
    seed: int = 7
    learning_rate: float = 0.35

    def __post_init__(self) -> None:
        if self.frame_dim <= 0:
            raise TokenizerError("frame_dim debe ser positivo")
        if self.codebook_size < 2:
            raise TokenizerError("codebook_size debe ser al menos 2")
        if self.num_stages <= 0:
            raise TokenizerError("num_stages debe ser positivo")
        if not 0.0 <= self.commitment <= 1.0:
            raise TokenizerError("commitment debe estar en [0, 1]")
        if not 0.0 < self.learning_rate <= 1.0:
            raise TokenizerError("learning_rate debe estar en (0, 1]")
        if self.codebook_size**self.num_stages > 2**63:
            raise TokenizerError("demasiadas combinaciones de códigos para 64 bits")

    @property
    def vocab_size(self) -> int:
        """Tamaño efectivo del vocabulario (códigos por etapa por número de etapas)."""
        return self.codebook_size * self.num_stages

    def to_dict(self) -> dict[str, float | int]:
        """Serializa la configuración a un diccionario plano."""
        return dict(asdict(self))

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> TokenizerConfig:
        """Reconstruye la configuración desde un diccionario.

        Raises:
            TokenizerError: Si faltan campos o los tipos no encajan.
        """
        return cls(
            frame_dim=_coerce_int(payload, "frame_dim"),
            codebook_size=_coerce_int(payload, "codebook_size"),
            num_stages=_coerce_int(payload, "num_stages"),
            commitment=_coerce_float(payload, "commitment", 0.25),
            seed=_coerce_int(payload, "seed", 7),
            learning_rate=_coerce_float(payload, "learning_rate", 0.35),
        )


class VectorQuantizer(nn.Module):
    """Cuantizador vectorial de una etapa con libro de códigos aprendido por EMA.

    Args:
        codebook_size: Número de centroides.
        frame_dim: Dimensión de cada trama.
        seed: Semilla de inicialización del libro.
        device: Dispositivo de ejecución.
    """

    # Anotaciones de atributos dinámicos de ``nn.Module``: PyTorch los resuelve vía
    # ``__setattr__``/``register_buffer`` y mypy solo vería ``Tensor | Module``.
    codebook: nn.Parameter
    counts: Tensor

    def __init__(
        self, codebook_size: int, frame_dim: int, seed: int = 7, device: str = "cpu"
    ) -> None:
        super().__init__()
        generator = torch.Generator(device="cpu").manual_seed(seed)
        initial = torch.empty(codebook_size, frame_dim).uniform_(-1.0, 1.0, generator=generator)
        self.codebook = nn.Parameter(initial.to(device=device, dtype=DTYPE), requires_grad=False)
        self.register_buffer(
            "counts", torch.zeros(codebook_size, dtype=torch.long), persistent=True
        )

    def __len__(self) -> int:
        return int(self.codebook.shape[0])

    @property
    def frame_dim(self) -> int:
        """Dimensión de trama del libro."""
        return int(self.codebook.shape[1])

    def nearest(self, frames: Tensor) -> tuple[Tensor, Tensor]:
        """Busca el centroide más cercano de cada trama.

        Args:
            frames: Tensor ``[N, frame_dim]``.

        Returns:
            ``(indices, errors)`` con la forma ``[N]``; ``errors`` es la distancia
            euclídea al cuadrado.

        Raises:
            TokenizerError: Si la forma no coincide con la dimensión del libro.
        """
        if frames.dim() != 2 or frames.shape[1] != self.frame_dim:
            raise TokenizerError(f"se esperaba [N, {self.frame_dim}], llegó {tuple(frames.shape)}")
        distances = torch.cdist(frames.to(dtype=DTYPE), self.codebook, p=2.0).pow(2)
        errors, indices = distances.min(dim=1)
        return indices, errors

    def encode(self, frames: Tensor) -> tuple[Tensor, Tensor]:
        """Cuantiza tramas y devuelve los códigos junto con el residuo."""
        indices, _ = self.nearest(frames)
        residual = frames - self.codebook[indices]
        return indices, residual

    def decode(self, indices: Tensor) -> Tensor:
        """Reconstruye las tramas asociadas a los códigos.

        Raises:
            TokenizerError: Si algún código está fuera del libro.
        """
        if indices.dim() != 1:
            raise TokenizerError("los códigos deben ser un tensor 1-D")
        if indices.numel() == 0:
            raise TokenizerError("no hay códigos que decodificar")
        if int(indices.min()) < 0 or int(indices.max()) >= len(self):
            raise TokenizerError(
                f"código fuera del libro de {len(self)} entradas: "
                f"[{int(indices.min())}, {int(indices.max())}]"
            )
        return self.codebook[indices]

    @torch.no_grad()
    def update(self, frames: Tensor, learning_rate: float, commitment: float) -> float:
        """Ajusta los centroides hacia la media de las tramas asignadas (una pasada).

        Los códigos que no se usan se re-siembran suavemente hacia tramas de
        entrenamiento con una intensidad proporcional a ``commitment``, de modo que el
        libro no se queda con entradas iniciales inútiles.

        Args:
            frames: Tensor ``[N, frame_dim]``.
            learning_rate: Tasa de actualización en ``(0, 1]``.
            commitment: Intensidad del reinicio de códigos muertos en ``[0, 1]``.

        Returns:
            Error de cuantización medio de la pasada, antes de actualizar.
        """
        indices, errors = self.nearest(frames)
        means = float(errors.mean())
        used = torch.zeros(len(self), dtype=torch.bool, device=self.codebook.device)
        used[indices] = True
        for code in torch.unique(indices).tolist():
            mask = indices == code
            target = frames[mask].mean(dim=0)
            self.codebook[code] += learning_rate * (target - self.codebook[code])
            self.counts[code] += int(mask.sum())
        if commitment > 0.0:
            unused = (~used).nonzero(as_tuple=True)[0]
            if unused.numel() > 0:
                samples = frames[torch.arange(unused.numel()) % frames.shape[0]]
                self.codebook[unused] += commitment * (samples - self.codebook[unused])
        return means

    def usage(self) -> dict[str, float]:
        """Uso del libro: entradas utilizadas, cobertura y concentración del tráfico."""
        hits = int(self.counts.sum())
        used = int((self.counts > 0).sum())
        dominant = float(self.counts.max()) / hits if hits else 0.0
        return {
            "entries_used": float(used),
            "coverage": used / len(self),
            "dominant_share": dominant,
            "hits": float(hits),
        }


class NcmTokenizer(nn.Module):
    """Tokenizador NCM completo: texto → tramas → códigos residuales → texto.

    Args:
        config: Configuración del tokenizador.
        device: Dispositivo de ejecución.

    Example:
        >>> tokenizer = NcmTokenizer(TokenizerConfig(frame_dim=8, codebook_size=16))
        >>> len(tokenizer.encode_text("hecate")[0]) == 3  # 3 etapas
        True
    """

    def __init__(self, config: TokenizerConfig | None = None, device: str = "cpu") -> None:
        super().__init__()
        self.config = config or TokenizerConfig()
        self.device_name = device
        stages = [
            VectorQuantizer(
                self.config.codebook_size,
                self.config.frame_dim,
                seed=self.config.seed + 7919 * stage,
                device=device,
            )
            for stage in range(self.config.num_stages)
        ]
        self.stages = nn.ModuleList(stages)
        # Referencia tipada a las etapas: ``nn.ModuleList`` itera como ``Module``.
        self.typed_stages: tuple[VectorQuantizer, ...] = tuple(stages)

    # ------------------------------------------------------------------ metadatos
    @property
    def vocab_size(self) -> int:
        """Tamaño efectivo del vocabulario."""
        return self.config.vocab_size

    @property
    def frame_dim(self) -> int:
        """Dimensión de trama."""
        return self.config.frame_dim

    def __repr__(self) -> str:
        return (
            f"NcmTokenizer(frame_dim={self.config.frame_dim}, "
            f"codebook_size={self.config.codebook_size}, stages={self.config.num_stages})"
        )

    # ------------------------------------------------------- frontend byte → trama
    def text_to_frames(self, text: str) -> Tensor:
        """Convierte texto UTF-8 en tramas normalizadas a ``[-1, 1]``.

        Cada byte pasa a ser una componente de la trama: ``(byte - 127.5) / 127.5``.
        El último bloque se rellena con ceros si no llega a ``frame_dim``.
        """
        payload = text.encode("utf-8")
        frames: list[list[float]] = []
        for offset in range(0, max(len(payload), 1), self.config.frame_dim):
            chunk = payload[offset : offset + self.config.frame_dim]
            padded = bytes(chunk) + b"\x00" * (self.config.frame_dim - len(chunk))
            frames.append([(byte - 127.5) / 127.5 for byte in padded])
        return torch.tensor(frames, dtype=DTYPE, device=self.device_name)

    def frames_to_text(self, frames: Tensor) -> str:
        """Reconstruye texto a partir de tramas (con reemplazo de bytes inválidos)."""
        values = (frames.detach().to("cpu", dtype=DTYPE) * 127.5 + 127.5).round()
        raw = bytes(int(value) for value in values.flatten().to(torch.int64).clamp(0, 255))
        return raw.rstrip(b"\x00").decode("utf-8", errors="replace")

    # -------------------------------------------------------------- cuantización
    @torch.no_grad()
    def encode_frames(self, frames: Tensor) -> Tensor:
        """Cuantiza tramas en códigos residuales: tensor ``[N, num_stages]``.

        Raises:
            TokenizerError: Si no hay tramas o la forma es incorrecta.
        """
        if frames.dim() != 2 or frames.shape[0] == 0:
            raise TokenizerError(f"se esperaba [N, frame_dim] con N>0, llegó {tuple(frames.shape)}")
        residual = frames.to(device=self.device_name, dtype=DTYPE)
        codes: list[Tensor] = []
        for stage in self.typed_stages:
            indices, residual = stage.encode(residual)
            codes.append(indices)
        return torch.stack(codes, dim=1)

    @torch.no_grad()
    def decode_codes(self, codes: Tensor) -> Tensor:
        """Reconstruye tramas sumando los centroides de todas las etapas.

        Raises:
            TokenizerError: Si la forma no coincide con el número de etapas.
        """
        if codes.dim() != 2 or codes.shape[1] != self.config.num_stages:
            raise TokenizerError(
                f"se esperaban [N, {self.config.num_stages}] códigos, llegó {tuple(codes.shape)}"
            )
        if codes.shape[0] == 0:
            raise TokenizerError("no hay códigos que decodificar")
        frames = torch.zeros(
            codes.shape[0], self.config.frame_dim, dtype=DTYPE, device=self.device_name
        )
        for position, stage in enumerate(self.typed_stages):
            frames += stage.decode(codes[:, position].to(self.device_name))
        return frames

    def quantize(self, frames: Tensor) -> Tensor:
        """Atajo: cuantiza y reconstruye (útil para medir el error de reconstrucción)."""
        return self.decode_codes(self.encode_frames(frames))

    @torch.no_grad()
    def decode_levels(self, codes: Tensor, levels: int) -> Tensor:
        """Reconstruye usando **sólo** los primeros ``levels`` niveles del residuo.

        Es la jerarquía coarse-to-fine que este tokenizador **sí** tiene: cada etapa codifica
        el residuo que deja la anterior, así que sumar una etapa más siempre afina el detalle.
        ``levels=1`` da la aproximación más gruesa (un centroide por trama) y
        ``levels=num_stages`` reproduce :meth:`decode_codes` exactamente.

        Qué es y qué no es:

        * **Es** refinamiento progresivo sobre una jerarquía de códigos, y por tanto se puede
          medir: el error de reconstrucción debe bajar al subir ``levels``
          (:meth:`level_error_curve`).
        * **No es** la NCM del paper. Faltan las tres piezas que la definen: libros con
          granularidad **distinta** por nivel (aquí todas las etapas comparten ``codebook_size``
          y ``frame_dim``), *nested dropout* durante el entrenamiento y una cabeza que prediga
          todos los códigos de un nivel en paralelo. Este tokenizador es cuantización residual
          multietapa, que es una parte del mecanismo, no el mecanismo.

        Args:
            codes: Códigos ``[N, num_stages]`` devueltos por :meth:`encode_frames`.
            levels: Niveles a sumar, en ``[0, num_stages]``. ``0`` devuelve ceros, que es el
                punto de partida correcto para medir la ganancia del primer nivel.

        Returns:
            Tramas reconstruidas ``[N, frame_dim]``.

        Raises:
            TokenizerError: Si la forma de ``codes`` o el valor de ``levels`` no son válidos.
        """
        if codes.dim() != 2 or codes.shape[1] != self.config.num_stages:
            raise TokenizerError(
                f"se esperaban [N, {self.config.num_stages}] códigos, llegó {tuple(codes.shape)}"
            )
        if not 0 <= levels <= self.config.num_stages:
            raise TokenizerError(
                f"levels debe estar en [0, {self.config.num_stages}], vale {levels}"
            )
        frames = torch.zeros(
            codes.shape[0], self.config.frame_dim, dtype=DTYPE, device=self.device_name
        )
        for position, stage in enumerate(self.typed_stages[:levels]):
            frames += stage.decode(codes[:, position].to(self.device_name))
        return frames

    @torch.no_grad()
    def level_error_curve(self, frames: Tensor) -> list[float]:
        """Error de reconstrucción con 1, 2, ... ``num_stages`` niveles.

        Devuelve una lista de ``num_stages`` valores: la curva de refinamiento. Es una
        **medición**, no una predicción, y la propiedad que la hace útil comprobable es que
        debe ser no creciente. Si sube, la jerarquía de residuos está mal construida.

        Raises:
            TokenizerError: Si no hay tramas que evaluar.
        """
        if frames.dim() != 2 or frames.shape[0] == 0:
            raise TokenizerError("no hay tramas para evaluar")
        codes = self.encode_frames(frames)
        source = frames.to(self.device_name)
        curve: list[float] = []
        for levels in range(1, self.config.num_stages + 1):
            rebuilt = self.decode_levels(codes, levels)
            curve.append(float((source - rebuilt).pow(2).mean()))
        return curve

    @torch.no_grad()
    def reconstruction_error(self, frames: Tensor) -> float:
        """Error cuadrático medio por componente entre original y reconstrucción.

        Raises:
            TokenizerError: Si no hay tramas para evaluar.
        """
        if frames.dim() != 2 or frames.shape[0] == 0:
            raise TokenizerError("no hay tramas para evaluar")
        rebuilt = self.quantize(frames)
        return float((frames.to(rebuilt.device) - rebuilt).pow(2).mean())

    # ---------------------------------------------------------------- API texto
    def encode_text(self, text: str) -> Tensor:
        """Codifica texto en códigos NCM."""
        return self.encode_frames(self.text_to_frames(text))

    def decode_text(self, codes: Tensor) -> str:
        """Decodifica códigos NCM a texto (pérdida posible por cuantización)."""
        return self.frames_to_text(self.decode_codes(codes))

    # -------------------------------------------------------------- entrenamiento
    def train_codebooks(
        self,
        frames: Tensor,
        *,
        epochs: int = 1,
        learning_rate: float | None = None,
    ) -> list[float]:
        """Entrena el libro de códigos por EMA sobre las tramas.

        Cada etapa se entrena con el residuo que deja la anterior, que es exactamente lo
        que ocurre en inferencia.

        Args:
            frames: Tramas de entrenamiento ``[N, frame_dim]``.
            epochs: Número de pasadas.
            learning_rate: Tasa de aprendizaje; ``None`` usa la de la configuración.

        Returns:
            Error de reconstrucción por época (decreciente en la práctica).

        Raises:
            TokenizerError: Si no hay tramas o ``epochs`` no es positivo.
        """
        if frames.dim() != 2 or frames.shape[0] == 0:
            raise TokenizerError("no hay tramas para entrenar")
        if epochs <= 0:
            raise TokenizerError("epochs debe ser positivo")
        rate = self.config.learning_rate if learning_rate is None else learning_rate
        if not 0.0 < rate <= 1.0:
            raise TokenizerError("learning_rate debe estar en (0, 1]")
        history: list[float] = []
        for _ in range(epochs):
            residual = frames.to(device=self.device_name, dtype=DTYPE)
            for stage in self.typed_stages:
                stage.update(residual, rate, self.config.commitment)
                _, residual = stage.encode(residual)
            history.append(self.reconstruction_error(frames))
        return history

    def train_text(self, text: str, *, epochs: int = 10) -> list[float]:
        """Entrena el tokenizador sobre un corpus de texto arbitrario."""
        return self.train_codebooks(self.text_to_frames(text), epochs=epochs)

    # ------------------------------------------------------------------ métricas
    def codebook_usage(self) -> list[dict[str, float]]:
        """Uso agregado de cada etapa del libro de códigos."""
        return [stage.usage() for stage in self.typed_stages]

    def summary(self) -> dict[str, object]:
        """Resumen serializable del tokenizador para logs y ``/status``."""
        return {
            "frame_dim": self.config.frame_dim,
            "codebook_size": self.config.codebook_size,
            "stages": self.config.num_stages,
            "vocab_size": self.vocab_size,
            "usage": self.codebook_usage(),
        }

    # ------------------------------------------------------------------ estado
    def save(self, path: str | Path) -> None:
        """Persiste la configuración y los libros de códigos."""
        torch.save(
            {
                "format": STATE_FORMAT_VERSION,
                "config": self.config.to_dict(),
                "state_dict": {key: value.cpu() for key, value in self.state_dict().items()},
            },
            path,
        )

    @classmethod
    def load(cls, path: str | Path, device: str = "cpu") -> NcmTokenizer:
        """Carga un tokenizador guardado con :meth:`save`.

        Raises:
            TokenizerError: Si el fichero no tiene el formato esperado.
        """
        try:
            payload = torch.load(path, map_location="cpu", weights_only=True)
        except (RuntimeError, OSError) as exc:
            raise TokenizerError(f"checkpoint ilegible: {exc}") from exc
        return cls.from_payload(payload, device=device)

    @classmethod
    def from_payload(cls, payload: dict[str, object], device: str = "cpu") -> NcmTokenizer:
        """Reconstruye el tokenizador desde el diccionario de :meth:`save`.

        Raises:
            TokenizerError: Si la versión o las claves no coinciden.
        """
        if payload.get("format") != STATE_FORMAT_VERSION:
            raise TokenizerError(f"versión de checkpoint {payload.get('format')!r} incompatible")
        config_payload = payload.get("config")
        if not isinstance(config_payload, dict):
            raise TokenizerError("checkpoint sin configuración")
        state = payload.get("state_dict")
        if not isinstance(state, dict):
            raise TokenizerError("checkpoint sin pesos")
        tokenizer = cls(TokenizerConfig.from_dict(config_payload), device=device)
        try:
            tokenizer.load_state_dict(state)
        except RuntimeError as exc:
            raise TokenizerError(f"pesos incompatibles: {exc}") from exc
        return tokenizer

    def to_bytes(self) -> bytes:
        """Serializa el tokenizador a memoria."""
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
    def from_bytes(cls, payload: bytes, device: str = "cpu") -> NcmTokenizer:
        """Reconstruye un tokenizador serializado con :meth:`to_bytes`.

        Raises:
            TokenizerError: Si el contenido no es un checkpoint válido.
        """
        try:
            state = torch.load(io.BytesIO(payload), map_location="cpu", weights_only=True)
        except (RuntimeError, OSError) as exc:
            raise TokenizerError(f"checkpoint ilegible: {exc}") from exc
        return cls.from_payload(state, device=device)


def _cosine(a: Tensor, b: Tensor) -> float:
    """Similitud coseno entre dos tensores aplanados (utilidad de diagnóstico)."""
    left = a.flatten().to(dtype=DTYPE)
    right = b.flatten().to(dtype=DTYPE)
    denominator = float(torch.linalg.vector_norm(left) * torch.linalg.vector_norm(right))
    if math.isclose(denominator, 0.0):
        return 0.0
    return float(torch.dot(left, right)) / denominator
