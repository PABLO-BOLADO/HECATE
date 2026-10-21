"""HECATE · reparto ponderado de capas NCM entre nodos heterogéneos.

Este módulo contiene la lógica pura del planificador: no abre sockets ni importa
dependencias externas, de modo que puede ejecutarse en un portátil para simular
el clúster antes de levantar un solo nodo.

Modelo mental
-------------
Un clúster HECATE ejecuta una red NCM (Neural Codebook Model) troceada en
*fragmentos de capas*. Cada nodo recibe un rango contiguo de capas y el pipeline
se recorre en orden ascendente. Como los nodos son heterogéneos (una GPU de 6 GB
junto a un mini-PC con NPU), el reparto no puede ser uniforme: se pondera por una
puntuación de capacidad y se garantiza, además, que las primeras capas (las más
"sensibles" a la latencia porque reciben la entrada) tengan réplicas en los nodos
más ligeros.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final

LayerRange = tuple[int, int]
"""Rango de capas inclusivo, expresado como ``(primera_capa, ultima_capa)``."""

DEFAULT_WEIGHTS: Final[Mapping[str, float]] = {
    "vram": 2.0,
    "ram": 0.5,
    "npu": 1.5,
    "latency": 0.25,
}
"""Pesos por defecto de la puntuación de capacidad (``VRAM*2 + RAM*0.5 + NPU*1.5``)."""

MIN_SCORE: Final[float] = 1e-3
"""Suelo de la puntuación para evitar divisiones por cero en nodos casi vacíos."""


class ShardingError(ValueError):
    """Error de configuración del plan de reparto (nodos o capas inválidos)."""


def _coerce_float(payload: Mapping[str, object], key: str, default: float) -> float:
    """Lee un número de un diccionario no tipado aplicando un valor por defecto."""
    value = payload.get(key, default)
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return default
    return default


def _as_int(value: object, default: int = 0) -> int:
    """Convierte a entero un valor JSON arbitrario, con valor por defecto si no encaja."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(float(value))
        except ValueError:
            return default
    return default


def _coerce_int(payload: Mapping[str, object], key: str, default: int) -> int:
    """Lee un entero de un diccionario no tipado aplicando un valor por defecto."""
    return _as_int(payload.get(key, default), default)


@dataclass(frozen=True, slots=True)
class NodeCapacity:
    """Capacidades declaradas por un nodo del clúster.

    Attributes:
        node_id: Identificador estable y único dentro del clúster.
        vram_gb: VRAM utilizable en gigabytes.
        ram_gb: RAM del sistema en gigabytes (los expertos NCM viven aquí).
        npu_tops: Potencia de la NPU en TOPS (0.0 si el nodo no tiene NPU).
        latency_ms: Latencia base medida hacia el nodo, en milisegundos.
        current_load: Carga actual normalizada en ``[0, 1]``.
        host: Dirección de escucha del nodo.
        port: Puerto de escucha del nodo (0 = asignado por el sistema).
    """

    node_id: str
    vram_gb: float
    ram_gb: float
    npu_tops: float = 0.0
    latency_ms: float = 1.0
    current_load: float = 0.0
    host: str = "127.0.0.1"
    port: int = 0

    def __post_init__(self) -> None:
        if not self.node_id:
            raise ShardingError("node_id no puede estar vacío")
        for name in ("vram_gb", "ram_gb", "npu_tops", "latency_ms", "current_load"):
            value = getattr(self, name)
            if value < 0:
                raise ShardingError(f"{self.node_id}: {name} no puede ser negativo ({value})")
        if self.current_load > 1.0:
            raise ShardingError(f"{self.node_id}: current_load debe estar en [0, 1]")
        if not 0 <= self.port <= 65535:
            raise ShardingError(f"{self.node_id}: puerto fuera de rango ({self.port})")

    def to_dict(self) -> dict[str, float | str | int]:
        """Serializa el nodo a un diccionario apto para JSON/TXT de mDNS."""
        return {
            "node_id": self.node_id,
            "vram_gb": self.vram_gb,
            "ram_gb": self.ram_gb,
            "npu_tops": self.npu_tops,
            "latency_ms": self.latency_ms,
            "current_load": self.current_load,
            "host": self.host,
            "port": self.port,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> NodeCapacity:
        """Reconstruye un nodo desde un diccionario (p. ej. metadatos mDNS)."""
        return cls(
            node_id=str(payload["node_id"]),
            vram_gb=_coerce_float(payload, "vram_gb", 0.0),
            ram_gb=_coerce_float(payload, "ram_gb", 0.0),
            npu_tops=_coerce_float(payload, "npu_tops", 0.0),
            latency_ms=_coerce_float(payload, "latency_ms", 1.0),
            current_load=_coerce_float(payload, "current_load", 0.0),
            host=str(payload.get("host", "127.0.0.1")),
            port=_coerce_int(payload, "port", 0),
        )


def normalize_weights(weights: Mapping[str, float] | None) -> dict[str, float]:
    """Valida y normaliza los pesos para que sumen 1.0.

    Args:
        weights: Pesos parciales o ``None`` para usar :data:`DEFAULT_WEIGHTS`.

    Returns:
        Diccionario con las cuatro claves habituales, normalizado.

    Raises:
        ShardingError: Si falta una clave, hay valores negativos o la suma es 0.
    """
    raw = dict(DEFAULT_WEIGHTS if weights is None else weights)
    missing = set(DEFAULT_WEIGHTS) - set(raw)
    if missing:
        raise ShardingError(f"faltan pesos de capacidad: {sorted(missing)}")
    if any(value < 0 for value in raw.values()):
        raise ShardingError("los pesos de capacidad no pueden ser negativos")
    total = sum(raw.values())
    if total <= 0:
        raise ShardingError("la suma de los pesos debe ser positiva")
    return {key: value / total for key, value in raw.items()}


def capacity_score(
    node: NodeCapacity,
    weights: Mapping[str, float] | None = None,
    *,
    apply_load: bool = True,
) -> float:
    """Calcula la puntuación de capacidad de un nodo.

    La fórmula por defecto es ``VRAM*2 + RAM*0.5 + NPU*1.5`` menos una penalización
    lineal por la latencia declarada. Si ``apply_load`` es cierto, la puntuación se
    reduce hasta un 50 % según ``current_load``, de forma que un nodo saturado deja
    de atraer capas nuevas.

    Args:
        node: Capacidades del nodo.
        weights: Pesos opcionales (se normalizan antes de usarse).
        apply_load: Si es ``True``, aplica la penalización por carga actual.

    Returns:
        Puntuación estrictamente positiva.
    """
    w = normalize_weights(weights)
    score = (
        w["vram"] * node.vram_gb
        + w["ram"] * node.ram_gb
        + w["npu"] * node.npu_tops
        - w["latency"] * (node.latency_ms / 100.0)
    )
    if apply_load:
        score *= 1.0 - 0.5 * node.current_load
    return max(score, MIN_SCORE)


@dataclass(frozen=True, slots=True)
class ShardingPlan:
    """Resultado del reparto: quién ejecuta qué y quién puede sustituirle.

    Attributes:
        total_layers: Número total de capas del modelo NCM.
        assignments: Capas servibles por nodo (primarias y réplicas), como rangos
            contiguos ordenados y fusionados.
        primary_owner: Propietario primario de cada capa.
        redundancy_map: Por capa, lista de nodos capaces de servirla. El primero es
            siempre el propietario primario; el resto son réplicas.
        scores: Puntuación de capacidad usada en el reparto.
        head_layers: Rango de capas replicadas (cabeza del modelo) o ``None``.
        replica_holders: Nodos que mantienen la réplica de cabeza.
    """

    total_layers: int
    assignments: dict[str, list[LayerRange]]
    primary_owner: dict[int, str]
    redundancy_map: dict[int, list[str]]
    scores: dict[str, float] = field(default_factory=dict)
    head_layers: LayerRange | None = None
    replica_holders: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.total_layers <= 0:
            raise ShardingError("total_layers debe ser positivo")
        if sorted(self.primary_owner) != list(range(self.total_layers)):
            raise ShardingError("el plan debe cubrir exactamente todas las capas")

    # ------------------------------------------------------------------ consultas
    def nodes(self) -> list[str]:
        """Nodos del plan ordenados por su primera capa primaria (orden de pipeline)."""
        order: dict[str, int] = {}
        for layer in range(self.total_layers):
            owner = self.primary_owner[layer]
            order.setdefault(owner, layer)
        return sorted(order, key=lambda node_id: (order[node_id], node_id))

    def owner_of(self, layer: int) -> str:
        """Devuelve el nodo propietario primario de ``layer``.

        Raises:
            ShardingError: Si la capa está fuera de rango.
        """
        try:
            return self.primary_owner[layer]
        except KeyError as exc:  # pragma: no cover - defensivo
            raise ShardingError(f"capa fuera del plan: {layer}") from exc

    def holders(self, layer: int) -> list[str]:
        """Nodos que pueden servir ``layer`` (primario primero, luego réplicas)."""
        return list(self.redundancy_map.get(layer, []))

    def next_hop(self, node_id: str) -> str | None:
        """Siguiente nodo del pipeline después de ``node_id`` (``None`` si es el último)."""
        pipeline = self.nodes()
        if node_id not in pipeline:
            raise ShardingError(f"{node_id} no participa en el plan")
        index = pipeline.index(node_id)
        return pipeline[index + 1] if index + 1 < len(pipeline) else None

    def layer_count(self, node_id: str) -> int:
        """Número de capas servibles por el nodo (réplicas incluidas)."""
        return sum(last - first + 1 for first, last in self.assignments.get(node_id, []))

    def coverage(self) -> dict[int, int]:
        """Número de nodos que pueden servir cada capa (1 = sin redundancia)."""
        return {layer: len(self.holders(layer)) for layer in range(self.total_layers)}

    def uncovered_layers(self) -> list[int]:
        """Capas sin ningún nodo capaz de servirlas (debe ser siempre vacío)."""
        return [layer for layer in range(self.total_layers) if not self.holders(layer)]

    def summary(self) -> dict[str, object]:
        """Resumen serializable para logs y para la API de estado del orquestador."""
        return {
            "total_layers": self.total_layers,
            "pipeline": self.nodes(),
            "assignments": {
                node: [list(rng) for rng in ranges] for node, ranges in self.assignments.items()
            },
            "head_layers": list(self.head_layers) if self.head_layers else None,
            "replica_holders": list(self.replica_holders),
            "redundant_layers": sum(1 for count in self.coverage().values() if count > 1),
            "scores": dict(self.scores),
        }

    # ------------------------------------------------------- serialización JSON
    def to_dict(self) -> dict[str, object]:
        """Serializa el plan completo a estructuras JSON-compatibles."""
        return {
            "total_layers": self.total_layers,
            "assignments": {
                node: [[first, last] for first, last in ranges]
                for node, ranges in self.assignments.items()
            },
            "primary_owner": {str(layer): node for layer, node in self.primary_owner.items()},
            "redundancy_map": {str(layer): nodes for layer, nodes in self.redundancy_map.items()},
            "scores": dict(self.scores),
            "head_layers": list(self.head_layers) if self.head_layers else None,
            "replica_holders": list(self.replica_holders),
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> ShardingPlan:
        """Reconstruye un plan desde :meth:`to_dict` (útil para workers remotos)."""
        raw_assignments = payload["assignments"]
        raw_primary = payload["primary_owner"]
        raw_redundancy = payload["redundancy_map"]
        raw_head = payload["head_layers"]
        if not isinstance(raw_assignments, Mapping) or not isinstance(raw_primary, Mapping):
            raise ShardingError("plan serializado con formato inválido")
        if not isinstance(raw_redundancy, Mapping):
            raise ShardingError("redundancy_map con formato inválido")
        assignments: dict[str, list[LayerRange]] = {}
        for node_id, ranges in raw_assignments.items():
            if not isinstance(ranges, list):
                raise ShardingError(f"rangos inválidos para {node_id}")
            assignments[str(node_id)] = [(int(rng[0]), int(rng[1])) for rng in ranges]
        primary_owner = {int(layer): str(node) for layer, node in raw_primary.items()}
        redundancy_map = {
            int(layer): [str(node) for node in nodes] for layer, nodes in raw_redundancy.items()
        }
        head: LayerRange | None = None
        if isinstance(raw_head, list) and len(raw_head) == 2:
            head = (_as_int(raw_head[0]), _as_int(raw_head[1]))
        raw_scores = payload.get("scores")
        scores: dict[str, float] = {}
        if isinstance(raw_scores, Mapping):
            for key, value in raw_scores.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    scores[str(key)] = float(value)
        raw_holders = payload.get("replica_holders")
        holders: tuple[str, ...] = ()
        if isinstance(raw_holders, (list, tuple)):
            holders = tuple(str(node) for node in raw_holders)
        return cls(
            total_layers=_coerce_int(payload, "total_layers", 0),
            assignments=assignments,
            primary_owner=primary_owner,
            redundancy_map=redundancy_map,
            scores=scores,
            head_layers=head,
            replica_holders=holders,
        )


def merge_ranges(ranges: list[LayerRange]) -> list[LayerRange]:
    """Ordena y fusiona rangos contiguos o solapados.

    Args:
        ranges: Lista de rangos inclusivos, en cualquier orden.

    Returns:
        Lista de rangos disjuntos y ordenados, donde ningún rango es adyacente al
        siguiente.

    Raises:
        ShardingError: Si algún rango tiene ``primera > ultima``.
    """
    if not ranges:
        return []
    ordered = sorted(ranges)
    for first, last in ordered:
        if first > last:
            raise ShardingError(f"rango inválido: {first} > {last}")
    merged: list[LayerRange] = [ordered[0]]
    for first, last in ordered[1:]:
        prev_first, prev_last = merged[-1]
        if first <= prev_last + 1:
            merged[-1] = (prev_first, max(prev_last, last))
        else:
            merged.append((first, last))
    return merged


def _largest_remainder(scores: Mapping[str, float], total_layers: int) -> dict[str, int]:
    """Reparte ``total_layers`` de forma proporcional con el método del resto mayor.

    Garantiza que la suma de los enteros asignados sea exactamente ``total_layers``
    y que el reparto sea determinista ante empates.
    """
    total_score = sum(scores.values())
    if total_score <= 0:
        raise ShardingError("las puntuaciones deben sumar más de cero")
    raw = {node: total_layers * score / total_score for node, score in scores.items()}
    counts = {node: math.floor(value) for node, value in raw.items()}
    pending = total_layers - sum(counts.values())
    ranked = sorted(
        scores,
        key=lambda node: (-(raw[node] - counts[node]), -scores[node], node),
    )
    for node in ranked[:pending]:
        counts[node] += 1
    return counts


def _enforce_minimum(counts: dict[str, int], minimum: int) -> None:
    """Fuerza un mínimo de capas por nodo quitándoselas al nodo más cargado.

    Raises:
        ShardingError: Si no hay capas suficientes para respetar el mínimo.
    """
    if minimum <= 0:
        return
    for node_id in sorted(counts, key=lambda node: (counts[node], node)):
        while counts[node_id] < minimum:
            donors = [other for other in counts if other != node_id and counts[other] > minimum]
            if not donors:
                raise ShardingError(
                    f"no hay capas suficientes para asignar al menos {minimum} por nodo"
                )
            donor = max(donors, key=lambda other: (counts[other], other))
            counts[donor] -= 1
            counts[node_id] += 1


def assign_layers(
    nodes: list[NodeCapacity],
    total_layers: int,
    *,
    weights: Mapping[str, float] | None = None,
    min_layers_per_node: int = 1,
    replicate_head_ratio: float = 0.25,
    replica_count: int | None = None,
) -> ShardingPlan:
    """Reparte las capas de un modelo NCM entre los nodos del clúster.

    El reparto es proporcional a :func:`capacity_score`, por lo que un nodo con GPU
    recibe más capas que uno solo con NPU. Las capas se asignan en bloques contiguos
    siguiendo el orden de capacidad descendente: el nodo más potente arranca el
    pipeline y el más ligero lo cierra.

    Además, se replica la cabeza del modelo (las ``replicate_head_ratio`` primeras
    capas) en los nodos más ligeros que no la posean, de modo que una caída del
    primer nodo no obligue a recargar el modelo entero.

    Args:
        nodes: Capacidades declaradas de cada nodo (al menos uno).
        total_layers: Número de capas del modelo NCM.
        weights: Pesos de la puntuación de capacidad (ver :data:`DEFAULT_WEIGHTS`).
        min_layers_per_node: Capas mínimas por nodo; 0 permite nodos espectadores.
        replicate_head_ratio: Fracción inicial del modelo a replicar (0 desactiva).
        replica_count: Número de nodos que guardarán la réplica; ``None`` = automático.

    Returns:
        El :class:`ShardingPlan` con asignaciones primarias, réplicas y mapa de
        redundancia.

    Raises:
        ShardingError: Si no hay nodos, hay identificadores duplicados, ``total_layers``
            no es positivo o no hay capas suficientes para el mínimo configurado.
    """
    if not nodes:
        raise ShardingError("se necesita al menos un nodo para construir el plan")
    if total_layers <= 0:
        raise ShardingError("total_layers debe ser positivo")
    ids = [node.node_id for node in nodes]
    if len(set(ids)) != len(ids):
        raise ShardingError("hay identificadores de nodo duplicados")
    if len(nodes) * max(min_layers_per_node, 0) > total_layers:
        raise ShardingError(
            f"{len(nodes)} nodos con mínimo {min_layers_per_node} capas "
            f"no caben en {total_layers} capas"
        )
    if not 0.0 <= replicate_head_ratio < 1.0:
        raise ShardingError("replicate_head_ratio debe estar en [0, 1)")

    normalized = normalize_weights(weights)
    scores = {node.node_id: capacity_score(node, normalized) for node in nodes}
    counts = _largest_remainder(scores, total_layers)
    _enforce_minimum(counts, min_layers_per_node)

    ordered = sorted(nodes, key=lambda node: (-scores[node.node_id], node.node_id))
    assignments: dict[str, list[LayerRange]] = {node.node_id: [] for node in nodes}
    primary_owner: dict[int, str] = {}
    cursor = 0
    for node in ordered:
        count = counts[node.node_id]
        if count == 0:
            continue
        layer_range = (cursor, cursor + count - 1)
        assignments[node.node_id] = [layer_range]
        for layer in range(layer_range[0], layer_range[1] + 1):
            primary_owner[layer] = node.node_id
        cursor += count
    if cursor != total_layers:  # pragma: no cover - invariante defensivo
        raise ShardingError("el reparto no cubrió todas las capas")

    head_layers: LayerRange | None = None
    replica_holders: list[str] = []
    if len(nodes) > 1 and replicate_head_ratio > 0:
        head_size = max(1, round(total_layers * replicate_head_ratio))
        head_size = min(head_size, total_layers - 1)
        head_layers = (0, head_size - 1)
        wanted = replica_count if replica_count is not None else max(1, len(nodes) // 3)
        head_owners = {primary_owner[layer] for layer in range(head_size)}
        candidates = [
            node
            for node in sorted(nodes, key=lambda node: (scores[node.node_id], node.node_id))
            if node.node_id not in head_owners
        ]
        for node in candidates[: max(0, wanted)]:
            assignments[node.node_id] = merge_ranges([*assignments[node.node_id], head_layers])
            replica_holders.append(node.node_id)

    redundancy_map: dict[int, list[str]] = {}
    for layer in range(total_layers):
        holders = [primary_owner[layer]]
        holders.extend(
            node_id
            for node_id in replica_holders
            if head_layers is not None and head_layers[0] <= layer <= head_layers[1]
        )
        redundancy_map[layer] = holders

    return ShardingPlan(
        total_layers=total_layers,
        assignments=assignments,
        primary_owner=primary_owner,
        redundancy_map=redundancy_map,
        scores={node_id: round(score, 6) for node_id, score in scores.items()},
        head_layers=head_layers,
        replica_holders=tuple(replica_holders),
    )


def rebalance(
    plan: ShardingPlan,
    nodes: list[NodeCapacity],
    *,
    weights: Mapping[str, float] | None = None,
    min_layers_per_node: int = 1,
) -> ShardingPlan:
    """Recalcula el plan cuando cambia la composición del clúster.

    Se usa tras una caída o tras unirse un nodo nuevo: mantiene la misma proporción
    de redundancia y el mismo número de capas totales.

    Args:
        plan: Plan vigente.
        nodes: Nodos vivos actualmente.
        weights: Pesos de capacidad (``None`` = por defecto).
        min_layers_per_node: Mínimo de capas por nodo.

    Returns:
        Un plan nuevo; si solo queda un nodo, no hay réplicas.
    """
    ratio = 0.0
    if plan.head_layers is not None:
        ratio = (plan.head_layers[1] + 1) / plan.total_layers
    replicas = len(plan.replica_holders) or None
    return assign_layers(
        nodes,
        plan.total_layers,
        weights=weights,
        min_layers_per_node=min_layers_per_node if len(nodes) <= plan.total_layers else 0,
        replicate_head_ratio=ratio,
        replica_count=replicas,
    )
