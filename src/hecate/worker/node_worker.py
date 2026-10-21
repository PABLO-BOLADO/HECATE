"""HECATE · demonio de nodo (modo autónomo y modo clúster).

El worker es la única pieza que sabe ejecutar capas. Su contrato es deliberadamente
pequeño:

* **Modo autónomo** (``standalone``): ejecuta todos sus fragmentos en secuencia y
  responde con las activaciones de salida. Sirve para validar un modelo en un solo
  equipo, sin red.
* **Modo clúster** (``cluster``): recibe activaciones, ejecuta el fragmento que
  corresponde a la capa indicada en la cabecera (``next_layer``) y reenvía el
  resultado al siguiente nodo del pipeline.

Un nodo puede tener **varios fragmentos** (por ejemplo, su tramo primario y una
réplica de la cabeza del modelo). El campo ``next_layer`` del protocolo indica qué
fragmento debe ejecutarse, lo que permite que una réplica atienda una petición que
empieza en la capa 0 sin ejecutar capas que no le corresponden.

Protocolo de red (TCP): ``[uint32 longitud][uint32 longitud_cabecera][JSON][payload]``.
El payload son activaciones ``rows x cols`` en ``float32`` big-endian, de modo que un
nodo x86 y otro ARM intercambian bytes sin ambigüedad.
"""

from __future__ import annotations

import contextlib
import json
import socket
import struct
import threading
import time
from collections.abc import Mapping, Sequence
from typing import Any, Final, Literal

from hecate.ncm_transformer.layer_fragment import (
    FragmentConfig,
    NcmLayerFragment,
    decode_activations,
    encode_activations,
)
from hecate.scheduler.weighted_sharding import LayerRange, NodeCapacity, ShardingPlan, merge_ranges

WorkerMode = Literal["standalone", "cluster"]

PROTOCOL_VERSION: Final[int] = 1
"""Versión del protocolo; viaja en cada cabecera para detectar desalineaciones."""

MAX_FRAME_BYTES: Final[int] = 64 * 1024 * 1024
"""Tamaño máximo aceptado de una cabecera + payload (64 MiB)."""

OP_FORWARD: Final[str] = "forward"
OP_RESULT: Final[str] = "forward_result"
OP_HEALTH: Final[str] = "health"
OP_SHUTDOWN: Final[str] = "shutdown"
OP_ERROR: Final[str] = "error"

EWMA_ALPHA: Final[float] = 0.3
"""Factor de suavizado del EWMA de latencia por nodo."""


class WorkerError(RuntimeError):
    """Fallo de configuración o de protocolo en un nodo."""


# --------------------------------------------------------------------- transporte
def send_message(sock: socket.socket, header: Mapping[str, object], payload: bytes = b"") -> None:
    """Envía una cabecera JSON y un payload binario en un único mensaje.

    Args:
        sock: Socket conectado.
        header: Cabecera serializable a JSON.
        payload: Bytes de activaciones (puede estar vacío).

    Raises:
        WorkerError: Si la cabecera no es serializable o el mensaje es demasiado grande.
    """
    try:
        body = json.dumps(header, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:  # pragma: no cover - defensivo
        raise WorkerError(f"cabecera no serializable: {exc}") from exc
    frame_length = len(body) + len(payload)
    if frame_length > MAX_FRAME_BYTES:
        raise WorkerError(f"mensaje de {frame_length} bytes supera el máximo permitido")
    sock.sendall(struct.pack("!II", frame_length, len(body)) + body + payload)


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    """Lee exactamente ``size`` bytes o lanza :class:`ConnectionError`."""
    chunks = bytearray()
    while len(chunks) < size:
        chunk = sock.recv(size - len(chunks))
        if not chunk:
            raise ConnectionError("conexión cerrada por el par")
        chunks.extend(chunk)
    return bytes(chunks)


def recv_message(sock: socket.socket) -> tuple[dict[str, Any], bytes]:
    """Recibe un mensaje completo.

    Returns:
        ``(cabecera, payload)``.

    Raises:
        ConnectionError: Si el par cierra la conexión.
        WorkerError: Si el mensaje está mal formado o excede el límite.
    """
    prefix = _recv_exact(sock, 8)
    frame_length, header_length = struct.unpack("!II", prefix)
    if frame_length > MAX_FRAME_BYTES or header_length > frame_length:
        raise WorkerError(f"trama inválida: {frame_length} bytes, cabecera de {header_length}")
    body = _recv_exact(sock, frame_length)
    payload = body[header_length:]
    try:
        header = json.loads(body[:header_length].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WorkerError(f"cabecera ilegible: {exc}") from exc
    if not isinstance(header, dict):
        raise WorkerError("la cabecera debe ser un objeto JSON")
    return header, payload


def request(
    host: str,
    port: int,
    header: Mapping[str, object],
    payload: bytes = b"",
    *,
    timeout: float = 5.0,
) -> tuple[dict[str, Any], bytes]:
    """Abre una conexión, envía un mensaje y devuelve la respuesta.

    Args:
        host: Dirección del nodo.
        port: Puerto del nodo.
        header: Cabecera de la petición.
        payload: Payload binario.
        timeout: Tiempo máximo de espera en segundos.

    Returns:
        ``(cabecera_respuesta, payload_respuesta)``.

    Raises:
        WorkerError: Si el nodo responde con un error o no contesta a tiempo.
    """
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            send_message(sock, header, payload)
            response_header, response_payload = recv_message(sock)
    except (OSError, ConnectionError, TimeoutError) as exc:
        raise WorkerError(f"{host}:{port} inaccesible: {exc}") from exc
    if response_header.get("op") == OP_ERROR:
        raise WorkerError(f"{host}:{port} devolvió error: {response_header.get('error')}")
    return response_header, response_payload


class NodeWorker:
    """Demonio de un nodo HECATE.

    Args:
        node_id: Identificador único del nodo.
        mode: ``"standalone"`` (sin reenvío) o ``"cluster"`` (pipeline).
        fragment: Fragmento único, útil en pruebas y en modo autónomo. Si se indica,
            sustituye a los fragmentos deducidos del plan.
        capacity: Capacidades declaradas del nodo (opcional).
        plan: Plan de reparto vigente; define qué fragmentos ejecuta el nodo.
        host: Interfaz de escucha.
        port: Puerto de escucha (``0`` = asignado por el sistema operativo).
        next_hop: ``(host, puerto)`` del siguiente nodo del pipeline.
        request_timeout: Timeout de las conexiones salientes.
        target_latency_ms: Latencia objetivo con la que se normaliza la carga.
        max_concurrent: Peticiones simultáneas que representan carga 1.0.

    Raises:
        WorkerError: Si la configuración es incoherente.

    Example:
        >>> worker = NodeWorker("nodo-a", mode="standalone")
        >>> worker.port > 0
        True
        >>> worker.stop()
    """

    def __init__(
        self,
        node_id: str,
        mode: WorkerMode = "standalone",
        *,
        fragment: NcmLayerFragment | None = None,
        capacity: NodeCapacity | None = None,
        plan: ShardingPlan | None = None,
        host: str = "127.0.0.1",
        port: int = 0,
        next_hop: tuple[str, int] | None = None,
        request_timeout: float = 5.0,
        target_latency_ms: float = 25.0,
        max_concurrent: int = 4,
    ) -> None:
        if not node_id:
            raise WorkerError("node_id no puede estar vacío")
        if mode not in ("standalone", "cluster"):
            raise WorkerError(f"modo desconocido: {mode}")
        if not 0 <= port <= 65535:
            raise WorkerError(f"puerto fuera de rango: {port}")
        if request_timeout <= 0:
            raise WorkerError("request_timeout debe ser positivo")
        if target_latency_ms <= 0 or max_concurrent <= 0:
            raise WorkerError("target_latency_ms y max_concurrent deben ser positivos")

        self.node_id = node_id
        self.mode: WorkerMode = mode
        self.capacity = capacity or NodeCapacity(node_id=node_id, vram_gb=0.0, ram_gb=0.0)
        self.plan = plan
        self.host = host
        self.request_timeout = request_timeout
        self.target_latency_ms = target_latency_ms
        self.max_concurrent = max_concurrent

        if fragment is not None:
            layer_range: LayerRange = (fragment.config.layer_start, fragment.config.layer_end)
            self._fragments: dict[LayerRange, NcmLayerFragment] = {layer_range: fragment}
        else:
            self._fragments = self._build_fragments(plan)
        if not self._fragments:  # pragma: no cover - invariante
            raise WorkerError(f"{node_id}: el nodo no tiene ningún fragmento asignado")
        self.layers: list[LayerRange] = sorted(self._fragments)

        self._next_hop = next_hop
        self._routing: dict[int, tuple[str, int]] = {}
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self._server.bind((host, port))
            self._server.listen(16)
        except OSError as exc:
            self._server.close()
            raise WorkerError(f"no se pudo escuchar en {host}:{port}: {exc}") from exc
        bound_host, bound_port = self._server.getsockname()[:2]
        self.host = str(bound_host)
        self.port = int(bound_port)

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._connections: list[threading.Thread] = []
        self._lock = threading.Lock()
        self._in_flight = 0
        self._ewma_latency_ms = 0.0
        self._served_requests = 0
        self._failed_requests = 0
        self._started = False

    # ------------------------------------------------------------- configuración
    def _build_fragments(self, plan: ShardingPlan | None) -> dict[LayerRange, NcmLayerFragment]:
        """Crea un fragmento determinista por cada rango de capas asignado al nodo."""
        if plan is None:
            return {(0, 0): NcmLayerFragment(FragmentConfig(seed=1103))}
        fragments: dict[LayerRange, NcmLayerFragment] = {}
        for layer_range in merge_ranges(list(plan.assignments.get(self.node_id, []))):
            config = FragmentConfig(
                layer_start=layer_range[0], layer_end=layer_range[1], seed=1103 + layer_range[0]
            )
            fragments[layer_range] = NcmLayerFragment(config)
        return fragments

    @property
    def fragments(self) -> dict[LayerRange, NcmLayerFragment]:
        """Fragmentos que ejecuta el nodo, indexados por su rango de capas."""
        return dict(self._fragments)

    @property
    def fragment(self) -> NcmLayerFragment:
        """Primer fragmento del nodo (atajo para inspección y pruebas)."""
        return self._fragments[self.layers[0]]

    @property
    def d_model(self) -> int:
        """Dimensión de activaciones esperada por el nodo."""
        return self.fragment.d_model

    @property
    def first_layer(self) -> int:
        """Primera capa que puede ejecutar el nodo."""
        return min(first for first, _ in self.layers)

    @property
    def last_layer(self) -> int:
        """Última capa que puede ejecutar el nodo."""
        return max(last for _, last in self.layers)

    def fragment_for(self, layer: int) -> NcmLayerFragment:
        """Devuelve el fragmento que **empieza** en ``layer``.

        Un fragmento se ejecuta completo, así que un nodo solo puede tomar el relevo en
        la primera capa de uno de sus fragmentos. Entrar en mitad de un fragmento
        ejecutaría capas que otro nodo ya ha calculado.

        Raises:
            WorkerError: Si el nodo no tiene un fragmento que empiece en esa capa.
        """
        for (first, _), fragment in self._fragments.items():
            if first == layer:
                return fragment
        raise WorkerError(
            f"{self.node_id} no puede empezar en la capa {layer} (fragmentos: {self.layers})"
        )

    def set_next_hop(self, host: str | None, port: int | None) -> None:
        """Actualiza el destino único del pipeline (``None`` = último nodo)."""
        self._next_hop = None if host is None or port is None else (host, port)

    def set_routing_table(self, table: Mapping[int, tuple[str, int]]) -> None:
        """Define el destino por capa de salida.

        Un nodo puede aparecer más de una vez en la cadena (por ejemplo, sirviendo la
        cabeza replicada y, más adelante, la cola). En ese caso no basta un *next hop*
        único: tras ejecutar el fragmento que termina en la capa ``L`` hay que ir a un
        nodo u otro según ``L + 1``. Con una tabla vacía se usa ``set_next_hop``.

        Args:
            table: Mapa ``capa_siguiente -> (host, puerto)``.
        """
        self._routing = {
            int(layer): (str(host), int(port)) for layer, (host, port) in table.items()
        }

    def _hop_for(self, next_layer: int) -> tuple[str, int] | None:
        """Destino del reenvío para la capa ``next_layer``."""
        if self._routing:
            return self._routing.get(next_layer)
        return self._next_hop

    def set_plan(self, plan: ShardingPlan) -> None:
        """Adopta un plan nuevo regenerando los fragmentos de forma determinista.

        En un despliegue real esto equivale a recargar los pesos del fragmento; aquí
        los pesos se derivan de la semilla, así que la operación es instantánea y
        reproducible.
        """
        self.plan = plan
        self._fragments = self._build_fragments(plan)
        if not self._fragments:
            raise WorkerError(f"{self.node_id} no tiene capas en el plan nuevo")
        self.layers = sorted(self._fragments)

    @property
    def address(self) -> tuple[str, int]:
        """Dirección de escucha efectiva del nodo."""
        return (self.host, self.port)

    @property
    def next_hop(self) -> tuple[str, int] | None:
        """Destino del reenvío, si lo hay."""
        return self._next_hop

    @property
    def is_running(self) -> bool:
        """``True`` si el bucle de aceptación está activo."""
        return self._started and not self._stop_event.is_set()

    # ------------------------------------------------------------- ciclo de vida
    def start(self) -> NodeWorker:
        """Arranca el bucle de aceptación en un hilo demonio y devuelve ``self``."""
        if self._started:
            return self
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._accept_loop, name=f"hecate-{self.node_id}", daemon=True
        )
        self._thread.start()
        self._started = True
        return self

    def serve_forever(self) -> None:
        """Bloquea el hilo llamante sirviendo peticiones hasta :meth:`stop`.

        Raises:
            WorkerError: Si el nodo ya estaba cerrado.
        """
        if self._stop_event.is_set():
            raise WorkerError("el nodo está detenido; crea uno nuevo para servir")
        self._started = True
        self._accept_loop()

    def stop(self, *, timeout: float = 2.0) -> None:
        """Detiene el nodo, cierra el socket y espera a los hilos de conexión."""
        self._stop_event.set()
        with contextlib.suppress(OSError):  # ya cerrado por otra llamada a stop()
            self._server.close()
        current = threading.current_thread()
        if self._thread is not None and self._thread is not current:
            self._thread.join(timeout=timeout)
        with self._lock:
            connections = list(self._connections)
        for connection in connections:
            if connection is not current:
                connection.join(timeout=timeout)
        self._started = False

    def __enter__(self) -> NodeWorker:
        return self.start()

    def __exit__(self, *exc_info: object) -> None:
        self.stop()

    def _accept_loop(self) -> None:
        """Acepta conexiones hasta que se cierre el socket."""
        while not self._stop_event.is_set():
            try:
                connection, _ = self._server.accept()
            except OSError:
                break
            thread = threading.Thread(
                target=self._serve_connection,
                args=(connection,),
                name=f"hecate-{self.node_id}-conn",
                daemon=True,
            )
            with self._lock:
                self._connections.append(thread)
            thread.start()

    def _serve_connection(self, connection: socket.socket) -> None:
        """Atiende todas las peticiones de una conexión."""
        with connection:
            connection.settimeout(self.request_timeout)
            while not self._stop_event.is_set():
                try:
                    header, payload = recv_message(connection)
                except (ConnectionError, TimeoutError, OSError):
                    return
                except WorkerError as exc:  # pragma: no cover - protocolo corrupto
                    self._safe_reply(connection, {"op": OP_ERROR, "error": str(exc)})
                    return
                if not self._dispatch(connection, header, payload):
                    return

    def _safe_reply(
        self, connection: socket.socket, header: Mapping[str, object], payload: bytes = b""
    ) -> None:
        """Responde sin propagar errores de escritura (el cliente puede haberse ido)."""
        try:
            send_message(connection, {"protocol": PROTOCOL_VERSION, **header}, payload)
        except (OSError, WorkerError):  # pragma: no cover - cliente desconectado
            return

    def _dispatch(
        self, connection: socket.socket, header: Mapping[str, Any], payload: bytes
    ) -> bool:
        """Ejecuta la operación pedida. Devuelve ``False`` para cerrar la conexión."""
        op = header.get("op")
        if op == OP_HEALTH:
            self._safe_reply(
                connection,
                {"op": OP_HEALTH, "request_id": header.get("request_id"), **self.health_check()},
            )
            return True
        if op == OP_SHUTDOWN:
            self._safe_reply(connection, {"op": OP_SHUTDOWN, "node_id": self.node_id})
            self.stop()
            return False
        if op == OP_FORWARD:
            start = time.perf_counter()
            try:
                response_header, response_payload = self._handle_forward(header, payload)
            except WorkerError as exc:
                self._record_failure()
                self._safe_reply(
                    connection,
                    {"op": OP_ERROR, "request_id": header.get("request_id"), "error": str(exc)},
                )
                return True
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            response_header.setdefault("request_id", header.get("request_id"))
            response_header.setdefault("total_latency_ms", round(elapsed_ms, 3))
            self._safe_reply(connection, response_header, response_payload)
            return True
        self._safe_reply(
            connection,
            {
                "op": OP_ERROR,
                "request_id": header.get("request_id"),
                "error": f"operación desconocida: {op}",
            },
        )
        return True

    # ------------------------------------------------------------------ ejecución
    def process(
        self, activations: Sequence[Sequence[float]], layer: int | None = None
    ) -> list[list[float]]:
        """Ejecuta capas del nodo midiendo la latencia (EWMA).

        Args:
            activations: Secuencia ``[tokens][d_model]``.
            layer: Capa por la que empieza la petición. ``None`` ejecuta todos los
                fragmentos en orden ascendente (modo autónomo).

        Returns:
            Activaciones de salida.

        Raises:
            WorkerError: Si no hay fragmento para esa capa o el fragmento rechaza la entrada.
        """
        start = time.perf_counter()
        with self._lock:
            self._in_flight += 1
        succeeded = False
        try:
            if layer is None:
                output = [list(token) for token in activations]
                for _, fragment in sorted(self._fragments.items()):
                    output = fragment.forward(output)
            else:
                output = self.fragment_for(layer).forward(activations)
            succeeded = True
        except ValueError as exc:
            raise WorkerError(f"{self.node_id}: {exc}") from exc
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            with self._lock:
                self._in_flight -= 1
                self._ewma_latency_ms = (
                    elapsed_ms
                    if self._ewma_latency_ms == 0.0
                    else EWMA_ALPHA * elapsed_ms + (1.0 - EWMA_ALPHA) * self._ewma_latency_ms
                )
                if succeeded:
                    self._served_requests += 1
        return output

    def infer(self, activations: Sequence[Sequence[float]]) -> list[list[float]]:
        """Ejecuta todos los fragmentos locales (modo autónomo)."""
        return self.process(activations)

    def _handle_forward(
        self, header: Mapping[str, Any], payload: bytes
    ) -> tuple[dict[str, Any], bytes]:
        """Decodifica activaciones, ejecuta el fragmento correcto y reenvía o responde."""
        try:
            rows = int(header["rows"])
            cols = int(header["cols"])
        except (KeyError, TypeError, ValueError) as exc:
            raise WorkerError(f"cabecera forward incompleta: {exc}") from exc
        try:
            next_layer = int(header.get("next_layer", self.first_layer))
        except (TypeError, ValueError) as exc:
            raise WorkerError(f"next_layer inválido: {exc}") from exc
        try:
            activations = decode_activations(payload, rows, cols)
        except ValueError as exc:
            raise WorkerError(f"payload de activaciones inválido: {exc}") from exc
        if cols != self.d_model:
            raise WorkerError(f"{self.node_id} espera d_model={self.d_model}, recibió {cols}")

        fragment = self.fragment_for(next_layer)
        output = self.process(activations, next_layer)
        out_payload, out_rows, out_cols = encode_activations(output)
        trace = [str(node) for node in header.get("trace", [])]
        trace.append(self.node_id)
        processed_to = fragment.config.layer_end + 1
        hop = self._hop_for(processed_to)

        if self.mode == "cluster" and hop is not None:
            upstream_header: dict[str, object] = {
                "op": OP_FORWARD,
                "protocol": PROTOCOL_VERSION,
                "request_id": header.get("request_id"),
                "rows": out_rows,
                "cols": out_cols,
                "next_layer": processed_to,
                "trace": trace,
            }
            try:
                return request(
                    hop[0],
                    hop[1],
                    upstream_header,
                    out_payload,
                    timeout=self.request_timeout,
                )
            except WorkerError as exc:
                raise WorkerError(f"{self.node_id} no pudo reenviar a {hop}: {exc}") from exc

        return (
            {
                "op": OP_RESULT,
                "protocol": PROTOCOL_VERSION,
                "node_id": self.node_id,
                "rows": out_rows,
                "cols": out_cols,
                "layers": [list(rng) for rng in self.layers],
                "last_layer": fragment.config.layer_end,
                "trace": trace,
                "load": round(self._current_load(), 4),
                "latency_ms": round(self._ewma_latency_ms, 3),
            },
            out_payload,
        )

    def _record_failure(self) -> None:
        """Contabiliza una petición fallida sin tocar el EWMA de latencia."""
        with self._lock:
            self._failed_requests += 1

    def _current_load(self) -> float:
        """Carga normalizada: mitad por concurrencia, mitad por latencia relativa."""
        with self._lock:
            in_flight = self._in_flight
            latency = self._ewma_latency_ms
        concurrency = in_flight / self.max_concurrent
        latency_ratio = latency / self.target_latency_ms if self.target_latency_ms else 0.0
        return min(1.0, 0.5 * concurrency + 0.5 * latency_ratio)

    # ------------------------------------------------------------------ salud
    def health_check(self) -> dict[str, Any]:
        """Estado del nodo para el orquestador.

        Returns:
            Diccionario con ``alive``, ``load`` y ``latency_ms`` (contrato mínimo) más
            metadatos útiles para el enrutamiento.
        """
        with self._lock:
            served = self._served_requests
            failed = self._failed_requests
            ewma = self._ewma_latency_ms
        return {
            "alive": not self._stop_event.is_set(),
            "load": round(self._current_load(), 4),
            "latency_ms": round(ewma, 3),
            "node_id": self.node_id,
            "mode": self.mode,
            "served_requests": served,
            "failed_requests": failed,
            "layers": [list(rng) for rng in self.layers],
            "d_model": self.d_model,
            "next_hop": list(self._next_hop) if self._next_hop else None,
        }

    def remote_health(self, *, timeout: float | None = None) -> dict[str, Any]:
        """Consulta la salud del nodo a través de su socket TCP.

        Raises:
            WorkerError: Si el nodo no responde.
        """
        header, _ = request(
            self.host,
            self.port,
            {"op": OP_HEALTH, "protocol": PROTOCOL_VERSION},
            timeout=self.request_timeout if timeout is None else timeout,
        )
        return header

    # ------------------------------------------------------------- cliente helper
    def send_activations(
        self,
        activations: Sequence[Sequence[float]],
        *,
        request_id: str | None = None,
        timeout: float | None = None,
    ) -> tuple[dict[str, Any], list[list[float]]]:
        """Envía activaciones al pipeline que empieza en este nodo.

        Args:
            activations: Secuencia ``[tokens][d_model]``.
            request_id: Identificador opcional para trazar la petición.
            timeout: Timeout de red en segundos.

        Returns:
            ``(cabecera_respuesta, activaciones_respuesta)``.

        Raises:
            WorkerError: Si el nodo está parado, rechaza la entrada o no responde.
        """
        payload, rows, cols = encode_activations(activations)
        header, response_payload = request(
            self.host,
            self.port,
            {
                "op": OP_FORWARD,
                "protocol": PROTOCOL_VERSION,
                "request_id": request_id,
                "rows": rows,
                "cols": cols,
                "next_layer": self.first_layer,
                "trace": [],
            },
            payload,
            timeout=self.request_timeout if timeout is None else timeout,
        )
        out_rows = int(header.get("rows", 0))
        out_cols = int(header.get("cols", 0))
        return header, decode_activations(response_payload, out_rows, out_cols)
