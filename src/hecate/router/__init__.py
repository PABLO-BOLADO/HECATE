"""Enrutamiento consciente del coste y failover por réplica de capas."""

from __future__ import annotations

from hecate.router.cost_aware_router import (
    DEFAULT_LATENCY_MS,
    DEFAULT_WEIGHTS,
    NodeState,
    NoRouteAvailable,
    Route,
    RouteWeights,
    RoutingError,
    RoutingFailure,
    RoutingRequest,
    failover,
    node_cost,
    route_cost,
    score_route,
)

__all__ = [
    "DEFAULT_LATENCY_MS",
    "DEFAULT_WEIGHTS",
    "NoRouteAvailable",
    "NodeState",
    "Route",
    "RouteWeights",
    "RoutingError",
    "RoutingFailure",
    "RoutingRequest",
    "failover",
    "node_cost",
    "route_cost",
    "score_route",
]
