"""Servicio gRPC de telomerasa: el extremo de red del Pilar C.

El orquestador (Rust) es el cliente:

1. ``Extract`` en cada nodo autónomo → un ``AdapterPayload`` por nodo.
2. ``Merge`` en el nodo designado como fusionador → un payload fusionado.
3. ``Apply`` en cada nodo → todos incorporan el conocimiento colectivo.

Ninguna de las tres llamadas está en la ruta crítica de inferencia: se ejecutan cada
``merge_interval``, nunca dentro de una petición del usuario.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Sequence
from typing import Final

import grpc

from hecate.mesh.v1 import hecate_pb2, hecate_pb2_grpc
from hecate.telomerase.adapter import TelomeraseAdapter
from hecate.telomerase.codec import (
    TelomeraseError,
    bytes_to_payload,
    payload_to_bytes,
    validate_payload,
)
from hecate.telomerase.federated import merge_messages

DEFAULT_MERGE_ADAPTER_ID: Final[str] = "merged"
"""Identificador del adaptador resultante de una fusión."""


class TelomeraseService(hecate_pb2_grpc.TelomeraseServicer):
    """Implementación del servicio ``hecate.mesh.v1.Telomerase``.

    Args:
        adapter: Adaptador local del nodo. Si es ``None`` el servicio existe pero
            ``Extract`` falla con ``FAILED_PRECONDITION``: un nodo sin telomerasa no
            puede ceder carga neuronal.
        merge_adapter_id: Identificador del adaptador fusionado.

    Example:
        >>> service = TelomeraseService()
        >>> service.stats().adapters
        0
    """

    def __init__(
        self,
        adapter: TelomeraseAdapter | None = None,
        merge_adapter_id: str = DEFAULT_MERGE_ADAPTER_ID,
    ) -> None:
        self.adapter = adapter
        self.merge_adapter_id = merge_adapter_id
        self._lock = threading.Lock()
        self._extracted = 0
        self._merged = 0
        self._applied = 0
        self._last_ms = 0.0

    # ------------------------------------------------------------------ metadatos
    @property
    def has_adapter(self) -> bool:
        """``True`` si el nodo puede ceder carga neuronal."""
        return self.adapter is not None

    def stats(self) -> hecate_pb2.TelomeraseStats:
        """Contadores del subsistema, para el monitor del orquestador."""
        with self._lock:
            return hecate_pb2.TelomeraseStats(
                adapters=0 if self.adapter is None else 1,
                extracted=self._extracted,
                merged=self._merged,
                applied=self._applied,
                last_operation_ms=self._last_ms,
            )

    def _record(self, *, extracted: int = 0, merged: int = 0, applied: int = 0) -> None:
        with self._lock:
            self._extracted += extracted
            self._merged += merged
            self._applied += applied

    # ---------------------------------------------------------------------- RPCs
    def Extract(
        self, request: hecate_pb2.ExtractRequest, context: grpc.ServicerContext
    ) -> hecate_pb2.AdapterPayload:
        """Devuelve el adaptador local serializado.

        Raises:
            ``FAILED_PRECONDITION`` si el nodo no tiene telomerasa.
        """
        if self.adapter is None:
            context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "este nodo no tiene telomerasa: no puede ceder carga neuronal",
            )
            raise AssertionError("context.abort no retorna") from None  # pragma: no cover
        started = time.perf_counter()
        adapter_id = request.adapter_id or "local"
        payload = self.adapter.payload_message(adapter_id=adapter_id)
        elapsed = (time.perf_counter() - started) * 1000.0
        with self._lock:
            self._last_ms = elapsed
        self._record(extracted=1)
        return payload

    def Merge(
        self, request: hecate_pb2.MergeRequest, context: grpc.ServicerContext
    ) -> hecate_pb2.AdapterPayload:
        """Fusiona los payloads recibidos y devuelve el adaptador colectivo.

        Raises:
            ``INVALID_ARGUMENT`` si no hay payloads o alguno es incompatible.
            ``INTERNAL`` si la fusión falla por un motivo inesperado.
        """
        if not request.payloads:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "no hay payloads que fusionar")
            raise AssertionError("context.abort no retorna") from None  # pragma: no cover
        started = time.perf_counter()
        adapter_id = request.adapter_id or self.merge_adapter_id
        try:
            payloads: Sequence[hecate_pb2.AdapterPayload] = list(request.payloads)
            for payload in payloads:
                validate_payload(payload)
            merged = merge_messages(payloads, adapter_id=adapter_id)
        except TelomeraseError as exc:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise AssertionError("context.abort no retorna") from None  # pragma: no cover
        except (ValueError, RuntimeError) as exc:  # pragma: no cover - defensivo
            context.abort(grpc.StatusCode.INTERNAL, f"fallo al fusionar: {exc}")
            raise AssertionError("context.abort no retorna") from None  # pragma: no cover
        elapsed = (time.perf_counter() - started) * 1000.0
        with self._lock:
            self._last_ms = elapsed
        self._record(merged=1)
        return merged

    def Apply(
        self, request: hecate_pb2.ApplyRequest, context: grpc.ServicerContext
    ) -> hecate_pb2.ApplyResponse:
        """Inyecta un adaptador fusionado en el pipeline local.

        Raises:
            ``FAILED_PRECONDITION`` si el nodo no tiene telomerasa.
            ``INVALID_ARGUMENT`` si el payload no encaja con este fragmento.
        """
        if self.adapter is None:
            context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "este nodo no tiene telomerasa: no puede adoptar adaptadores",
            )
            raise AssertionError("context.abort no retorna") from None  # pragma: no cover
        if not request.payload.tensors:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "el payload no contiene tensores")
            raise AssertionError("context.abort no retorna") from None  # pragma: no cover
        started = time.perf_counter()
        try:
            report = self.adapter.apply_to_swarm(payload_to_bytes(request.payload))
        except TelomeraseError as exc:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
            raise AssertionError("context.abort no retorna") from None  # pragma: no cover
        elapsed = (time.perf_counter() - started) * 1000.0
        with self._lock:
            self._last_ms = elapsed
        self._record(applied=1)
        return hecate_pb2.ApplyResponse(
            applied=True,
            adapter_id=report.adapter_id,
            tensors_touched=report.tensors_touched,
            parameter_count=report.parameter_count,
        )

    def Stats(
        self, request: hecate_pb2.StatsRequest, context: grpc.ServicerContext
    ) -> hecate_pb2.TelomeraseStats:
        """Devuelve los contadores del subsistema."""
        del request, context
        return self.stats()


def merge_client_payloads(payloads: Sequence[bytes]) -> bytes:
    """Fusión local (sin red) de payloads serializados.

    Es la vía directa para fusionar en el propio nodo cuando el orquestador ya ha
    recolectado los payloads por otro canal.
    """
    return payload_to_bytes(merge_messages([bytes_to_payload(raw) for raw in payloads]))
