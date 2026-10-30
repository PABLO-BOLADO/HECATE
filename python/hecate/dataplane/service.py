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

from hecate.mesh.v1 import hecate_pb2, hecate_pb2_grpc
from hecate.ncm_tokenizer.tokenizer_wrapper import NcmTokenizer, TokenizerConfig
from hecate.ncm_transformer.harness import AdaptationPolicy, HarnessError, NcmAdaptiveHarness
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
    expert_id: str
    adapter_id: str


class NodeHealth(TypedDict):
    """Instantánea tipada de :meth:`DataPlaneService.health`."""

    alive: bool
    load: float
    latency_ms: float
    served_requests: int
    failed_requests: int


@dataclass(frozen=True, slots=True)
class HardwareProfile:
    """Perfil de hardware que el nodo anuncia al plano de control.

    Es la entrada de ``plan_swarm`` y de ``growth_decision``: sin estos datos el
    planificador reparte capas a ciegas y no puede decidir donde crecer.

    Attributes:
        vram_gb: VRAM utilizable en gigabytes.
        ram_gb: RAM del sistema en gigabytes.
        npu_tops: Potencia de la NPU en TOPS (0 si no hay).
        latency_ms: Latencia base declarada, en milisegundos.
        has_telomerase: Si el nodo puede ceder carga neuronal.
        local_models: Modelos que el nodo ejecuta por su cuenta.
    """

    vram_gb: float = 0.0
    ram_gb: float = 16.0
    npu_tops: float = 0.0
    latency_ms: float = 1.0
    has_telomerase: bool = False
    local_models: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.vram_gb < 0.0 or self.ram_gb < 0.0 or self.npu_tops < 0.0:
            raise DataPlaneError("las capacidades de hardware no pueden ser negativas")
        if self.latency_ms <= 0.0:
            raise DataPlaneError("latency_ms debe ser positivo")


@dataclass(frozen=True, slots=True)
class HarnessSettings:
    """Adaptación del fragmento al hardware, dentro de ``Forward``.

    El harness **no** es un RPC nuevo: ``Forward`` sigue siendo la única llamada de la ruta
    crítica y su contrato en ``proto/hecate.proto`` no cambia. La política es una decisión del
    nodo (depende de su VRAM, que ya viaja en :class:`HardwareProfile`), no de la petición;
    por eso vive aquí y no en ``ForwardRequest``.

    Attributes:
        enabled: Si se adapta. Apagado, ``Forward`` ejecuta el fragmento entero como siempre.
        policy: Qué priorizar cuando haya que recortar.
        target_latency_ms: Presupuesto por salto. ``None`` deja que decida sólo la política;
            el harness dirá en su razón que el presupuesto se ignora si no está calibrado.
        depth_levels: Tramos a ejecutar, forzado. ``None`` deja decidir a la política. Es la
            perilla que el planificador podrá fijar cuando sepa cuántas capas le convienen al
            nodo; sin ella el servicio no podría obedecer un plan aunque lo recibiera.
    """

    enabled: bool = False
    policy: AdaptationPolicy = AdaptationPolicy.BALANCED
    target_latency_ms: float | None = None
    depth_levels: int | None = None

    def __post_init__(self) -> None:
        if self.target_latency_ms is not None and self.target_latency_ms <= 0.0:
            raise DataPlaneError("target_latency_ms debe ser positivo si se indica")
        if self.depth_levels is not None and self.depth_levels < 1:
            raise DataPlaneError("depth_levels debe ser al menos 1 si se indica")


@dataclass(frozen=True, slots=True)
class PlaneSettings:
    """Ajustes del plano de datos.

    Attributes:
        node_id: Identificador del nodo que publica ``Describe``.
        model: Nombre del modelo servido.
        device: Dispositivo de PyTorch (``cpu``, ``cuda:0``...).
        tokenizer: Configuración del tokenizador asociado al modelo.
        hardware: Perfil de hardware anunciado por ``Profile``.
        expert_id: Experto servido (CoE). Vacío si el nodo ejecuta el modelo base.
        adapter_id: Adaptador de telomerasa activo, si lo hay.
        harness: Adaptación al hardware dentro de ``Forward``.
    """

    node_id: str = "dataplane"
    model: str = "ncm-default"
    device: str = "cpu"
    tokenizer: TokenizerConfig = field(default_factory=TokenizerConfig)
    hardware: HardwareProfile = field(default_factory=HardwareProfile)
    expert_id: str = ""
    adapter_id: str = ""
    harness: HarnessSettings = field(default_factory=HarnessSettings)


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


class DataPlaneService(hecate_pb2_grpc.DataPlaneServicer):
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
        # Un harness por fragmento, creado al arrancar: si se construyera por petición se
        # perdería la calibración de latencia entre llamadas, que es justo lo que permite
        # recortar profundidad contra un presupuesto.
        self._harnesses: dict[int, NcmAdaptiveHarness] = {}
        if self.settings.harness.enabled:
            # Sin ``try`` a propósito: un fragmento que no exponga ``forward_depth`` es un error
            # de programación, no una condición de ejecución, y ``HarnessError`` lo dice con más
            # precisión que un ``DataPlaneError`` genérico.
            for start, fragment in self._fragments.items():
                self._harnesses[start] = NcmAdaptiveHarness(
                    fragment, self.settings.hardware, self.settings.harness.policy
                )
        self._last_reason: dict[int, str] = {}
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

    @property
    def harness_enabled(self) -> bool:
        """Si ``Forward`` adapta el fragmento al hardware."""
        return bool(self._harnesses)

    def harness_reason(self, layer_start: int) -> str:
        """Última razón de decisión del harness para ese fragmento (vacía si no hay)."""
        with self._lock:
            return self._last_reason.get(layer_start, "")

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
            "expert_id": self.settings.expert_id,
            "adapter_id": self.settings.adapter_id,
        }

    def profile(self) -> hecate_pb2.NodeProfile:
        """Perfil de hardware del nodo (equivalente a la RPC ``Profile``).

        Anuncia también la política de adaptación activa. Es información que el plano de
        control **necesita** para planificar: un nodo en ``throughput`` devuelve
        aproximaciones, y el planificador tiene que saberlo antes de encargarle trabajo. La
        dirección es nodo → plano de control porque la política depende del hardware del nodo
        y sólo el nodo lo conoce; ``--adaptation-policy`` es su entrada, no su salida.
        """
        hardware = self.settings.hardware
        return hecate_pb2.NodeProfile(
            node_id=self.settings.node_id,
            vram_gb=hardware.vram_gb,
            ram_gb=hardware.ram_gb,
            npu_tops=hardware.npu_tops,
            latency_ms=hardware.latency_ms,
            has_telomerase=hardware.has_telomerase,
            local_models=list(hardware.local_models),
            # Vacío cuando el harness está apagado: el nodo ejecuta fragmentos completos y no
            # hay política que anunciar.
            harness_policy=(
                self.settings.harness.policy.value if self.settings.harness.enabled else ""
            ),
        )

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
        self, request: hecate_pb2.DescribeRequest, context: grpc.ServicerContext
    ) -> hecate_pb2.DescribeResponse:
        """Devuelve la descripción del nodo. Se llama una vez al arrancar, fuera de ruta."""
        del request, context
        description = self.describe()
        return hecate_pb2.DescribeResponse(
            node_id=description["node_id"],
            model=description["model"],
            d_model=description["d_model"],
            layers=[hecate_pb2.LayerRange(first=first, last=last) for first, last in self.layers()],
            tokenizer_frame_dim=description["tokenizer_frame_dim"],
            tokenizer_vocab_size=description["tokenizer_vocab_size"],
            device=description["device"],
            dtype_bytes=ELEMENT_BYTES,
            expert_id=description["expert_id"],
            adapter_id=description["adapter_id"],
        )

    def Profile(
        self, request: hecate_pb2.ProfileRequest, context: grpc.ServicerContext
    ) -> hecate_pb2.NodeProfile:
        """Devuelve el perfil de hardware del nodo.

        Lo consulta el orquestador al descubrir un nodo, antes de decidir el plan o el
        crecimiento. Queda fuera de la ruta crítica.
        """
        del request, context
        return self.profile()

    def Health(
        self, request: hecate_pb2.HealthRequest, context: grpc.ServicerContext
    ) -> hecate_pb2.HealthResponse:
        """Devuelve el estado del proceso. Lo consulta el monitor del orquestador."""
        del request, context
        state = self.health()
        return hecate_pb2.HealthResponse(
            alive=state["alive"],
            load=state["load"],
            latency_ms=state["latency_ms"],
            served_requests=state["served_requests"],
            failed_requests=state["failed_requests"],
        )

    def Forward(
        self, request: hecate_pb2.ForwardRequest, context: grpc.ServicerContext
    ) -> hecate_pb2.ForwardResponse:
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
            harness = self._harnesses.get(request.layer_start)
            razon = ""
            try:
                if harness is None:
                    output = fragment(activations.to(self.settings.device))
                else:
                    adaptado = harness.forward(
                        activations.to(self.settings.device),
                        depth_levels=self.settings.harness.depth_levels,
                        target_latency_ms=self.settings.harness.target_latency_ms,
                    )
                    output = adaptado.activations
                    razon = adaptado.reason
            except (ValueError, RuntimeError, HarnessError) as exc:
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
            if razon:
                self._last_reason[request.layer_start] = razon
        trace = [self.settings.node_id] if request.want_trace else []
        if trace and razon:
            trace.append(f"harness: {razon}")
        return hecate_pb2.ForwardResponse(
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
