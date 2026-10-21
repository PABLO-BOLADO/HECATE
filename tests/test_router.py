"""Tests del router consciente del coste y del failover por réplica."""

from __future__ import annotations

import pytest

from hecate.router.cost_aware_router import (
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


def cluster() -> dict[str, NodeState]:
    """Tres nodos en pipeline con una réplica de las capas 0-3 en el nodo central.

    El nodo ``gpu`` es potente pero está saturado (latencia alta y carga 0.8), de modo
    que la ruta óptima es ``mini → laptop``: el router debe evitarlo aunque su
    capacidad declarada sea la mayor.
    """
    return {
        "gpu": NodeState(
            "gpu", latency_ms=40.0, current_load=0.8, capacity_score=10.0, served_layers=((0, 3),)
        ),
        "mini": NodeState(
            "mini",
            latency_ms=6.0,
            current_load=0.2,
            capacity_score=6.0,
            served_layers=((0, 3), (4, 7)),
        ),
        "laptop": NodeState(
            "laptop", latency_ms=9.0, current_load=0.0, capacity_score=3.0, served_layers=((8, 11),)
        ),
    }


REDUNDANCY = {
    **{layer: ["gpu", "mini"] for layer in range(4)},
    **{layer: ["mini"] for layer in range(4, 8)},
    **{layer: ["laptop"] for layer in range(8, 12)},
}


# ---------------------------------------------------------------------- costes
def test_node_cost_grows_with_load_and_shrinks_with_capacity() -> None:
    idle = NodeState("a", latency_ms=10.0, current_load=0.0, capacity_score=5.0)
    loaded = NodeState("b", latency_ms=10.0, current_load=0.9, capacity_score=5.0)
    strong = NodeState("c", latency_ms=10.0, current_load=0.0, capacity_score=50.0)
    assert node_cost(loaded) > node_cost(idle) > node_cost(strong) > 0


def test_route_cost_adds_hop_and_prompt_penalties() -> None:
    nodes = cluster()
    single = route_cost([nodes["gpu"]])
    pipeline = route_cost([nodes["gpu"], nodes["mini"], nodes["laptop"]])
    assert pipeline > single
    assert route_cost([nodes["gpu"]], prompt_tokens=4096) > single
    assert route_cost([]) == float("inf")


def test_route_weights_reject_negative_values() -> None:
    with pytest.raises(RoutingError):
        RouteWeights(latency=-1.0)


# ------------------------------------------------------------------ selección
def test_score_route_prefers_the_cheapest_covering_pipeline() -> None:
    route = score_route(RoutingRequest(), cluster())
    # 'mini' sirve tanto la cabeza (más barata que gpu) como su tramo → pipeline mínimo.
    assert route.nodes == ("mini", "laptop")
    assert route.degraded is False
    assert route.cost == pytest.approx(route_cost([cluster()["mini"], cluster()["laptop"]]))
    assert route.hops == 1


def test_score_route_uses_requested_layer_window() -> None:
    route = score_route(RoutingRequest(layer_range=(8, 11)), cluster())
    assert route.nodes == ("laptop",)


def test_score_route_raises_when_all_nodes_are_down() -> None:
    states = {
        node_id: NodeState(node_id, served_layers=state.served_layers, alive=False)
        for node_id, state in cluster().items()
    }
    with pytest.raises(NoRouteAvailable):
        score_route(RoutingRequest(), states)


def test_score_route_raises_on_coverage_gap() -> None:
    states = cluster()
    del states["laptop"]
    with pytest.raises(NoRouteAvailable):
        score_route(RoutingRequest(layer_range=(0, 11)), states)


def test_score_route_accepts_plain_dicts() -> None:
    payload = {node_id: state.to_dict() for node_id, state in cluster().items()}
    route = score_route(RoutingRequest(), payload)
    assert route.nodes == ("mini", "laptop")


def test_routing_request_validation() -> None:
    with pytest.raises(RoutingError):
        RoutingRequest(prompt_tokens=-1)
    with pytest.raises(RoutingError):
        RoutingRequest(layer_range=(5, 1))


def test_node_state_validation_and_roundtrip() -> None:
    state = NodeState("n", served_layers=((0, 3),))
    assert NodeState.from_dict(state.to_dict()) == state
    assert state.serves(2) and not state.serves(7)
    assert state.covers_window(1, 3) and not state.covers_window(1, 4)
    assert state.first_served_layer() == 0
    with pytest.raises(RoutingError):
        NodeState("", served_layers=())
    with pytest.raises(RoutingError):
        NodeState("n", current_load=2.0)
    with pytest.raises(RoutingError):
        NodeState("n", served_layers=((5, 1),))


# -------------------------------------------------------------------- failover
def test_failover_splices_replica_into_route() -> None:
    route = Route(nodes=("gpu", "mini", "laptop"), cost=100.0)
    repaired = failover(route, REDUNDANCY, "gpu", nodes_state=cluster())
    assert repaired.nodes == ("mini", "laptop")
    assert repaired.degraded is False
    assert repaired.failed_node == "gpu"
    assert repaired.replaced == ("mini",)
    assert repaired.cost < float("inf")


def test_failover_degrades_when_no_replica_exists() -> None:
    route = Route(nodes=("gpu", "mini", "laptop"), cost=100.0)
    no_replica = {
        layer: [owner]
        for layer, owner in {
            0: "gpu",
            1: "gpu",
            2: "gpu",
            3: "gpu",
            4: "mini",
            5: "mini",
            6: "mini",
            7: "mini",
            8: "laptop",
            9: "laptop",
            10: "laptop",
            11: "laptop",
        }.items()
    }
    degraded = failover(route, no_replica, "gpu", nodes_state=cluster(), fallback_model="ncm-tiny")
    assert degraded.degraded is True
    assert degraded.model == "ncm-tiny"
    assert degraded.nodes == ("mini", "laptop")
    assert "degradado" in degraded.reason


def test_failover_without_fallback_raises_controlled_error() -> None:
    route = Route(nodes=("gpu", "laptop"), cost=50.0)
    no_replica = {
        layer: [owner]
        for layer, owner in {
            0: "gpu",
            1: "gpu",
            2: "gpu",
            3: "gpu",
            8: "laptop",
            9: "laptop",
            10: "laptop",
            11: "laptop",
        }.items()
    }
    with pytest.raises(RoutingFailure):
        failover(route, no_replica, "gpu", nodes_state=cluster(), fallback_model=None)


def test_failover_ignores_nodes_outside_the_route() -> None:
    route = Route(nodes=("mini", "laptop"), cost=50.0)
    untouched = failover(route, REDUNDANCY, "gpu", nodes_state=cluster())
    assert untouched.nodes == route.nodes
    assert untouched.cost == route.cost
    assert "no participa" in untouched.reason


def test_failover_skips_replicas_that_are_also_down() -> None:
    states = cluster()
    states["mini"] = NodeState(
        "mini", latency_ms=6.0, capacity_score=6.0, served_layers=((0, 3), (4, 7)), alive=False
    )
    route = Route(nodes=("gpu", "mini", "laptop"), cost=100.0)
    result = failover(route, REDUNDANCY, "gpu", nodes_state=states, fallback_model="ncm-tiny")
    assert result.degraded is True
    assert "mini" not in result.nodes or result.nodes == ("mini", "laptop")


def test_route_to_dict_is_json_friendly() -> None:
    route = Route(nodes=("a", "b"), cost=12.3456, reason="prueba")
    payload = route.to_dict()
    assert payload["nodes"] == ["a", "b"]
    assert payload["cost"] == pytest.approx(12.346)
    assert route.hops == 1
