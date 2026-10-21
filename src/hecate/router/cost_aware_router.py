"""HECATE · enrutamiento consciente del coste y failover por réplica de capas.

El router no decide *qué* nodo es más rápido en abstracto: puntúa cada ruta
combinando latencia medida, carga instantánea, capacidad declarada y número de
saltos. Cuando un nodo cae, :func:`failover` busca primero una réplica de sus capas
en el mapa de redundancia y, si no la hay, degrada el modelo a uno más pequeño o
lanza :class:`RoutingFailure` de forma controlada.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Final

LayerRange = tuple[int, int]

DEFAULT_LATENCY_MS: Final[float] = 25.0
"""Latencia asumida para nodos sin telemetría disponible."""

DEFAULT_CAPACITY_SCORE: Final[float] = 1.0
"""Capacidad asumida para nodos sin puntuación conocida."""

LOAD_PENALTY_MS: Final[float] = 120.0
"""Coste equivalente, en milisegundos, de un nodo con carga 1.0."""

HOP_PENALTY_MS: Final[float] = 15.0
"""Coste fijo por salto de red entre dos nodos del pipeline."""

PROMPT_PENALTY_MS: Final[float] = 10.0
"""Coste por cada 1024 tokens de prompt (prefill más largo, más espera)."""


class RoutingError(RuntimeError):
    """Error base del subsistema de enrutamiento."""


class NoRouteAvailable(RoutingError):
    """Ningún nodo vivo puede cubrir la ventana de capas solicitada."""


class RoutingFailure(RoutingError):
    """No hay réplica ni modelo de respaldo: la petición no puede servirse."""


@dataclass(frozen=True, slots=True)
class NodeState:
    """Estado instantáneo de un nodo tal y como lo ve el router.

    Attributes:
        node_id: Identificador del nodo.
        latency_ms: Latencia medida (EWMA) hacia el nodo, en milisegundos.
        current_load: Carga normalizada en ``[0, 1]``.
        capacity_score: Puntuación de capacidad calculada por el planificador.
        served_layers: Rangos de capas que el nodo puede ejecutar.
        alive: ``False`` si el nodo está marcado como caído.
    """

    node_id: str
    latency_ms: float = DEFAULT_LATENCY_MS
    current_load: float = 0.0
    capacity_score: float = DEFAULT_CAPACITY_SCORE
    served_layers: tuple[LayerRange, ...] = ()
    alive: bool = True

    def __post_init__(self) -> None:
        if not self.node_id:
            raise RoutingError("node_id no puede estar vacío")
        if self.latency_ms < 0:
            raise RoutingError(f"{self.node_id}: latency_ms negativa")
        if not 0.0 <= self.current_load <= 1.0:
            raise RoutingError(f"{self.node_id}: current_load debe estar en [0, 1]")
        if self.capacity_score < 0:
            raise RoutingError(f"{self.node_id}: capacity_score negativa")
        for first, last in self.served_layers:
            if first > last:
                raise RoutingError(f"{self.node_id}: rango de capas inválido ({first}, {last})")

    # ------------------------------------------------------------------ consultas
    def serves(self, layer: int) -> bool:
        """Indica si el nodo puede ejecutar ``layer``."""
        return any(first <= layer <= last for first, last in self.served_layers)

    def covers_window(self, first: int, last: int) -> bool:
        """Indica si el nodo puede ejecutar todas las capas de ``[first, last]``."""
        return all(self.serves(layer) for layer in range(first, last + 1))

    def first_served_layer(self) -> int:
        """Primera capa servida (``-1`` si el nodo no sirve ninguna)."""
        if not self.served_layers:
            return -1
        return min(first for first, _ in self.served_layers)

    def to_dict(self) -> dict[str, object]:
        """Serializa el estado para enviarlo por red o registrarlo."""
        return {
            "node_id": self.node_id,
            "latency_ms": self.latency_ms,
            "current_load": self.current_load,
            "capacity_score": self.capacity_score,
            "served_layers": [[first, last] for first, last in self.served_layers],
            "alive": self.alive,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> NodeState:
        """Reconstruye el estado desde un diccionario (p. ej. respuesta de ``health``)."""
        raw_layers = payload.get("served_layers", [])
        if not isinstance(raw_layers, list):
            raise RoutingError("served_layers debe ser una lista de pares")
        served = tuple((int(pair[0]), int(pair[1])) for pair in raw_layers)
        return cls(
            node_id=str(payload["node_id"]),
            latency_ms=float(payload.get("latency_ms", DEFAULT_LATENCY_MS)),  # type: ignore[arg-type]
            current_load=float(payload.get("current_load", 0.0)),  # type: ignore[arg-type]
            capacity_score=float(payload.get("capacity_score", DEFAULT_CAPACITY_SCORE)),  # type: ignore[arg-type]
            served_layers=served,
            alive=bool(payload.get("alive", True)),
        )


@dataclass(frozen=True, slots=True)
class RoutingRequest:
    """Petición de enrutamiento.

    Attributes:
        layer_range: Ventana de capas a ejecutar. ``None`` = todas las capas de los
            nodos vivos.
        prompt_tokens: Longitud estimada del prompt, usada como factor de coste.
    """

    layer_range: LayerRange | None = None
    prompt_tokens: int = 0

    def __post_init__(self) -> None:
        if self.prompt_tokens < 0:
            raise RoutingError("prompt_tokens no puede ser negativo")
        if self.layer_range is not None and self.layer_range[0] > self.layer_range[1]:
            raise RoutingError("layer_range inválido: primera capa mayor que la última")


@dataclass(frozen=True, slots=True)
class RouteWeights:
    """Pesos del coste de una ruta.

    Attributes:
        latency: Peso de la latencia medida.
        load: Peso de la carga instantánea.
        capacity: Peso de la penalización por baja capacidad.
        hop: Peso del coste por salto de red.
        prompt: Peso del coste de prefill.
    """

    latency: float = 1.0
    load: float = 1.0
    capacity: float = 0.35
    hop: float = 0.15
    prompt: float = 0.5

    def __post_init__(self) -> None:
        for name in ("latency", "load", "capacity", "hop", "prompt"):
            if getattr(self, name) < 0:
                raise RoutingError(f"peso negativo: {name}")


DEFAULT_WEIGHTS: Final[RouteWeights] = RouteWeights()


@dataclass(frozen=True, slots=True)
class Route:
    """Ruta elegida: secuencia ordenada de nodos que forman el pipeline.

    Attributes:
        nodes: Nodos en orden de ejecución.
        cost: Coste estimado (menor es mejor), en milisegundos equivalentes.
        degraded: ``True`` si se ha degradado el modelo por falta de réplicas.
        model: Identificador del modelo que servirá la petición.
        reason: Explicación legible de la decisión (para logs y ``status``).
        failed_node: Nodo que motivó el failover, si lo hubo.
        replaced: Nodos que sustituyen a ``failed_node``.
    """

    nodes: tuple[str, ...]
    cost: float
    degraded: bool = False
    model: str = "ncm-default"
    reason: str = ""
    failed_node: str | None = None
    replaced: tuple[str, ...] = ()

    @property
    def hops(self) -> int:
        """Número de saltos de red del pipeline."""
        return max(0, len(self.nodes) - 1)

    def to_dict(self) -> dict[str, object]:
        """Serializa la ruta para telemetría."""
        return {
            "nodes": list(self.nodes),
            "cost": round(self.cost, 3),
            "degraded": self.degraded,
            "model": self.model,
            "reason": self.reason,
            "failed_node": self.failed_node,
            "replaced": list(self.replaced),
        }


def _coerce_state(value: NodeState | Mapping[str, object]) -> NodeState:
    """Acepta objetos :class:`NodeState` o diccionarios y devuelve un estado."""
    return value if isinstance(value, NodeState) else NodeState.from_dict(value)


def node_cost(state: NodeState, weights: RouteWeights = DEFAULT_WEIGHTS) -> float:
    """Coste de ejecutar una etapa en un nodo concreto (milisegundos equivalentes).

    Args:
        state: Estado del nodo.
        weights: Pesos del coste.

    Returns:
        Coste no negativo. Crece con la latencia y la carga, decrece con la capacidad.
    """
    capacity_term = weights.capacity * (1.0 / max(state.capacity_score, 0.01)) * 100.0
    return (
        weights.latency * state.latency_ms
        + weights.load * state.current_load * LOAD_PENALTY_MS
        + capacity_term
    )


def route_cost(
    states: Sequence[NodeState],
    weights: RouteWeights = DEFAULT_WEIGHTS,
    *,
    prompt_tokens: int = 0,
) -> float:
    """Coste total de un pipeline: suma de etapas + saltos + prefill.

    Args:
        states: Nodos del pipeline, en orden de ejecución.
        weights: Pesos del coste.
        prompt_tokens: Longitud del prompt para estimar el prefill.

    Returns:
        Coste total en milisegundos equivalentes.
    """
    if not states:
        return float("inf")
    total = sum(node_cost(state, weights) for state in states)
    total += weights.hop * HOP_PENALTY_MS * max(0, len(states) - 1)
    total += weights.prompt * PROMPT_PENALTY_MS * (prompt_tokens / 1024.0)
    return total


def _resolve_window(request: RoutingRequest, alive: Sequence[NodeState]) -> LayerRange:
    """Determina la ventana de capas a cubrir a partir de la petición y los nodos vivos."""
    if request.layer_range is not None:
        return request.layer_range
    if not alive:
        raise NoRouteAvailable("no hay nodos vivos para calcular la ventana de capas")
    first = min(state.first_served_layer() for state in alive)
    last = max(last for state in alive for _, last in state.served_layers)
    if first < 0 or last < 0:
        raise NoRouteAvailable("los nodos vivos no declaran capas servibles")
    return (first, last)


def best_chain(
    states: Mapping[str, NodeState],
    first: int,
    last: int,
    weights: RouteWeights = DEFAULT_WEIGHTS,
) -> tuple[NodeState, ...] | None:
    """Calcula la cadena de nodos de coste mínimo que cubre ``[first, last]``.

    El problema se resuelve como un camino mínimo en un grafo acíclico cuyos nodos son
    las **fronteras de capa** (``layer``) y cuyas aristas son los fragmentos que
    empiezan en esa frontera. Las transiciones solo se admiten en fronteras reales
    porque un fragmento se ejecuta completo: un nodo no puede retomar el pipeline en
    mitad de un fragmento.

    Se permiten repeticiones no consecutivas del mismo nodo (por ejemplo, un nodo que
    sirve la cabeza como réplica y además la cola), pero dos fragmentos consecutivos
    del mismo nodo cuentan como una sola etapa.

    Args:
        states: Nodos con sus rangos servibles (los caídos se ignoran).
        first: Primera capa de la ventana.
        last: Última capa de la ventana.
        weights: Pesos del coste.

    Returns:
        La cadena óptima, o ``None`` si ninguna combinación cubre la ventana.
    """
    reached: dict[int, tuple[float, tuple[NodeState, ...]]] = {first: (0.0, ())}
    for layer in range(first, last + 1):
        entry = reached.get(layer)
        if entry is None:
            continue
        accumulated, path = entry
        for state in sorted(states.values(), key=lambda node: node.node_id):
            if not state.alive:
                continue
            ends = [end for start, end in state.served_layers if start == layer]
            if not ends:
                continue
            end = max(ends)
            continues = bool(path) and path[-1].node_id == state.node_id
            step = 0.0 if continues else node_cost(state, weights) + weights.hop * HOP_PENALTY_MS
            candidate_path = path if continues else (*path, state)
            candidate_cost = accumulated + step
            target = end + 1
            current = reached.get(target)
            if current is None or (candidate_cost, len(candidate_path)) < (
                current[0],
                len(current[1]),
            ):
                reached[target] = (candidate_cost, candidate_path)
    final = reached.get(last + 1)
    return final[1] if final else None


def score_route(
    request: RoutingRequest,
    nodes_state: Mapping[str, NodeState | Mapping[str, object]],
    weights: RouteWeights = DEFAULT_WEIGHTS,
) -> Route:
    """Elige la ruta de menor coste para la petición.

    Args:
        request: Ventana de capas y tamaño de prompt.
        nodes_state: Estado de cada nodo, indexado por ``node_id``.
        weights: Pesos del coste.

    Returns:
        La :class:`Route` de coste mínimo.

    Raises:
        NoRouteAvailable: Si no hay nodos vivos o ninguno cubre la ventana solicitada.
    """
    states = {node_id: _coerce_state(value) for node_id, value in nodes_state.items()}
    alive = [state for state in states.values() if state.alive]
    if not alive:
        raise NoRouteAvailable("todos los nodos están caídos")

    first, last = _resolve_window(request, alive)
    chain = best_chain(states, first, last, weights)
    if chain is None:
        raise NoRouteAvailable(f"ningún nodo vivo cubre las capas {first}-{last}")
    return Route(
        nodes=tuple(state.node_id for state in chain),
        cost=route_cost(chain, weights, prompt_tokens=request.prompt_tokens),
        reason=f"camino de coste mínimo para las capas {first}-{last}",
    )


def _layers_of(
    failed_node: str,
    redundancy_map: Mapping[int, Sequence[str]],
    nodes_state: Mapping[str, NodeState] | None,
) -> list[int]:
    """Capas que el nodo caído debía servir dentro de esta ruta."""
    if nodes_state is not None and failed_node in nodes_state:
        declared = [
            layer
            for first, last in nodes_state[failed_node].served_layers
            for layer in range(first, last + 1)
        ]
    else:
        declared = [layer for layer, holders in redundancy_map.items() if failed_node in holders]
    if not declared:
        return []
    others = [state for node_id, state in (nodes_state or {}).items() if node_id != failed_node]
    window = _resolve_window(RoutingRequest(), others) if others else (min(declared), max(declared))
    layers = sorted({layer for layer in declared if window[0] <= layer <= window[1]})
    return layers or sorted(declared)


def _state_for(node_id: str, nodes_state: Mapping[str, NodeState] | None) -> NodeState:
    """Estado del nodo, con valores por defecto si no hay telemetría."""
    if nodes_state is not None and node_id in nodes_state:
        return nodes_state[node_id]
    return NodeState(node_id=node_id)


def failover(
    route: Route,
    redundancy_map: Mapping[int, Sequence[str]],
    failed_node: str,
    *,
    nodes_state: Mapping[str, NodeState] | None = None,
    fallback_model: str | None = "ncm-tiny",
    weights: RouteWeights = DEFAULT_WEIGHTS,
) -> Route:
    """Reconstruye la ruta tras la caída de ``failed_node``.

    Estrategia, en orden:
      1. Buscar en ``redundancy_map`` un nodo vivo distinto del caído para cada capa
         que este servía. Si existen sustitutos para todas, se empalman en la ruta.
      2. Si falta alguna capa, degradar el modelo a ``fallback_model`` (más pequeño,
         servible por los nodos restantes).
      3. Si no se permite degradar, lanzar :class:`RoutingFailure`.

    Args:
        route: Ruta vigente.
        redundancy_map: Mapa capa → nodos capaces de servirla.
        failed_node: Nodo que ha caído.
        nodes_state: Telemetría opcional para elegir el sustituto más barato.
        fallback_model: Modelo reducido para el modo degradado. ``None`` prohíbe degradar.
        weights: Pesos del coste.

    Returns:
        Una ruta nueva con ``failed_node`` sustituido, o una ruta degradada.

    Raises:
        RoutingFailure: Si no hay réplica viable y la degradación está prohibida.
    """
    if failed_node not in route.nodes:
        return replace(route, reason=f"{failed_node} no participa en la ruta; sin cambios")

    layers = _layers_of(failed_node, redundancy_map, nodes_state)
    replacements: list[str] = []
    uncovered: list[int] = []
    for layer in layers:
        alive_holders = [
            node_id
            for node_id in redundancy_map.get(layer, [])
            if node_id != failed_node
            and (nodes_state is None or nodes_state.get(node_id, NodeState(node_id)).alive)
        ]
        if not alive_holders:
            uncovered.append(layer)
            continue
        best = min(
            alive_holders,
            key=lambda node_id: (node_cost(_state_for(node_id, nodes_state)), node_id),
        )
        if best not in replacements:
            replacements.append(best)

    if not uncovered and replacements:
        replaced_route: list[str] = []
        for node_id in route.nodes:
            incoming = replacements if node_id == failed_node else [node_id]
            for candidate in incoming:
                # Solo se colapsan duplicados consecutivos: un nodo puede reaparecer
                # más adelante si además es dueño de otro tramo del pipeline.
                if not replaced_route or replaced_route[-1] != candidate:
                    replaced_route.append(candidate)
        states = [_state_for(node_id, nodes_state) for node_id in replaced_route]
        return Route(
            nodes=tuple(replaced_route),
            cost=route_cost(states, weights),
            model=route.model,
            reason=(f"réplica de capas {layers[0]}-{layers[-1]} en {', '.join(replacements)}"),
            failed_node=failed_node,
            replaced=tuple(replacements),
        )

    remaining = [
        node_id
        for node_id in route.nodes
        if node_id != failed_node
        and (nodes_state is None or nodes_state.get(node_id, NodeState(node_id)).alive)
    ]
    detail = (
        f"sin réplica para las capas {uncovered[0]}-{uncovered[-1]}"
        if uncovered
        else "no se pudo determinar una réplica viable"
    )
    if fallback_model is None:
        raise RoutingFailure(f"{failed_node} caído y {detail}; degradación deshabilitada")

    states = [_state_for(node_id, nodes_state) for node_id in remaining]
    return Route(
        nodes=tuple(remaining),
        cost=route_cost(states, weights),
        degraded=True,
        model=fallback_model,
        reason=f"{failed_node} caído y {detail}; modelo degradado a {fallback_model}",
        failed_node=failed_node,
    )
