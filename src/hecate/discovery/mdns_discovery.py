"""HECATE · descubrimiento de nodos por mDNS (zeroconf).

Cada nodo anuncia su presencia en la LAN con el tipo de servicio
``_hecate._tcp.local.`` y publica en sus propiedades TXT: identificador, puerto y
capacidades declaradas (VRAM, RAM, NPU, latencia). El resto de nodos escucha y
mantiene un :class:`NodeRegistry` actualizado.

``zeroconf`` es una dependencia **opcional**: si no está instalada, el módulo se
importa igualmente y :class:`MdnsDiscovery` falla con un error explícito, de forma
que un clúster puede arrancar con una lista de semillas estáticas (``seed_nodes``)
sin mDNS.
"""

from __future__ import annotations

import json
import socket
import threading
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from hecate.scheduler.weighted_sharding import NodeCapacity

SERVICE_TYPE: Final[str] = "_hecate._tcp.local."
"""Tipo de servicio mDNS anunciado por cada nodo HECATE."""

DEFAULT_TTL_SECONDS: Final[float] = 60.0
"""Antigüedad a partir de la cual un nodo anunciado se considera obsoleto."""


class DiscoveryError(RuntimeError):
    """Error genérico del subsistema de descubrimiento."""


class DiscoveryUnavailable(DiscoveryError):
    """mDNS no está disponible (falta ``zeroconf`` o el puerto no es anunciable)."""


@dataclass(slots=True)
class DiscoveredNode:
    """Nodo observado en la LAN.

    Attributes:
        node_id: Identificador anunciado.
        host: Dirección IP anunciada.
        port: Puerto TCP del worker.
        capacities: Capacidades declaradas (``vram_gb``, ``ram_gb``, ``npu_tops``...).
        last_seen: Marca de tiempo ``time.time()`` de la última observación.
        source: ``"mdns"`` para anuncios reales, ``"seed"`` para semillas estáticas.
    """

    node_id: str
    host: str
    port: int
    capacities: dict[str, float] = field(default_factory=dict)
    last_seen: float = field(default_factory=time.time)
    source: str = "mdns"

    def to_node_capacity(self) -> NodeCapacity:
        """Convierte el anuncio en un :class:`NodeCapacity` para el planificador."""
        return NodeCapacity(
            node_id=self.node_id,
            vram_gb=self.capacities.get("vram_gb", 0.0),
            ram_gb=self.capacities.get("ram_gb", 0.0),
            npu_tops=self.capacities.get("npu_tops", 0.0),
            latency_ms=self.capacities.get("latency_ms", 1.0),
            current_load=min(1.0, max(0.0, self.capacities.get("current_load", 0.0))),
            host=self.host,
            port=self.port,
        )

    def to_dict(self) -> dict[str, object]:
        """Serializa el anuncio para logs o API de estado."""
        return {
            "node_id": self.node_id,
            "host": self.host,
            "port": self.port,
            "capacities": dict(self.capacities),
            "last_seen": round(self.last_seen, 3),
            "source": self.source,
        }


class NodeRegistry:
    """Registro thread-safe de nodos vivos.

    Args:
        ttl_seconds: Antigüedad máxima antes de considerar un nodo obsoleto.
    """

    def __init__(self, ttl_seconds: float = DEFAULT_TTL_SECONDS) -> None:
        if ttl_seconds <= 0:
            raise DiscoveryError("ttl_seconds debe ser positivo")
        self.ttl_seconds = ttl_seconds
        self._nodes: dict[str, DiscoveredNode] = {}
        self._lock = threading.RLock()

    def __len__(self) -> int:
        with self._lock:
            return len(self._nodes)

    def __contains__(self, node_id: object) -> bool:
        with self._lock:
            return node_id in self._nodes

    def upsert(self, node: DiscoveredNode) -> DiscoveredNode:
        """Inserta o actualiza un nodo, refrescando ``last_seen``."""
        node.last_seen = time.time()
        with self._lock:
            self._nodes[node.node_id] = node
        return node

    def add_seed(
        self, node_id: str, host: str, port: int, capacities: Mapping[str, float] | None = None
    ) -> DiscoveredNode:
        """Registra un nodo semilla (clúster sin mDNS)."""
        return self.upsert(
            DiscoveredNode(
                node_id=node_id,
                host=host,
                port=port,
                capacities=dict(capacities or {}),
                source="seed",
            )
        )

    def get(self, node_id: str) -> DiscoveredNode | None:
        """Devuelve el nodo o ``None`` si no está registrado."""
        with self._lock:
            return self._nodes.get(node_id)

    def remove(self, node_id: str) -> bool:
        """Elimina un nodo. Devuelve ``True`` si existía."""
        with self._lock:
            return self._nodes.pop(node_id, None) is not None

    def prune(self, *, now: float | None = None) -> list[str]:
        """Elimina nodos obsoletos y devuelve sus identificadores."""
        reference = time.time() if now is None else now
        with self._lock:
            stale = [
                node_id
                for node_id, node in self._nodes.items()
                if reference - node.last_seen > self.ttl_seconds
            ]
            for node_id in stale:
                del self._nodes[node_id]
        return stale

    def snapshot(self) -> list[DiscoveredNode]:
        """Copia ordenada (por ``node_id``) de los nodos registrados."""
        with self._lock:
            return sorted(self._nodes.values(), key=lambda node: node.node_id)

    def capacities(self) -> list[NodeCapacity]:
        """Capacidades listas para pasarlas al planificador."""
        return [node.to_node_capacity() for node in self.snapshot()]


def _load_zeroconf() -> tuple[Any, Any, Any]:
    """Importa zeroconf de forma perezosa.

    Returns:
        ``(ServiceBrowser, ServiceInfo, Zeroconf)``.

    Raises:
        DiscoveryUnavailable: Si la dependencia opcional no está instalada.
    """
    try:
        from zeroconf import ServiceBrowser, ServiceInfo, Zeroconf  # noqa: PLC0415
    except ImportError as exc:
        raise DiscoveryUnavailable(
            "mDNS requiere la dependencia opcional: pip install 'hecate[discovery]'"
        ) from exc
    return ServiceBrowser, ServiceInfo, Zeroconf


def _decode_txt(value: object) -> str:
    """Normaliza un valor TXT de zeroconf (``bytes``, ``str`` o ``None``) a texto."""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, str):
        return value
    return ""


def _local_ip(target: str = "8.8.8.8", port: int = 80) -> str:
    """Obtiene la IP local usada para salir a la LAN (sin enviar tráfico)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect((target, port))
        return str(probe.getsockname()[0])
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:  # pragma: no cover - entorno sin red
            return "127.0.0.1"
    finally:
        probe.close()


class MdnsDiscovery:
    """Anuncia el nodo local y descubre otros nodos HECATE en la LAN.

    Args:
        node_id: Identificador del nodo local.
        port: Puerto TCP del worker local (no puede ser 0: hay que anunciarlo).
        capacities: Capacidades declaradas, publicadas en las propiedades TXT.
        registry: Registro compartido; si es ``None`` se crea uno nuevo.
        service_type: Tipo de servicio mDNS.
        advertise_host: IP a anunciar; ``None`` detecta la IP de la LAN.
        seed_nodes: Nodos conocidos de antemano (``(node_id, host, port)``).

    Raises:
        DiscoveryError: Si el puerto no es anunciable.
    """

    def __init__(
        self,
        node_id: str,
        port: int,
        capacities: Mapping[str, float] | None = None,
        *,
        registry: NodeRegistry | None = None,
        service_type: str = SERVICE_TYPE,
        advertise_host: str | None = None,
        seed_nodes: Iterable[tuple[str, str, int]] = (),
    ) -> None:
        if not node_id:
            raise DiscoveryError("node_id no puede estar vacío")
        if not 0 < port <= 65535:
            raise DiscoveryError("el puerto anunciado debe estar en 1..65535")
        self.node_id = node_id
        self.port = port
        self.capacities = {key: float(value) for key, value in (capacities or {}).items()}
        self.service_type = service_type
        self.registry = registry or NodeRegistry()
        self._advertise_host = advertise_host
        for seed_id, seed_host, seed_port in seed_nodes:
            self.registry.add_seed(seed_id, seed_host, seed_port)
        self._zc: Any = None
        self._browser: Any = None
        self._service_info: Any = None
        self._running = False
        self._lock = threading.RLock()

    @property
    def service_name(self) -> str:
        """Nombre completo del servicio anunciado."""
        return f"{self.node_id}.{self.service_type}"

    @property
    def running(self) -> bool:
        """``True`` si el anuncio y el navegador mDNS están activos."""
        return self._running

    def start(self) -> None:
        """Publica el servicio local y arranca el navegador mDNS.

        Raises:
            DiscoveryUnavailable: Si falta ``zeroconf``.
            DiscoveryError: Si ya estaba arrancado.
        """
        with self._lock:
            if self._running:
                raise DiscoveryError("el descubrimiento ya está arrancado")
            service_browser, service_info_cls, zeroconf_cls = _load_zeroconf()
            host = self._advertise_host or _local_ip()
            zeroconf = zeroconf_cls()
            properties = {
                "node_id": self.node_id,
                "capacities": json.dumps(self.capacities, sort_keys=True),
                "protocol": "1",
            }
            info = service_info_cls(
                type_=self.service_type,
                name=self.service_name,
                addresses=[socket.inet_aton(host)],
                port=self.port,
                properties=properties,
                server=f"{self.node_id}.local.",
            )
            zeroconf.register_service(info)
            browser = service_browser(
                zeroconf,
                self.service_type,
                handlers=[self._on_service_state_change],
            )
            self._zc = zeroconf
            self._service_info = info
            self._browser = browser
            self._running = True
            self.registry.upsert(
                DiscoveredNode(
                    node_id=self.node_id,
                    host=host,
                    port=self.port,
                    capacities=dict(self.capacities),
                )
            )

    def stop(self) -> None:
        """Retira el anuncio y detiene el navegador. Es idempotente."""
        with self._lock:
            browser, zeroconf, info = self._browser, self._zc, self._service_info
            self._browser = None
            self._zc = None
            self._service_info = None
            self._running = False
        if browser is not None:
            cancel = getattr(browser, "cancel", None)
            if callable(cancel):
                cancel()
        if zeroconf is not None:
            if info is not None:
                unregister = getattr(zeroconf, "unregister_service", None)
                if callable(unregister):
                    unregister(info)
            close = getattr(zeroconf, "close", None)
            if callable(close):
                close()

    def _on_service_state_change(
        self, zeroconf: object, service_type: str, name: str, state_change: object
    ) -> None:
        """Callback invocado por zeroconf al aparecer, cambiar o desaparecer un servicio."""
        state = getattr(state_change, "name", str(state_change)).lower()
        if "removed" in state:
            node_id = name.split(".", 1)[0]
            if node_id != self.node_id:
                self.registry.remove(node_id)
            return
        if "added" in state or "updated" in state:
            self._refresh(zeroconf, service_type, name)

    def _refresh(self, zeroconf: object, service_type: str, name: str) -> DiscoveredNode | None:
        """Lee la información publicada de un servicio y la registra."""
        get_info = getattr(zeroconf, "get_service_info", None)
        if not callable(get_info):
            return None
        info = get_info(service_type, name, 3000)
        if info is None:
            return None
        properties = getattr(info, "properties", {}) or {}
        node_id = (
            _decode_txt(properties.get(b"node_id", properties.get("node_id")))
            or name.split(".", 1)[0]
        )
        raw_capacities = _decode_txt(properties.get(b"capacities", properties.get("capacities")))
        capacities: dict[str, float] = {}
        if raw_capacities:
            try:
                parsed = json.loads(raw_capacities)
            except json.JSONDecodeError:
                parsed = {}
            if isinstance(parsed, dict):
                capacities = {
                    str(key): float(value)
                    for key, value in parsed.items()
                    if isinstance(value, (int, float))
                }
        addresses = list(getattr(info, "parsed_addresses", lambda: [])())
        host = addresses[0] if addresses else ""
        port = int(getattr(info, "port", 0))
        if not host or port <= 0:
            return None
        node = DiscoveredNode(
            node_id=node_id,
            host=host,
            port=port,
            capacities=capacities,
            source="mdns",
        )
        if node_id != self.node_id:
            return self.registry.upsert(node)
        return node

    def discover(self, *, timeout: float = 2.0) -> list[DiscoveredNode]:
        """Arranca (si hace falta), espera ``timeout`` segundos y devuelve los nodos.

        Args:
            timeout: Ventana de escucha en segundos.

        Returns:
            Instantánea ordenada del registro, incluido el nodo local.

        Raises:
            DiscoveryError: Si ``timeout`` no es positivo.
        """
        if timeout <= 0:
            raise DiscoveryError("timeout debe ser positivo")
        if not self._running:
            self.start()
        time.sleep(timeout)
        return self.registry.snapshot()

    def scan(self) -> list[DiscoveredNode]:
        """Devuelve los nodos registrados sin bloquear (para bucles de monitorización)."""
        self.registry.prune()
        return self.registry.snapshot()

    def __enter__(self) -> MdnsDiscovery:
        self.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.stop()
