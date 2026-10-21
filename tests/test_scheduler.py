"""Tests del planificador ponderado: cobertura, proporcionalidad y redundancia."""

from __future__ import annotations

import pytest

from hecate.scheduler.weighted_sharding import (
    DEFAULT_WEIGHTS,
    NodeCapacity,
    ShardingError,
    ShardingPlan,
    assign_layers,
    capacity_score,
    merge_ranges,
    normalize_weights,
    rebalance,
)


def make_nodes() -> list[NodeCapacity]:
    """Clúster de tres nodos heterogéneos: GPU, mini-PC con NPU y portátil."""
    return [
        NodeCapacity("gpu", vram_gb=6.0, ram_gb=32.0, npu_tops=0.0, latency_ms=2.0),
        NodeCapacity("mini", vram_gb=0.0, ram_gb=16.0, npu_tops=8.0, latency_ms=4.0),
        NodeCapacity("laptop", vram_gb=2.0, ram_gb=16.0, npu_tops=2.0, latency_ms=8.0),
    ]


# --------------------------------------------------------------------- capacidad
def test_capacity_score_prefers_gpu_over_npu_only_node() -> None:
    nodes = make_nodes()
    scores = {node.node_id: capacity_score(node) for node in nodes}
    assert scores["gpu"] > scores["mini"] > scores["laptop"] > 0


def test_capacity_score_penalises_load_and_latency() -> None:
    idle = NodeCapacity("a", vram_gb=4.0, ram_gb=8.0, latency_ms=1.0)
    busy = NodeCapacity("b", vram_gb=4.0, ram_gb=8.0, latency_ms=1.0, current_load=1.0)
    slow = NodeCapacity("c", vram_gb=4.0, ram_gb=8.0, latency_ms=500.0)
    assert capacity_score(busy) == pytest.approx(capacity_score(idle) * 0.5)
    assert capacity_score(slow) < capacity_score(idle)
    assert capacity_score(busy, apply_load=False) == pytest.approx(capacity_score(idle))


def test_normalize_weights_validates_input() -> None:
    normalized = normalize_weights({"vram": 2.0, "ram": 0.5, "npu": 1.5, "latency": 0.25})
    assert sum(normalized.values()) == pytest.approx(1.0)
    assert normalize_weights(None) == normalize_weights(DEFAULT_WEIGHTS)
    with pytest.raises(ShardingError):
        normalize_weights({"vram": 1.0})
    with pytest.raises(ShardingError):
        normalize_weights({"vram": -1.0, "ram": 1.0, "npu": 1.0, "latency": 1.0})
    with pytest.raises(ShardingError):
        normalize_weights({"vram": 0.0, "ram": 0.0, "npu": 0.0, "latency": 0.0})


def test_node_capacity_validation_and_roundtrip() -> None:
    node = NodeCapacity("n1", vram_gb=6.0, ram_gb=32.0, npu_tops=1.0, port=9000)
    assert NodeCapacity.from_dict(node.to_dict()) == node
    with pytest.raises(ShardingError):
        NodeCapacity("", vram_gb=1.0, ram_gb=1.0)
    with pytest.raises(ShardingError):
        NodeCapacity("n", vram_gb=-1.0, ram_gb=1.0)
    with pytest.raises(ShardingError):
        NodeCapacity("n", vram_gb=1.0, ram_gb=1.0, current_load=1.5)
    with pytest.raises(ShardingError):
        NodeCapacity("n", vram_gb=1.0, ram_gb=1.0, port=70000)


# ----------------------------------------------------------------------- reparto
def test_assign_layers_covers_every_layer_exactly_once() -> None:
    plan = assign_layers(make_nodes(), 24)
    assert sorted(plan.primary_owner) == list(range(24))
    primaries = list(plan.primary_owner.values())
    assert len(primaries) == 24
    assert plan.uncovered_layers() == []
    total_primary = sum(1 for layer in range(24) if plan.primary_owner[layer] in plan.assignments)
    assert total_primary == 24


def test_assign_layers_is_proportional_to_capacity() -> None:
    plan = assign_layers(make_nodes(), 30)
    counts = {
        node_id: sum(1 for layer, owner in plan.primary_owner.items() if owner == node_id)
        for node_id in plan.assignments
    }
    assert sum(counts.values()) == 30
    assert counts["gpu"] > counts["mini"] > counts["laptop"]
    # El pipeline arranca en el nodo más potente y termina en el más ligero.
    assert plan.nodes() == ["gpu", "mini", "laptop"]
    assert plan.next_hop("gpu") == "mini"
    assert plan.next_hop("mini") == "laptop"
    assert plan.next_hop("laptop") is None


def test_assign_layers_creates_head_replicas_on_lightest_nodes() -> None:
    plan = assign_layers(make_nodes(), 24)
    assert plan.head_layers == (0, 5)
    assert plan.replica_holders == ("laptop",)
    assert plan.holders(0) == ["gpu", "laptop"]
    assert plan.holders(5) == ["gpu", "laptop"]
    assert plan.holders(6) == ["gpu"]
    assert plan.coverage()[0] == 2
    assert plan.layer_count("laptop") == 6 + 6  # tramo propio + réplica de cabeza


def test_assign_layers_respects_minimum_and_single_node() -> None:
    nodes = [
        NodeCapacity("big", vram_gb=64.0, ram_gb=256.0),
        *[NodeCapacity(f"tiny{i}", vram_gb=0.1, ram_gb=1.0) for i in range(3)],
    ]
    plan = assign_layers(nodes, 8)
    primaries = {
        node_id: sum(1 for owner in plan.primary_owner.values() if owner == node_id)
        for node_id in plan.assignments
    }
    assert all(count >= 1 for count in primaries.values())
    assert sum(primaries.values()) == 8

    solo = assign_layers([NodeCapacity("only", vram_gb=6.0, ram_gb=32.0)], 10)
    assert solo.assignments["only"] == [(0, 9)]
    assert solo.replica_holders == ()
    assert solo.head_layers is None


def test_assign_layers_is_deterministic() -> None:
    first = assign_layers(make_nodes(), 16)
    second = assign_layers(make_nodes(), 16)
    assert first.to_dict() == second.to_dict()


def test_assign_layers_adds_head_replica_to_light_node_assignments() -> None:
    # Dos nodos muy asimétricos: el ligero recibe su tramo y, además, la réplica de cabeza.
    nodes = [
        NodeCapacity("heavy", vram_gb=12.0, ram_gb=64.0),
        NodeCapacity("light", vram_gb=0.5, ram_gb=8.0),
    ]
    plan = assign_layers(nodes, 4, replicate_head_ratio=0.5)
    assert plan.head_layers == (0, 1)
    assert plan.replica_holders == ("light",)
    assert plan.assignments["heavy"] == [(0, 2)]
    assert plan.assignments["light"] == [(0, 1), (3, 3)]
    assert plan.holders(0) == ["heavy", "light"]
    assert plan.holders(2) == ["heavy"]
    # La réplica es contigua al tramo primario solo si no hay hueco entre ambos.
    assert merge_ranges(plan.assignments["light"]) == [(0, 1), (3, 3)]
    assert merge_ranges([(0, 1), (2, 3)]) == [(0, 3)]


def test_assign_layers_rejects_invalid_configuration() -> None:
    nodes = make_nodes()
    with pytest.raises(ShardingError):
        assign_layers([], 10)
    with pytest.raises(ShardingError):
        assign_layers(nodes, 0)
    with pytest.raises(ShardingError):
        assign_layers([nodes[0], nodes[0]], 10)
    with pytest.raises(ShardingError):
        assign_layers(nodes, 2)  # 3 nodos no caben en 2 capas con mínimo 1
    with pytest.raises(ShardingError):
        assign_layers(nodes, 10, replicate_head_ratio=1.5)


# ------------------------------------------------------------------- serialización
def test_plan_roundtrip_through_dict() -> None:
    plan = assign_layers(make_nodes(), 20)
    payload = plan.to_dict()
    restored = ShardingPlan.from_dict(payload)
    assert restored.assignments == plan.assignments
    assert restored.primary_owner == plan.primary_owner
    assert restored.redundancy_map == plan.redundancy_map
    assert restored.head_layers == plan.head_layers
    assert restored.replica_holders == plan.replica_holders
    assert restored.nodes() == plan.nodes()


def test_plan_owner_of_unknown_layer_raises() -> None:
    plan = assign_layers(make_nodes(), 12)
    with pytest.raises(ShardingError):
        plan.owner_of(99)
    with pytest.raises(ShardingError):
        plan.next_hop("inexistente")


def test_merge_ranges_orders_and_joins() -> None:
    assert merge_ranges([]) == []
    assert merge_ranges([(5, 7), (0, 2)]) == [(0, 2), (5, 7)]
    assert merge_ranges([(3, 4), (0, 2)]) == [(0, 4)]
    assert merge_ranges([(0, 5), (2, 3)]) == [(0, 5)]
    with pytest.raises(ShardingError):
        merge_ranges([(4, 2)])


# --------------------------------------------------------------------- rebalanceo
def test_rebalance_keeps_total_layers_and_shrinks_cluster() -> None:
    plan = assign_layers(make_nodes(), 24)
    survivors = make_nodes()[:2]
    reborn = rebalance(plan, survivors)
    assert reborn.total_layers == 24
    assert sorted(reborn.primary_owner) == list(range(24))
    assert set(reborn.assignments) == {"gpu", "mini"}
    assert reborn.head_layers is not None
    assert set(reborn.replica_holders) <= {"gpu", "mini"}
