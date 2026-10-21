"""Implementación del servicio gRPC `hecate.mesh.v1.DataPlane`.

El servicio mantiene **un fragmento por capa de inicio**: un nodo puede tener varios
fragmentos (su tramo primario y una réplica de la cabeza del modelo), y el worker indica
en ``ForwardRequest.layer_start`` cuál debe ejecutarse. Un fragmento se ejecuta completo:
entrar en mitad de uno recalcularía capas que otro nodo ya ha calculado.

Las activaciones viajan como ``bytes`` ``float32`` little-endian en orden de filas. Se
usa ``torch.frombuffer`` para leerlas sin copia intermedia y ``tensor.numpy().tobytes()``
para escribirlas en el orden del contrato.
"""

from __future__ import annotations

import itertools
import threading
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import TypedDict

import grpc
import torch

from hecate.mesh.v1 import dataplane_pb2, dataplane_pb2_grpc
from hecate.ncm_tokenizer.tokenizer_wrapper import NcmTokenizer, TokenizerConfig
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment

ELEMENT_BYTES = 4
"""Bytes por elemento de activación (``float32``)."""

MAX_ELEMENTS = 8 * 1024 * 1024
"""Límite de elementos por mensaje, alineado con el del worker en Rust."""

EWMA_ALPHA = 0.3
"""Factor de suavizado de la latencia reportada en ``Health``."""


class DataPlaneError(RuntimeError):
    """Error de configuración del plano de datos."""


class NodeDescription(TypedDict):
    """Instantánea tipada de :meth:`DataPlaneService.describe`."""

    node_id: str
    model: str
    d_model: int
    layers: list[tuple[int, int]]
    device: str
    tokenizer_vocab_size: int
    tokenizer_frame_dim: int


class NodeHealth(TypedDict):
    """Instantánea tipada de :meth:`DataPlaneService.health`."""

    alive: bool
    load: float
    latency_ms: float
    served_requests: int
    failed_requests: int


@dataclass(frozen=True, slots=True)
class PlaneSettings:
    """Ajustes del plano de datos.

    Attributes:
        node_id: Identificador del nodo que publica ``Describe``.
        model: Nombre del modelo servido.
        device: Dispositivo de PyTorch (``cpu``, ``cuda:0``...).
        tokenizer: Configuración del tokenizador asociado al modelo.
    """

    node_id: str = "dataplane"
    model: str = "ncm-default"
    device: str = "cpu"
    tokenizer: TokenizerConfig = field(default_factory=TokenizerConfig)


def decode_activations(payload: bytes, rows: int, cols: int) -> torch.Tensor:
    """Convierte el payload binario en un tensor ``[rows, cols]``.

    Args:
        payload: Bytes ``float32`` little-endian en orden de filas.
        rows: Número de tokens.
        cols: Dimensión del modelo.

    Returns:
        Tensor ``float32`` de forma ``(rows, cols)``.

    Raises:
        DataPlaneError: Si la forma es degenerada, demasiado grande o no coincide con
            el tamaño del payload.
    """
    if rows <= 0 or cols <= 0:
        raise DataPlaneError(f"forma inválida: {rows}x{cols}")
    elements = rows * cols
    if elements > MAX_ELEMENTS:
        raise DataPlaneError(
            f"forma demasiado grande: {rows}x{cols} supera {MAX_ELEMENTS} elementos"
        )
    expected = elements * ELEMENT_BYTES
    if len(payload) != expected:
        raise DataPlaneError(
            f"payload de {len(payload)} bytes incompatible con {rows}x{cols} f32 ({expected} bytes)"
        )
    return torch.frombuffer(bytearray(payload), dtype=torch.float32).reshape(rows, cols)


def encode_activations(tensor: torch.Tensor) -> bytes:
    """Serializa un tensor ``[rows, cols]`` al formato del contrato.

    Args:
        tensor: Activaciones de salida.

    Returns:
        Bytes ``float32`` little-endian en orden de filas.

    Raises:
        DataPlaneError: Si el tensor no es 2-D o excede el límite.
    """
    if tensor.dim() != 2:
        raise DataPlaneError(f"se esperaba un tensor 2-D, llegó {tuple(tensor.shape)}")
    if tensor.numel() > MAX_ELEMENTS:
        raise DataPlaneError(f"{tensor.numel()} elementos superan el límite")
    contiguous = tensor.detach().to("cpu", dtype=torch.float32).contiguous()
    return contiguous.numpy().tobytes(order="C")


class DataPlaneService(dataplane_pb2_grpc.DataPlaneServicer):
    """Servicio gRPC que ejecuta fragmentos NCM.

    Args:
        fragments: Fragmentos indexados por su capa de inicio. Debe haber al menos uno
            y ninguno puede solaparse con otro.
        settings: Ajustes del nodo (identificador, modelo, dispositivo).
        tokenizer: Tokenizador ya construido. Si es ``None`` se crea uno con la
            configuración de ``settings``.

    Raises:
        DataPlaneError: Si la lista de fragmentos está vacía, hay solapes o alguna capa
            de inicio está repetida.

    Example:
        >>> service = DataPlaneService([NcmLayerFragment(FragmentConfig(layer_end=1))])
        >>> service.describe()["layers"]
        [(0, 1)]
    """

    def __init__(
        self,
        fragments: Iterable[NcmLayerFragment],
        settings: PlaneSettings | None = None,
        tokenizer: NcmTokenizer | None = None,
    ) -> None:
        self.settings = settings or PlaneSettings()
        self._fragments: dict[int, NcmLayerFragment] = {}
        for fragment in fragments:
            start = fragment.layer_start
            if start in self._fragments:
                raise DataPlaneError(f"dos fragmentos empiezan en la capa {start}")
            self._fragments[start] = fragment
        if not self._fragments:
            raise DataPlaneError("el plano de datos necesita al menos un fragmento")
        spans = sorted(
            (fragment.layer_start, fragment.layer_end) for fragment in self._fragments.values()
        )
        for previous, current in itertools.pairwise(spans):
            if current[0] <= previous[1]:
                raise DataPlaneError(f"los fragmentos {previous} y {current} se solapan")
        self.tokenizer = tokenizer or NcmTokenizer(
            self.settings.tokenizer, device=self.settings.device
        )
        self._lock = threading.Lock()
        self._served = 0
        self._failed = 0
        self._in_flight = 0
        self._ewma_ms = 0.0

    # ------------------------------------------------------------------ metadatos
    @property
    def fragments(self) -> Mapping[int, NcmLayerFragment]:
        """Fragmentos indexados por capa de inicio."""
        return dict(self._fragments)

    @property
    def d_model(self) -> int:
        """Dimensión de activaciones del primer fragmento."""
        return next(iter(self._fragments.values())).d_model

    def layers(self) -> list[tuple[int, int]]:
        """Rangos de capas servidos, ordenados."""
        return sorted(
            (fragment.layer_start, fragment.layer_end) for fragment in self._fragments.values()
        )

    def describe(self) -> NodeDescription:
        """Descripción del nodo (equivalente a la RPC ``Describe``)."""
        return {
            "node_id": self.settings.node_id,
            "model": self.settings.model,
            "d_model": self.d_model,
            "layers": self.layers(),
            "device": self.settings.device,
            "tokenizer_vocab_size": self.tokenizer.vocab_size,
            "tokenizer_frame_dim": self.tokenizer.frame_dim,
        }

    def health(self) -> NodeHealth:
        """Estado del proceso (equivalente a la RPC ``Health``)."""
        with self._lock:
            served = self._served
            failed = self._failed
            in_flight = self._in_flight
            ewma = self._ewma_ms
        return {
            "alive": True,
            "load": min(1.0, in_flight / 4.0),
            "latency_ms": ewma,
            "served_requests": served,
            "failed_requests": failed,
        }

    # ---------------------------------------------------------------------- RPCs
    def Describe(
        self, request: dataplane_pb2.DescribeRequest, context: grpc.ServicerContext
    ) -> dataplane_pb2.DescribeResponse:
        """Devuelve la descripción del nodo. Se llama una vez al arrancar, fuera de ruta."""
        del request, context
        description = self.describe()
        return dataplane_pb2.DescribeResponse(
            node_id=description["node_id"],
            model=description["model"],
            d_model=description["d_model"],
            layers=[
                dataplane_pb2.LayerRange(first=first, last=last) for first, last in self.layers()
            ],
            tokenizer_frame_dim=description["tokenizer_frame_dim"],
            tokenizer_vocab_size=description["tokenizer_vocab_size"],
            device=description["device"],
            dtype_bytes=ELEMENT_BYTES,
        )

    def Health(
        self, request: dataplane_pb2.HealthRequest, context: grpc.ServicerContext
    ) -> dataplane_pb2.HealthResponse:
        """Devuelve el estado del proceso. Lo consulta el monitor del orquestador."""
        del request, context
        state = self.health()
        return dataplane_pb2.HealthResponse(
            alive=state["alive"],
            load=state["load"],
            latency_ms=state["latency_ms"],
            served_requests=state["served_requests"],
            failed_requests=state["failed_requests"],
        )

    def Forward(
        self, request: dataplane_pb2.ForwardRequest, context: grpc.ServicerContext
    ) -> dataplane_pb2.ForwardResponse:
        """Ejecuta el fragmento que empieza en ``layer_start``.

        Raises:
            Se traduce a ``context.abort`` con el código gRPC adecuado:
            ``INVALID_ARGUMENT`` para payloads mal formados, ``FAILED_PRECONDITION`` si
            el nodo no ejecuta esa capa e ``INTERNAL`` para cualquier otro fallo.
        """
        start = time.perf_counter()
        with self._lock:
            self._in_flight += 1
        try:
            fragment = self._fragments.get(request.layer_start)
            if fragment is None:
                starts = sorted(self._fragments)
                context.abort(
                    grpc.StatusCode.FAILED_PRECONDITION,
                    f"{self.settings.node_id} no ejecuta un fragmento que empiece en "
                    f"{request.layer_start} (disponibles: {starts})",
                )
                raise AssertionError("context.abort no retorna") from None  # pragma: no cover
            if request.d_model != fragment.d_model:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    f"{self.settings.node_id} espera d_model={fragment.d_model}, "
                    f"recibió {request.d_model}",
                )
                raise AssertionError("context.abort no retorna") from None  # pragma: no cover
            try:
                activations = decode_activations(
                    request.activations, request.token_count, request.d_model
                )
            except DataPlaneError as exc:
                context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
                raise AssertionError("context.abort no retorna") from None  # pragma: no cover
            try:
                output = fragment(activations.to(self.settings.device))
            except (ValueError, RuntimeError) as exc:
                context.abort(grpc.StatusCode.INTERNAL, f"fallo al ejecutar el fragmento: {exc}")
                raise AssertionError("context.abort no retorna") from None  # pragma: no cover
            payload = encode_activations(output)
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            with self._lock:
                self._in_flight -= 1
                self._ewma_ms = (
                    elapsed_ms
                    if self._ewma_ms == 0.0
                    else EWMA_ALPHA * elapsed_ms + (1.0 - EWMA_ALPHA) * self._ewma_ms
                )
        with self._lock:
            self._served += 1
        trace = [self.settings.node_id] if request.want_trace else []
        return dataplane_pb2.ForwardResponse(
            request_id=request.request_id,
            token_count=int(output.shape[0]),
            d_model=int(output.shape[1]),
            activations=payload,
            layer_end=fragment.layer_end,
            compute_ms=elapsed_ms,
            trace=trace,
        )


def build_fragments(
    layers: Iterable[tuple[int, int]],
    config: FragmentConfig,
    device: str = "cpu",
) -> list[NcmLayerFragment]:
    """Construye un fragmento determinista por cada rango de capas.

    Se usa para arrancar un nodo desde una lista de rangos sin tener que cargar
    checkpoints: los pesos derivan de la semilla, así que dos nodos con la misma
    configuración son idénticos.

    Args:
        layers: Rangos ``(primera, última)`` a construir.
        config: Plantilla de hiperparámetros (``layer_start``/``layer_end`` se sustituyen).
        device: Dispositivo de PyTorch.

    Returns:
        Lista de fragmentos, uno por rango.

    Raises:
        DataPlaneError: Si la lista está vacía o algún rango es inválido.
    """
    fragments: list[NcmLayerFragment] = []
    for first, last in layers:
        if first > last:
            raise DataPlaneError(f"rango de capas inválido: {first}-{last}")
        fragments.append(
            NcmLayerFragment(
                FragmentConfig(
                    d_model=config.d_model,
                    n_heads=config.n_heads,
                    d_ff=config.d_ff,
                    layer_start=first,
                    layer_end=last,
                    seed=config.seed + first,
                    rms_eps=config.rms_eps,
                ),
                device=device,
            )
        )
    if not fragments:
        raise DataPlaneError("no se indicó ningún rango de capas")
    return fragments
