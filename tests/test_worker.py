"""Tests del worker TCP, del orquestador y del descubrimiento de nodos."""

from __future__ import annotations

import importlib.util
import socket
from collections.abc import Iterator

import pytest

from hecate.discovery.mdns_discovery import (
    DiscoveredNode,
    DiscoveryError,
    DiscoveryUnavailable,
    MdnsDiscovery,
    NodeRegistry,
)
from hecate.ncm_transformer.layer_fragment import (
    FragmentConfig,
    FragmentError,
    NcmLayerFragment,
    decode_activations,
    encode_activations,
)
from hecate.orchestrator.cluster_orchestrator import ClusterError, ClusterOrchestrator
from hecate.scheduler.weighted_sharding import NodeCapacity, ShardingPlan, assign_layers
from hecate.worker.node_worker import (
    NodeWorker,
    WorkerError,
    recv_message,
    request,
    send_message,
)
from helpers import activations, assert_activations_close, free_port


@pytest.fixture
def standalone_worker() -> Iterator[NodeWorker]:
    """Worker autónomo con un fragmento de dos capas."""
    worker = NodeWorker(
        "solo",
        mode="standalone",
        fragment=NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=1, seed=99)),
    )
    worker.start()
    try:
        yield worker
    finally:
        worker.stop()


@pytest.fixture
def cluster_pair() -> Iterator[tuple[NodeWorker, NodeWorker, ShardingPlan]]:
    """Dos workers encadenados con un plan de 12 capas sin réplicas."""
    nodes = [
        NodeCapacity("a", vram_gb=6.0, ram_gb=32.0, latency_ms=1.0),
        NodeCapacity("b", vram_gb=1.0, ram_gb=8.0, npu_tops=4.0, latency_ms=2.0),
    ]
    plan = assign_layers(nodes, 12, replicate_head_ratio=0.0)
    first = NodeWorker("a", "cluster", plan=plan, capacity=nodes[0])
    second = NodeWorker("b", "cluster", plan=plan, capacity=nodes[1])
    first.set_next_hop(*second.address)
    first.start()
    second.start()
    try:
        yield first, second, plan
    finally:
        first.stop()
        second.stop()


# --------------------------------------------------------------------- transporte
def test_message_roundtrip_over_socketpair() -> None:
    left, right = socket.socketpair()
    try:
        send_message(left, {"op": "health", "protocol": 1}, b"\x00\x01")
        header, payload = recv_message(right)
        assert header["op"] == "health"
        assert payload == b"\x00\x01"
    finally:
        left.close()
        right.close()


def test_activation_pack_roundtrip_and_validation() -> None:
    original = activations(tokens=2, dim=6)
    payload, rows, cols = encode_activations(original)
    assert (rows, cols) == (2, 6)
    assert len(payload) == 2 * 6 * 4
    restored = decode_activations(payload, rows, cols)
    assert restored[0][0] == pytest.approx(original[0][0], abs=1e-6)
    assert restored[1][5] == pytest.approx(original[1][5], abs=1e-6)
    with pytest.raises(FragmentError):
        decode_activations(payload, rows, cols + 1)
    with pytest.raises(FragmentError):
        encode_activations([])
    with pytest.raises(FragmentError):
        encode_activations([[1.0, 2.0], [3.0]])


# ------------------------------------------------------------------------- worker
def test_standalone_infer_matches_fragment(standalone_worker: NodeWorker) -> None:
    data = activations(dim=standalone_worker.d_model)
    expected = NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=1, seed=99)).forward(data)
    assert_activations_close(standalone_worker.infer(data), expected)


def test_health_check_contract(standalone_worker: NodeWorker) -> None:
    health = standalone_worker.health_check()
    assert health["alive"] is True
    assert 0.0 <= health["load"] <= 1.0
    assert health["latency_ms"] >= 0.0
    assert health["node_id"] == "solo"
    standalone_worker.infer(activations(dim=standalone_worker.d_model))
    after = standalone_worker.health_check()
    assert after["served_requests"] == 1
    assert after["latency_ms"] > 0.0
    assert 0.0 <= after["load"] <= 1.0


def test_worker_serves_activations_over_tcp(standalone_worker: NodeWorker) -> None:
    data = activations(dim=standalone_worker.d_model)
    header, output = standalone_worker.send_activations(data)
    assert header["op"] == "forward_result"
    assert header["trace"] == ["solo"]
    assert header["rows"] == len(data)
    assert_activations_close(output, standalone_worker.infer(data))


def test_worker_remote_health_uses_real_socket(standalone_worker: NodeWorker) -> None:
    remote = standalone_worker.remote_health()
    assert remote["op"] == "health"
    assert remote["alive"] is True


def test_worker_rejects_unknown_layer(standalone_worker: NodeWorker) -> None:
    payload, rows, cols = encode_activations(activations(dim=standalone_worker.d_model))
    with pytest.raises(WorkerError):
        request(
            standalone_worker.host,
            standalone_worker.port,
            {"op": "forward", "rows": rows, "cols": cols, "next_layer": 42},
            payload,
        )


def test_worker_rejects_wrong_model_dimension(standalone_worker: NodeWorker) -> None:
    payload, rows, cols = encode_activations(activations(dim=standalone_worker.d_model + 4))
    with pytest.raises(WorkerError):
        request(
            standalone_worker.host,
            standalone_worker.port,
            {"op": "forward", "rows": rows, "cols": cols, "next_layer": 0},
            payload,
        )


def test_worker_rejects_unknown_operation(standalone_worker: NodeWorker) -> None:
    with pytest.raises(WorkerError):
        request(standalone_worker.host, standalone_worker.port, {"op": "telekinesis"})


def test_worker_configuration_validation() -> None:
    with pytest.raises(WorkerError):
        NodeWorker("", mode="standalone")
    with pytest.raises(WorkerError):
        NodeWorker("x", mode="turbo")  # type: ignore[arg-type]
    with pytest.raises(WorkerError):
        NodeWorker("x", mode="standalone", port=-5)
    with pytest.raises(WorkerError):
        NodeWorker("x", mode="standalone", request_timeout=0.0)


def test_stopped_worker_reports_dead() -> None:
    worker = NodeWorker("efimero", mode="standalone")
    worker.start()
    worker.stop()
    assert worker.health_check()["alive"] is False
    assert worker.is_running is False
    with pytest.raises(WorkerError):
        worker.remote_health()


def test_worker_without_plan_serves_single_fragment() -> None:
    worker = NodeWorker("simple", mode="standalone")
    assert worker.first_layer == 0
    assert worker.last_layer == 0
    assert worker.layers == [(0, 0)]
    worker.stop()


# ------------------------------------------------------------------- pipeline TCP
def test_cluster_pair_forwards_and_matches_local_chain(
    cluster_pair: tuple[NodeWorker, NodeWorker, ShardingPlan],
) -> None:
    first, second, plan = cluster_pair
    assert plan.assignments["a"] == [(0, 7)]
    assert plan.assignments["b"] == [(8, 11)]

    data = activations(tokens=2, dim=first.d_model)
    header, output = first.send_activations(data, request_id="req-1")
    expected = second.fragment.forward(first.fragment.forward(data))

    assert header["trace"] == ["a", "b"]
    assert header["last_layer"] == 11
    assert header["request_id"] == "req-1"
    assert_activations_close(output, expected, rel=1e-5, abs_tol=1e-6)
    assert first.health_check()["served_requests"] == 1
    assert second.health_check()["served_requests"] == 1


def test_cluster_worker_without_next_hop_answers_locally(
    cluster_pair: tuple[NodeWorker, NodeWorker, ShardingPlan],
) -> None:
    _, second, _ = cluster_pair
    data = activations(dim=second.d_model)
    header, output = second.send_activations(data)
    assert header["trace"] == ["b"]
    assert_activations_close(output, second.fragment.forward(data))


# --------------------------------------------------------------------- orquestador
def cluster_nodes() -> list[NodeCapacity]:
    """Tres nodos con puertos libres reservados explícitamente."""
    return [
        NodeCapacity("gpu", vram_gb=6.0, ram_gb=32.0, latency_ms=1.0, port=free_port()),
        NodeCapacity(
            "mini", vram_gb=0.0, ram_gb=8.0, npu_tops=6.0, latency_ms=2.0, port=free_port()
        ),
        NodeCapacity(
            "laptop", vram_gb=1.0, ram_gb=8.0, npu_tops=2.0, latency_ms=3.0, port=free_port()
        ),
    ]


def two_nodes() -> list[NodeCapacity]:
    """Dos nodos gemelos: el reparto queda 50/50 y la cola replica la cabeza completa."""
    return [
        NodeCapacity("head", vram_gb=6.0, ram_gb=32.0, latency_ms=1.0, port=free_port()),
        NodeCapacity("tail", vram_gb=6.0, ram_gb=32.0, latency_ms=1.0, port=free_port()),
    ]


def test_orchestrator_deploys_serves_and_stops() -> None:
    orchestrator = ClusterOrchestrator(
        cluster_nodes(), 12, health_interval=0.2, failure_threshold=2
    )
    try:
        route = orchestrator.start()
        status = orchestrator.status()
        assert status["state"] == "healthy"
        assert status["model"] == "ncm-full"
        assert route.nodes == ("gpu", "mini", "laptop")
        assert set(orchestrator.workers) == {"gpu", "mini", "laptop"}
        assert sorted(orchestrator.plan.primary_owner) == list(range(12))
        assert orchestrator.plan.uncovered_layers() == []
        assert status["plan"]["total_layers"] == 12

        data = activations(tokens=2, dim=24)
        header, output = orchestrator.forward(data, request_id="cluster-1")
        gpu, mini, laptop = (orchestrator.workers[name] for name in ("gpu", "mini", "laptop"))
        expected = laptop.fragment_for(10).forward(
            mini.fragment_for(7).forward(gpu.fragment_for(0).forward(data))
        )
        assert header["trace"] == ["gpu", "mini", "laptop"]
        assert_activations_close(output, expected, rel=1e-5, abs_tol=1e-6)
        assert orchestrator.status()["workers"]["gpu"]["served_requests"] == 1
    finally:
        orchestrator.shutdown()
    assert orchestrator.status()["state"] == "stopped"


def test_orchestrator_failover_uses_replica_without_degrading() -> None:
    # 60 % de cabeza replica por completo el tramo del nodo más potente (0-6).
    orchestrator = ClusterOrchestrator(
        cluster_nodes(),
        12,
        health_interval=0.2,
        failure_threshold=2,
        replicate_head_ratio=0.6,
    )
    try:
        route = orchestrator.start()
        assert route.nodes == ("gpu", "mini", "laptop")
        assert orchestrator.plan.head_layers == (0, 6)
        assert orchestrator.plan.assignments["gpu"] == [(0, 6)]
        assert orchestrator.plan.redundancy_map[0] == ["gpu", "laptop"]

        orchestrator.workers["gpu"].stop()
        orchestrator.monitor_once()
        orchestrator.monitor_once()

        status = orchestrator.status()
        assert status["state"] == "healthy"
        assert status["failed_nodes"] == ["gpu"]
        assert status["model"] == "ncm-full"
        assert orchestrator.active_route is not None
        assert "gpu" not in orchestrator.active_route.nodes
        # La cola sirve la cabeza replicada y vuelve a aparecer para las capas 10-11.
        assert orchestrator.active_route.nodes == ("laptop", "mini", "laptop")
        assert any(event["kind"] == "failover" for event in status["events"])

        data = activations(tokens=2, dim=24)
        header, output = orchestrator.forward(data)
        assert header["trace"] == ["laptop", "mini", "laptop"]
        laptop = orchestrator.workers["laptop"]
        mini = orchestrator.workers["mini"]
        expected = laptop.fragment_for(10).forward(
            mini.fragment_for(7).forward(laptop.fragment_for(0).forward(data))
        )
        assert_activations_close(output, expected, rel=1e-5, abs_tol=1e-6)
    finally:
        orchestrator.shutdown()


def test_orchestrator_degrades_when_no_replica_covers_the_lost_layers() -> None:
    orchestrator = ClusterOrchestrator(
        cluster_nodes(), 12, health_interval=0.2, failure_threshold=2
    )
    try:
        orchestrator.start()
        orchestrator.workers["gpu"].stop()
        orchestrator.monitor_once()
        assert orchestrator.status()["state"] == "healthy"  # un fallo, umbral 2
        orchestrator.monitor_once()

        status = orchestrator.status()
        assert status["state"] == "degraded"
        assert status["model"] == "ncm-tiny"
        assert set(orchestrator.plan.assignments) == {"mini", "laptop"}
        assert sorted(orchestrator.plan.primary_owner) == list(range(12))
        assert any(event["kind"] == "degrade" for event in status["events"])

        header, output = orchestrator.forward(activations(tokens=2, dim=24))
        assert "gpu" not in header["trace"]
        assert len(output) == 2
    finally:
        orchestrator.shutdown()


def test_orchestrator_adds_node_hot_and_rebalances() -> None:
    nodes = two_nodes()
    orchestrator = ClusterOrchestrator(
        nodes, 12, health_interval=0.2, failure_threshold=2, replicate_head_ratio=0.5
    )
    try:
        orchestrator.start()
        newcomer = NodeCapacity(
            "newcomer", vram_gb=2.0, ram_gb=16.0, npu_tops=3.0, latency_ms=4.0, port=free_port()
        )
        route = orchestrator.add_node(newcomer)
        assert "newcomer" in orchestrator.workers
        assert set(orchestrator.plan.assignments) == {"head", "tail", "newcomer"}
        assert sorted(orchestrator.plan.primary_owner) == list(range(12))
        assert set(route.nodes) <= {"head", "tail", "newcomer"}
        header, _ = orchestrator.forward(activations(tokens=1, dim=24))
        assert header["op"] == "forward_result"
    finally:
        orchestrator.shutdown()


def test_orchestrator_validation_errors() -> None:
    with pytest.raises(ClusterError):
        ClusterOrchestrator([], 12)
    with pytest.raises(ClusterError):
        ClusterOrchestrator(cluster_nodes(), 0)
    duplicated = [
        NodeCapacity("dup", vram_gb=1.0, ram_gb=1.0),
        NodeCapacity("dup", vram_gb=2.0, ram_gb=2.0),
    ]
    with pytest.raises(ClusterError):
        ClusterOrchestrator(duplicated, 12)
    shared = free_port()
    same_ports = [
        NodeCapacity("one", vram_gb=1.0, ram_gb=1.0, port=shared),
        NodeCapacity("two", vram_gb=1.0, ram_gb=1.0, port=shared),
    ]
    with pytest.raises(ClusterError):
        ClusterOrchestrator(same_ports, 12)


def test_orchestrator_forward_requires_active_route() -> None:
    orchestrator = ClusterOrchestrator(cluster_nodes(), 12)
    try:
        with pytest.raises(ClusterError):
            orchestrator.forward(activations(dim=24))
    finally:
        orchestrator.shutdown()


# -------------------------------------------------------------------- descubrimiento
def test_node_registry_tracks_seeds_and_prunes_stale() -> None:
    registry = NodeRegistry(ttl_seconds=5.0)
    registry.add_seed("n1", "127.0.0.1", 9001, {"vram_gb": 6.0})
    registry.upsert(DiscoveredNode("n2", "127.0.0.2", 9002, {"ram_gb": 16.0}))
    assert len(registry) == 2
    assert "n1" in registry
    snapshot = registry.snapshot()
    assert [node.node_id for node in snapshot] == ["n1", "n2"]
    capacities = registry.capacities()
    assert capacities[0].node_id == "n1"
    assert capacities[0].port == 9001
    assert capacities[1].ram_gb == 16.0
    assert registry.remove("n1") is True
    assert registry.remove("n1") is False
    assert registry.get("n2") is not None
    stale = registry.prune(now=snapshot[-1].last_seen + 10.0)
    assert stale == ["n2"]
    assert len(registry) == 0


def test_discovered_node_converts_to_node_capacity() -> None:
    node = DiscoveredNode("n1", "10.0.0.5", 8123, {"vram_gb": 6.0, "npu_tops": 4.0})
    capacity = node.to_node_capacity()
    assert capacity.node_id == "n1"
    assert capacity.host == "10.0.0.5"
    assert capacity.port == 8123
    assert capacity.npu_tops == 4.0
    assert node.to_dict()["source"] == "mdns"


def test_mdns_validation_and_optional_dependency() -> None:
    with pytest.raises(DiscoveryError):
        MdnsDiscovery("", 9000)
    with pytest.raises(DiscoveryError):
        MdnsDiscovery("n1", 0)
    discovery = MdnsDiscovery("n1", 9000, {"vram_gb": 6.0}, seed_nodes=[("n2", "127.0.0.1", 9001)])
    assert discovery.service_name == f"n1.{discovery.service_type}"
    assert discovery.running is False
    assert discovery.scan()[0].node_id == "n2"
    if importlib.util.find_spec("zeroconf") is None:
        with pytest.raises(DiscoveryUnavailable):
            discovery.start()
    else:  # pragma: no cover - depende del entorno
        pytest.skip("zeroconf instalado: no se comprueba la ruta de dependencia ausente")
