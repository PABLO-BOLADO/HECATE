"""HECATE · orquestador del clúster.

Responsabilidades:

1. Construir el :class:`ShardingPlan` a partir de las capacidades declaradas.
2. Desplegar un :class:`NodeWorker` por nodo, encadenando los *next hop* del pipeline.
3. Vigilar la salud de cada nodo por TCP y, ante una caída, invocar
   :func:`hecate.router.cost_aware_router.failover`.
4. Reasignar el pipeline: si hay réplica, se empalma en la ruta; si no, se redistribuyen
   las capas entre los supervivientes y se degrada el modelo a uno más pequeño.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from hecate.ncm_transformer.layer_fragment import (
    NcmLayerFragment,
    decode_activations,
    encode_activations,
)
from hecate.router.cost_aware_router import (
    NodeState,
    NoRouteAvailable,
    Route,
    RouteWeights,
    RoutingFailure,
    RoutingRequest,
    failover,
    score_route,
)
from hecate.scheduler.weighted_sharding import (
    DEFAULT_WEIGHTS,
    NodeCapacity,
    ShardingError,
    ShardingPlan,
    assign_layers,
    capacity_score,
    rebalance,
)
from hecate.worker.node_worker import (
    OP_FORWARD,
    PROTOCOL_VERSION,
    NodeWorker,
    WorkerError,
    request,
)

ClusterState = str
"""Estados del orquestador: ``initializing``, ``healthy``, ``degraded``, ``failed``, ``stopped``."""

DEFAULT_BASE_PORT: Final[int] = 17010
"""Primer puerto del rango que usa el orquestador cuando el nodo no fija uno."""


class ClusterError(RuntimeError):
    """Fallo de despliegue o de topología del clúster."""


@dataclass(slots=True)
class ClusterEvent:
    """Evento del clúster (útil para logs y para la API de estado).

    Attributes:
        timestamp: Momento del evento (``time.time()``).
        kind: Tipo de evento (``failover``, ``degrade``, ``start``, ``stop``...).
        node_id: Nodo implicado, si lo hay.
        detail: Descripción legible.
    """

    timestamp: float
    kind: str
    node_id: str | None
    detail: str

    def to_dict(self) -> dict[str, object]:
        """Serializa el evento para telemetría."""
        return {
            "timestamp": round(self.timestamp, 3),
            "kind": self.kind,
            "node_id": self.node_id,
            "detail": self.detail,
        }


class ClusterOrchestrator:
    """Coordina nodos, plan de reparto, rutas y failover.

    Args:
        nodes: Capacidades declaradas de los nodos (al menos uno).
        total_layers: Capas del modelo NCM que se va a distribuir.
        host: Interfaz de escucha de los workers.
        base_port: Puerto base cuando el nodo no declara uno propio.
        fragments: Fragmentos ya entrenados por nodo; si faltan se generan de forma
            determinista a partir de la semilla del plan.
        health_interval: Segundos entre sondeos de salud en el monitor.
        failure_threshold: Sondeos fallidos consecutivos antes de declarar la caída.
        fallback_model: Modelo reducido para el modo degradado (``None`` prohíbe degradar).
        router_weights: Pesos del coste de enrutamiento.
        sharding_weights: Pesos de la puntuación de capacidad del planificador.
        min_layers_per_node: Capas mínimas por nodo.

    Raises:
        ClusterError: Si la topología es inválida.

    Example:
        >>> nodes = [
        ...     NodeCapacity("a", vram_gb=6, ram_gb=32),
        ...     NodeCapacity("b", vram_gb=0, ram_gb=16, npu_tops=4),
        ... ]
        >>> orchestrator = ClusterOrchestrator(nodes, total_layers=12, base_port=17800)
        >>> route = orchestrator.start()
        >>> orchestrator.status()["state"]
        'healthy'
        >>> orchestrator.shutdown()
    """

    def __init__(
        self,
        nodes: Sequence[NodeCapacity],
        total_layers: int,
        *,
        host: str = "127.0.0.1",
        base_port: int = DEFAULT_BASE_PORT,
        fragments: Mapping[str, NcmLayerFragment] | None = None,
        health_interval: float = 0.5,
        failure_threshold: int = 2,
        fallback_model: str | None = "ncm-tiny",
        router_weights: RouteWeights | None = None,
        sharding_weights: Mapping[str, float] | None = None,
        min_layers_per_node: int = 1,
        replicate_head_ratio: float = 0.25,
    ) -> None:
        if not nodes:
            raise ClusterError("se necesita al menos un nodo")
        if total_layers <= 0:
            raise ClusterError("total_layers debe ser positivo")
        if health_interval <= 0:
            raise ClusterError("health_interval debe ser positivo")
        if failure_threshold <= 0:
            raise ClusterError("failure_threshold debe ser positivo")
        if not 0 < base_port <= 65535:
            raise ClusterError("base_port fuera de rango")

        self.host = host
        self.base_port = base_port
        self.health_interval = health_interval
        self.failure_threshold = failure_threshold
        self.fallback_model = fallback_model
        self.router_weights = router_weights or RouteWeights()
        self.sharding_weights = dict(sharding_weights or DEFAULT_WEIGHTS)
        self.min_layers_per_node = min_layers_per_node
        self.replicate_head_ratio = replicate_head_ratio
        self.fragments = dict(fragments or {})
        self._allocated_ports: dict[str, int] = {}

        self.nodes: dict[str, NodeCapacity] = {node.node_id: node for node in nodes}
        if len(self.nodes) != len(nodes):
            raise ClusterError("hay identificadores de nodo duplicados")
        ports = [node.port for node in nodes if node.port]
        if len(set(ports)) != len(ports):
            raise ClusterError("dos nodos declaran el mismo puerto")

        try:
            self.plan: ShardingPlan = assign_layers(
                list(nodes),
                total_layers,
                weights=self.sharding_weights,
                min_layers_per_node=min_layers_per_node,
                replicate_head_ratio=replicate_head_ratio,
            )
        except ShardingError as exc:
            raise ClusterError(f"plan de reparto inválido: {exc}") from exc

        self.workers: dict[str, NodeWorker] = {}
        self.active_route: Route | None = None
        self.state: ClusterState = "initializing"
        self.model: str = "ncm-full"
        self.failures: dict[str, int] = {}
        self.health: dict[str, dict[str, Any]] = {}
        self.failed_nodes: set[str] = set()
        self.events: list[ClusterEvent] = []
        self._monitor_thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ arranque
    def start(self) -> Route:
        """Despliega los workers, fija la ruta inicial y devuelve esa ruta.

        Raises:
            ClusterError: Si el despliegue falla.
        """
        with self._lock:
            if self.state in ("healthy", "degraded"):
                if self.active_route is None:  # pragma: no cover - invariante
                    raise ClusterError("estado inconsistente: sin ruta activa")
                return self.active_route
            self._stop_event.clear()
            self._deploy(self.plan, self.nodes)
            self.active_route = self._choose_route()
            self._wire(self.active_route.nodes)
            self.state = "healthy"
            self._log("start", None, f"clúster desplegado con {len(self.workers)} nodos")
            return self.active_route

    def start_monitor(self) -> None:
        """Arranca el bucle de monitorización en un hilo demonio."""
        if self._monitor_thread is not None and self._monitor_thread.is_alive():
            return
        self._stop_event.clear()
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop, name="hecate-monitor", daemon=True
        )
        self._monitor_thread.start()

    def _monitor_loop(self) -> None:
        """Sondea la salud periódicamente hasta :meth:`shutdown`."""
        while not self._stop_event.wait(self.health_interval):
            try:
                self.monitor_once()
            except ClusterError:  # pragma: no cover - el estado se refleja en status()
                continue

    def shutdown(self) -> None:
        """Detiene monitor y workers y deja el clúster en estado ``stopped``."""
        self._stop_event.set()
        thread = self._monitor_thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=5.0)
        with self._lock:
            for worker in self.workers.values():
                worker.stop()
            self.workers.clear()
            self.state = "stopped"
            self._log("stop", None, "clúster detenido")

    def __enter__(self) -> ClusterOrchestrator:
        self.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.shutdown()

    # ------------------------------------------------------------------ topología
    def _port_for(self, node_id: str) -> int:
        """Puerto estable y libre para un nodo sin puerto declarado."""
        if node_id in self._allocated_ports:
            return self._allocated_ports[node_id]
        used = set(self._allocated_ports.values())
        used.update(capacity.port for capacity in self.nodes.values() if capacity.port)
        port = self.base_port
        while port in used:
            port += 1
        self._allocated_ports[node_id] = port
        return port

    def _deploy(self, plan: ShardingPlan, nodes: Mapping[str, NodeCapacity]) -> None:
        """Crea o actualiza los workers y encadena el pipeline del plan.

        Raises:
            ClusterError: Si un worker no puede arrancar.
        """
        for node_id in list(self.workers):
            if node_id not in plan.assignments or node_id not in nodes:
                self.workers.pop(node_id).stop()
        for node_id in plan.nodes():
            capacity = nodes[node_id]
            existing = self.workers.get(node_id)
            if existing is None:
                try:
                    worker = NodeWorker(
                        node_id,
                        mode="cluster",
                        fragment=self.fragments.get(node_id),
                        capacity=capacity,
                        plan=plan,
                        host=self.host,
                        port=capacity.port or self._port_for(node_id),
                    )
                except WorkerError as exc:
                    raise ClusterError(f"no se pudo crear el worker {node_id}: {exc}") from exc
                worker.start()
                self.workers[node_id] = worker
            else:
                existing.set_plan(plan)
            self.failures.setdefault(node_id, 0)
        self.plan = plan
        self._wire(plan.nodes())

    def _wire(self, order: Sequence[str]) -> None:
        """Encadena los workers siguiendo ``order`` mediante una tabla por capa.

        La tabla se indexa por la **capa siguiente**: tras ejecutar un fragmento que
        termina en ``L``, el worker consulta ``tabla[L + 1]``. Así un nodo que aparece
        dos veces en la cadena (cabeza replicada + cola) reenvía correctamente en cada
        tramo, cosa que un *next hop* único no permitiría.
        """
        tables: dict[str, dict[int, tuple[str, int]]] = {}
        cursor: int | None = None
        for index, node_id in enumerate(order):
            current = self.workers.get(node_id)
            if current is None:
                continue
            if cursor is None:
                cursor = current.first_layer
            ends = [end for start, end in current.layers if start == cursor]
            if not ends:  # pragma: no cover - defensivo: la ruta no encaja en el plan
                continue
            next_layer = max(ends) + 1
            downstream = self.workers.get(order[index + 1]) if index + 1 < len(order) else None
            if downstream is not None:
                tables.setdefault(node_id, {})[next_layer] = downstream.address
            cursor = next_layer
        for node_id, worker in self.workers.items():
            worker.set_routing_table(tables.get(node_id, {}))

    def _choose_route(self) -> Route:
        """Calcula la ruta inicial con el router consciente del coste.

        Raises:
            ClusterError: Si ningún nodo puede cubrir el modelo.
        """
        try:
            return score_route(RoutingRequest(), self._states(), self.router_weights)
        except NoRouteAvailable as exc:
            raise ClusterError(f"sin ruta inicial: {exc}") from exc

    def _states(self) -> dict[str, NodeState]:
        """Estado agregado de cada nodo (plan + salud en vivo)."""
        states: dict[str, NodeState] = {}
        for node_id, capacity in self.nodes.items():
            worker = self.workers.get(node_id)
            health = self.health.get(node_id)
            if health is None and worker is not None:
                health = worker.health_check()
            latency = capacity.latency_ms
            load = 0.0
            alive = False
            served: tuple[tuple[int, int], ...] = ()
            if health is not None:
                latency = float(health.get("latency_ms") or 0.0) or latency
                load = min(1.0, max(0.0, float(health.get("load", 0.0))))
                alive = bool(health.get("alive", False))
            if worker is not None:
                served = tuple(worker.layers)
            states[node_id] = NodeState(
                node_id=node_id,
                latency_ms=latency,
                current_load=load,
                capacity_score=self.plan.scores.get(
                    node_id, capacity_score(capacity, self.sharding_weights)
                ),
                served_layers=served,
                alive=alive,
            )
        return states

    # ---------------------------------------------------------------- salud/failover
    def monitor_once(self) -> Route | None:
        """Sondea todos los workers y aplica failover si alguno supera el umbral.

        Returns:
            La ruta activa tras el sondeo, o ``None`` si el clúster está parado.

        Raises:
            ClusterError: Si no hay ruta activa en un clúster en marcha.
        """
        with self._lock:
            if self.state in ("stopped", "failed"):
                return None
            if self.active_route is None:  # pragma: no cover - invariante
                raise ClusterError("clúster sin ruta activa")
            for node_id, worker in list(self.workers.items()):
                try:
                    health = worker.remote_health()
                except WorkerError:
                    health = None
                self.health[node_id] = health or {"alive": False, "load": 1.0, "latency_ms": 0.0}
                if health is None or not health.get("alive", False):
                    self.failures[node_id] = self.failures.get(node_id, 0) + 1
                    if (
                        self.failures[node_id] >= self.failure_threshold
                        and node_id not in self.failed_nodes
                    ):
                        self.failed_nodes.add(node_id)
                        self.active_route = self._handle_failure(node_id)
                else:
                    self.failures[node_id] = 0
            return self.active_route

    def _handle_failure(self, node_id: str) -> Route:
        """Reasigna el pipeline tras declarar ``node_id`` como caído."""
        current = self.active_route
        if current is None:  # pragma: no cover - invariante
            raise ClusterError("no hay ruta que reparar")
        states = dict(self._states())
        down = states.get(node_id)
        if down is not None:
            states[node_id] = NodeState(
                node_id=down.node_id,
                latency_ms=down.latency_ms,
                current_load=1.0,
                capacity_score=down.capacity_score,
                served_layers=down.served_layers,
                alive=False,
            )
        try:
            route = failover(
                current,
                self.plan.redundancy_map,
                node_id,
                nodes_state=states,
                fallback_model=self.fallback_model,
                weights=self.router_weights,
            )
        except RoutingFailure as exc:
            self.state = "failed"
            self._log("failure", node_id, str(exc))
            return current

        if route.degraded:
            survivors = [self.nodes[name] for name in route.nodes if name in self.nodes]
            if not survivors:
                self.state = "failed"
                self._log("failure", node_id, "sin supervivientes para degradar")
                return route
            try:
                plan = rebalance(
                    self.plan,
                    survivors,
                    weights=self.sharding_weights,
                    min_layers_per_node=min(self.min_layers_per_node, len(survivors)),
                )
            except ShardingError as exc:  # pragma: no cover - topologías extremas
                self.state = "failed"
                self._log("failure", node_id, f"no se pudo rebalancear: {exc}")
                return route
            self._deploy(plan, {capacity.node_id: capacity for capacity in survivors})
            self.model = route.model
            self.state = "degraded"
            self._log("degrade", node_id, route.reason)
        else:
            if self.state != "degraded":
                self.state = "healthy"
            self._log("failover", node_id, route.reason)

        self._wire([name for name in route.nodes if name in self.workers])
        return route

    def add_node(self, capacity: NodeCapacity) -> Route:
        """Incorpora un nodo en caliente y redistribuye las capas.

        Raises:
            ClusterError: Si el nodo ya existe o el plan no cabe.
        """
        with self._lock:
            if capacity.node_id in self.nodes:
                raise ClusterError(f"{capacity.node_id} ya forma parte del clúster")
            self.nodes[capacity.node_id] = capacity
            survivors = [
                node for node in self.nodes.values() if node.node_id not in self.failed_nodes
            ]
            try:
                plan = rebalance(
                    self.plan,
                    survivors,
                    weights=self.sharding_weights,
                    min_layers_per_node=min(self.min_layers_per_node, len(survivors)),
                )
            except ShardingError as exc:
                del self.nodes[capacity.node_id]
                raise ClusterError(f"no se pudo rebalancear: {exc}") from exc
            self._deploy(plan, {node.node_id: node for node in survivors})
            self.active_route = self._choose_route()
            self._wire(self.active_route.nodes)
            self._log("join", capacity.node_id, "nodo incorporado y pipeline recalculado")
            return self.active_route

    # ------------------------------------------------------------------ servicio
    def forward(
        self,
        activations: Sequence[Sequence[float]],
        *,
        request_id: str | None = None,
        timeout: float = 10.0,
    ) -> tuple[dict[str, Any], list[list[float]]]:
        """Envía activaciones a la cabeza del pipeline activo.

        Args:
            activations: Secuencia ``[tokens][d_model]``.
            request_id: Identificador de traza.
            timeout: Timeout de red.

        Returns:
            ``(cabecera_respuesta, activaciones_respuesta)``.

        Raises:
            ClusterError: Si el clúster no está sirviendo o el pipeline falla.
        """
        route = self.active_route
        if route is None or not route.nodes:
            raise ClusterError("el clúster no tiene ruta activa")
        head_id = route.nodes[0]
        head = self.workers.get(head_id)
        if head is None:
            raise ClusterError(f"la cabeza del pipeline ({head_id}) no está desplegada")

        payload, rows, cols = encode_activations(activations)
        try:
            header, response_payload = request(
                head.host,
                head.port,
                {
                    "op": OP_FORWARD,
                    "protocol": PROTOCOL_VERSION,
                    "request_id": request_id,
                    "rows": rows,
                    "cols": cols,
                    "next_layer": head.first_layer,
                    "trace": [],
                },
                payload,
                timeout=timeout,
            )
        except WorkerError as exc:
            raise ClusterError(f"pipeline inaccesible: {exc}") from exc
        out_rows = int(header.get("rows", 0))
        out_cols = int(header.get("cols", 0))
        return header, decode_activations(response_payload, out_rows, out_cols)

    # ------------------------------------------------------------------ estado
    def status(self) -> dict[str, Any]:
        """Instantánea completa del clúster (estado, plan, ruta y salud)."""
        with self._lock:
            route = self.active_route.to_dict() if self.active_route else None
            workers = {node_id: worker.health_check() for node_id, worker in self.workers.items()}
            return {
                "state": self.state,
                "model": self.model,
                "nodes": sorted(self.nodes),
                "failed_nodes": sorted(self.failed_nodes),
                "route": route,
                "workers": workers,
                "plan": self.plan.summary(),
                "events": [event.to_dict() for event in self.events[-20:]],
            }

    def _log(self, kind: str, node_id: str | None, detail: str) -> None:
        """Registra un evento en memoria (también se publica en ``status()``)."""
        self.events.append(
            ClusterEvent(timestamp=time.time(), kind=kind, node_id=node_id, detail=detail)
        )
        if len(self.events) > 200:  # pragma: no cover - higiene de memoria
            del self.events[:-200]
