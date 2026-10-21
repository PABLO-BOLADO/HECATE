"""HECATE · envoltorio del tokenizador NCM basado en VQ-VAE residual.

Una NCM no tokeniza texto en *subpalabras*: lo convierte en tramas continuas y las
cuantiza contra un libro de códigos aprendido. Este módulo implementa esa interfaz
completa (codificar, decodificar, entrenar el libro de códigos, medir uso y
persistir) con cuantización vectorial residual de varias etapas:

    trama -> [VQ etapa 0] -> residuo -> [VQ etapa 1] -> residuo -> [VQ etapa 2]

Cada etapa corrige el error de la anterior, de modo que ``num_stages`` etapas
multiplican la resolución efectiva del libro de códigos sin aumentar su tamaño.
Todo el cálculo es determinista y solo usa la biblioteca estándar.
"""

from __future__ import annotations

import json
import math
import random
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Final

Frame = list[float]


class TokenizerError(ValueError):
    """Trama, código o configuración inválidos."""


@dataclass(frozen=True, slots=True)
class TokenizerConfig:
    """Configuración del tokenizador VQ-VAE.

    Attributes:
        frame_dim: Dimensión de cada trama (bytes por trama en el frontend de texto).
        codebook_size: Número de centroides por etapa.
        num_stages: Etapas de cuantización residual.
        commitment: Factor de compromiso (peso del error de cuantización al entrenar).
        seed: Semilla de inicialización del libro de códigos.
        learning_rate: Tasa de actualización de centroides (EMA simplificada).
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


class VectorQuantizer:
    """Cuantizador vectorial de una etapa (búsqueda exhaustiva + EMA).

    Args:
        config: Configuración del tokenizador (se usan ``frame_dim``, ``codebook_size``,
            ``seed`` y ``learning_rate``).
        stage: Índice de la etapa, usado para derivar la semilla.
    """

    def __init__(self, config: TokenizerConfig, stage: int = 0) -> None:
        self.config = config
        self.stage = stage
        rng = random.Random(config.seed + 7919 * stage)
        self.codebook: list[Frame] = [
            [rng.uniform(-1.0, 1.0) for _ in range(config.frame_dim)]
            for _ in range(config.codebook_size)
        ]
        self._counts: list[int] = [0] * config.codebook_size

    def __len__(self) -> int:
        return len(self.codebook)

    def nearest(self, frame: Sequence[float]) -> tuple[int, float]:
        """Busca el centroide más cercano en distancia euclídea al cuadrado.

        Args:
            frame: Trama de entrada.

        Returns:
            ``(índice, error)`` donde ``error`` es la distancia al cuadrado.

        Raises:
            TokenizerError: Si la trama tiene dimensión incorrecta.
        """
        if len(frame) != self.config.frame_dim:
            raise TokenizerError(
                f"trama de dimensión {len(frame)} != frame_dim {self.config.frame_dim}"
            )
        best_index = 0
        best_error = math.inf
        for index, centroid in enumerate(self.codebook):
            error = math.fsum((frame[d] - centroid[d]) ** 2 for d in range(len(frame)))
            if error < best_error:
                best_index, best_error = index, error
        return best_index, best_error

    def encode(self, frame: Sequence[float]) -> tuple[int, Frame]:
        """Cuantiza la trama y devuelve el código junto con el residuo."""
        index, _ = self.nearest(frame)
        centroid = self.codebook[index]
        return index, [frame[d] - centroid[d] for d in range(len(centroid))]

    def decode(self, code: int) -> Frame:
        """Reconstruye el centroide asociado a ``code``.

        Raises:
            TokenizerError: Si el código está fuera del libro.
        """
        if not 0 <= code < len(self.codebook):
            raise TokenizerError(f"código {code} fuera del libro de {len(self.codebook)} entradas")
        return list(self.codebook[code])

    def update(
        self, frames: Sequence[Sequence[float]], learning_rate: float | None = None
    ) -> float:
        """Ajusta los centroides hacia las tramas observadas (una pasada tipo k-means).

        Cada centroide se mueve hacia la **media** de las tramas que lo han elegido, no
        hacia la última trama vista: con una sola trama por centroide ambos
        comportamientos coinciden, pero con tramas repetidas la media evita que el
        libro oscile y garantiza convergencia.

        Los códigos que no se usan en la pasada se re-siembran suavemente hacia una
        trama de entrenamiento, con una intensidad proporcional al factor de
        ``commitment`` (reinicio de códigos muertos). Así el libro no se queda con
        entradas iniciales inútiles.

        Args:
            frames: Tramas de entrenamiento.
            learning_rate: Tasa de aprendizaje; ``None`` usa la de la configuración.

        Returns:
            Error de cuantización medio de la pasada, antes de actualizar.

        Raises:
            TokenizerError: Si no se aportan tramas o la tasa no es válida.
        """
        if not frames:
            raise TokenizerError("se necesita al menos una trama para entrenar")
        rate = self.config.learning_rate if learning_rate is None else learning_rate
        if not 0.0 < rate <= 1.0:
            raise TokenizerError("learning_rate debe estar en (0, 1]")

        groups: dict[int, list[Sequence[float]]] = {}
        total_error = 0.0
        for frame in frames:
            index, error = self.nearest(frame)
            groups.setdefault(index, []).append(frame)
            total_error += error

        for index, group in groups.items():
            centroid = self.codebook[index]
            for d in range(len(centroid)):
                mean = math.fsum(frame[d] for frame in group) / len(group)
                centroid[d] += rate * (mean - centroid[d])
            self._counts[index] += len(group)

        if self.config.commitment > 0.0:
            unused = [index for index in range(len(self.codebook)) if index not in groups]
            for offset, index in enumerate(unused):
                sample = frames[-1 - (offset % len(frames))]
                centroid = self.codebook[index]
                for d in range(len(centroid)):
                    centroid[d] += self.config.commitment * (sample[d] - centroid[d])

        return total_error / len(frames)

    def usage(self) -> dict[str, float]:
        """Uso del libro: entradas utilizadas y reparto del tráfico."""
        hits = sum(self._counts)
        used = sum(1 for count in self._counts if count > 0)
        share = max(self._counts) / hits if hits else 0.0
        return {
            "stage": float(self.stage),
            "entries_used": float(used),
            "coverage": used / len(self.codebook),
            "dominant_share": share,
        }

    def state_dict(self) -> list[list[float]]:
        """Copia defensiva del libro de códigos."""
        return [list(centroid) for centroid in self.codebook]

    def load_state_dict(self, state: Sequence[Sequence[float]]) -> None:
        """Carga un libro de códigos validando dimensiones.

        Raises:
            TokenizerError: Si el número de entradas o su dimensión no coinciden.
        """
        if len(state) != len(self.codebook):
            raise TokenizerError(f"{len(state)} entradas != {len(self.codebook)} esperadas")
        for index, centroid in enumerate(state):
            if len(centroid) != self.config.frame_dim:
                raise TokenizerError(f"centroide {index}: dimensión incorrecta")
            if not all(math.isfinite(value) for value in centroid):
                raise TokenizerError(f"centroide {index}: valores no finitos")
        self.codebook = [list(centroid) for centroid in state]


class NcmTokenizer:
    """Tokenizador NCM completo: texto → tramas → códigos residuales → texto.

    Args:
        config: Configuración del tokenizador.

    Example:
        >>> tokenizer = NcmTokenizer(TokenizerConfig(frame_dim=8, codebook_size=16))
        >>> codes = tokenizer.encode_text("hecate")
        >>> len(codes) == 1  # 6 bytes caben en una trama de 8
        True
    """

    def __init__(self, config: TokenizerConfig | None = None) -> None:
        self.config = config or TokenizerConfig()
        self.stages = [
            VectorQuantizer(self.config, stage) for stage in range(self.config.num_stages)
        ]

    # ------------------------------------------------------------------ metadatos
    @property
    def vocab_size(self) -> int:
        """Tamaño efectivo del vocabulario (códigos por etapa por número de etapas)."""
        return self.config.codebook_size * self.config.num_stages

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
    def text_to_frames(self, text: str) -> list[Frame]:
        """Convierte texto UTF-8 en tramas normalizadas a ``[-1, 1]``.

        Cada byte pasa a ser una componente de la trama: ``(byte - 127.5) / 127.5``.
        El último bloque se rellena con ceros si no llega a ``frame_dim``.
        """
        payload = text.encode("utf-8")
        frames: list[Frame] = []
        for offset in range(0, max(len(payload), 1), self.config.frame_dim):
            chunk = payload[offset : offset + self.config.frame_dim]
            padded = bytes(chunk) + b"\x00" * (self.config.frame_dim - len(chunk))
            frames.append([(byte - 127.5) / 127.5 for byte in padded])
        return frames

    def frames_to_text(self, frames: Sequence[Sequence[float]]) -> str:
        """Reconstruye texto a partir de tramas (con reemplazo de bytes inválidos)."""
        raw = bytearray()
        for frame in frames:
            for value in frame:
                byte = round(value * 127.5 + 127.5)
                raw.append(min(255, max(0, byte)))
        return bytes(raw).rstrip(b"\x00").decode("utf-8", errors="replace")

    # -------------------------------------------------------------- cuantización
    def encode_frames(self, frames: Sequence[Sequence[float]]) -> list[list[int]]:
        """Cuantiza tramas en códigos residuales: una lista de códigos por trama.

        Raises:
            TokenizerError: Si no hay tramas o alguna tiene dimensión incorrecta.
        """
        if not frames:
            raise TokenizerError("no hay tramas que codificar")
        codes: list[list[int]] = []
        for frame in frames:
            residual: Frame = list(frame)
            frame_codes: list[int] = []
            for stage in self.stages:
                code, residual = stage.encode(residual)
                frame_codes.append(code)
            codes.append(frame_codes)
        return codes

    def decode_codes(self, codes: Sequence[Sequence[int]]) -> list[Frame]:
        """Reconstruye tramas sumando los centroides de todas las etapas.

        Raises:
            TokenizerError: Si no hay códigos o su longitud no coincide con las etapas.
        """
        if not codes:
            raise TokenizerError("no hay códigos que decodificar")
        frames: list[Frame] = []
        for frame_codes in codes:
            if len(frame_codes) != len(self.stages):
                raise TokenizerError(
                    f"se esperaban {len(self.stages)} códigos por trama, "
                    f"llegaron {len(frame_codes)}"
                )
            frame = [0.0] * self.config.frame_dim
            for stage, code in zip(self.stages, frame_codes, strict=True):
                centroid = stage.decode(code)
                for d in range(self.config.frame_dim):
                    frame[d] += centroid[d]
            frames.append(frame)
        return frames

    def quantize(self, frames: Sequence[Sequence[float]]) -> list[Frame]:
        """Atajo: cuantiza y reconstruye (útil para medir el error de reconstrucción)."""
        return self.decode_codes(self.encode_frames(frames))

    def reconstruction_error(self, frames: Sequence[Sequence[float]]) -> float:
        """Error cuadrático medio por componente entre original y reconstrucción."""
        if not frames:
            raise TokenizerError("no hay tramas para evaluar")
        rebuilt = self.quantize(frames)
        error = math.fsum(
            (frames[i][d] - rebuilt[i][d]) ** 2
            for i in range(len(frames))
            for d in range(self.config.frame_dim)
        )
        return error / (len(frames) * self.config.frame_dim)

    # ---------------------------------------------------------------- API texto
    def encode_text(self, text: str) -> list[list[int]]:
        """Codifica texto en códigos NCM."""
        return self.encode_frames(self.text_to_frames(text))

    def decode_text(self, codes: Sequence[Sequence[int]]) -> str:
        """Decodifica códigos NCM a texto (pérdida posible por cuantización)."""
        return self.frames_to_text(self.decode_codes(codes))

    # -------------------------------------------------------------- entrenamiento
    def train(
        self,
        frames: Sequence[Sequence[float]],
        *,
        epochs: int = 1,
        learning_rate: float | None = None,
    ) -> list[float]:
        """Entrena el libro de códigos con descenso por EMA sobre las tramas.

        Cada etapa se entrena con el residuo que deja la etapa anterior, que es
        exactamente lo que ocurre en inferencia.

        Args:
            frames: Tramas de entrenamiento.
            epochs: Número de pasadas.
            learning_rate: Tasa de aprendizaje; ``None`` usa la configuración.

        Returns:
            Error medio de reconstrucción por época (descendente en la práctica).

        Raises:
            TokenizerError: Si no hay tramas o ``epochs`` no es positivo.
        """
        if not frames:
            raise TokenizerError("no hay tramas para entrenar")
        if epochs <= 0:
            raise TokenizerError("epochs debe ser positivo")
        history: list[float] = []
        for _ in range(epochs):
            residuals: list[Frame] = [list(frame) for frame in frames]
            for stage in self.stages:
                stage.update(residuals, learning_rate)
                next_residuals: list[Frame] = []
                for frame in residuals:
                    _, residual = stage.encode(frame)
                    next_residuals.append(residual)
                residuals = next_residuals
            history.append(self.reconstruction_error(frames))
        return history

    def train_text(self, text: str, *, epochs: int = 10) -> list[float]:
        """Entrena el tokenizador sobre un corpus de texto arbitrario."""
        return self.train(self.text_to_frames(text), epochs=epochs)

    # ------------------------------------------------------------------ métricas
    def codebook_usage(self) -> list[dict[str, float]]:
        """Uso agregado de cada etapa del libro de códigos."""
        return [stage.usage() for stage in self.stages]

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
    def to_json(self, *, indent: int | None = None) -> str:
        """Serializa configuración y libros de códigos."""
        return json.dumps(
            {
                "config": asdict(self.config),
                "codebooks": [stage.state_dict() for stage in self.stages],
            },
            indent=indent,
        )

    @classmethod
    def from_json(cls, payload: str) -> NcmTokenizer:
        """Reconstruye un tokenizador desde :meth:`to_json`.

        Raises:
            TokenizerError: Si el JSON no es válido o las formas no coinciden.
        """
        try:
            data = json.loads(payload)
            config = TokenizerConfig(**data["config"])
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise TokenizerError(f"checkpoint de tokenizador inválido: {exc}") from exc
        tokenizer = cls(config)
        codebooks = data["codebooks"]
        if len(codebooks) != tokenizer.config.num_stages:
            raise TokenizerError("número de libros de códigos incompatible con la configuración")
        for stage, codebook in zip(tokenizer.stages, codebooks, strict=True):
            stage.load_state_dict([[float(value) for value in entry] for entry in codebook])
        return tokenizer

    def save(self, path: str) -> None:
        """Persiste el tokenizador en disco."""
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.to_json())

    @classmethod
    def load(cls, path: str) -> NcmTokenizer:
        """Carga un tokenizador guardado con :meth:`save`."""
        with open(path, encoding="utf-8") as handle:
            return cls.from_json(handle.read())


DEFAULT_FRAME_DIM: Final[int] = 16
"""Dimensión de trama por defecto (16 bytes por trama)."""
