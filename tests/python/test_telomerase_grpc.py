"""Tests gRPC de la telomerasa: el camino real que usa el orquestador en Rust.

Se levanta un servidor real con los dos servicios en el mismo puerto y se habla con él por
el stub generado. Un fallo aquí se vería en producción: es exactamente la ruta que sigue
el orquestador al recolectar, fusionar y repartir adaptadores.
"""

from __future__ import annotations

from collections.abc import Iterator

import grpc
import pytest
import torch

from hecate.dataplane.server import build_server
from hecate.dataplane.service import (
    DataPlaneError,
    DataPlaneService,
    HardwareProfile,
    PlaneSettings,
    build_fragments,
)
from hecate.mesh.v1 import hecate_pb2, hecate_pb2_grpc
from hecate.ncm_transformer.layer_fragment import DTYPE, FragmentConfig
from hecate.telomerase import (
    LoraConfig,
    TelomeraseAdapter,
    TelomeraseError,
    TelomeraseService,
)

D_MODEL = 16


def make_plane() -> DataPlaneService:
    """Plano de datos con un único fragmento de dos capas."""
    template = FragmentConfig(d_model=D_MODEL, n_heads=4, d_ff=32, seed=4242)
    fragments = build_fragments([(0, 1)], template)
    return DataPlaneService(fragments, PlaneSettings(node_id="nodo", model="ncm-base"))


def make_adapter(plane: DataPlaneService, rank: int = 2) -> TelomeraseAdapter:
    """Adaptador sobre el primer fragmento del plano."""
    fragment = next(iter(plane.fragments.values()))
    return TelomeraseAdapter(fragment, LoraConfig(rank=rank, alpha=4.0))


def local_task() -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Tarea local sintética: desplazar y escalar las activaciones."""
    generator = torch.Generator().manual_seed(7)
    pairs: list[tuple[torch.Tensor, torch.Tensor]] = []
    for _ in range(3):
        inputs = torch.randn(3, D_MODEL, generator=generator, dtype=DTYPE)
        pairs.append((inputs, inputs * 1.25 - 0.1))
    return pairs


@pytest.fixture
def telomerase() -> Iterator[tuple[grpc.Channel, TelomeraseAdapter, TelomeraseService]]:
    """Servidor real con DataPlane y Telomerase en el mismo puerto."""
    plane = make_plane()
    adapter = make_adapter(plane)
    service = TelomeraseService(adapter)
    server, port = build_server(plane, "127.0.0.1:0", max_workers=2, telomerase=service)
    server.start()
    channel = grpc.insecure_channel(f"127.0.0.1:{port}")
    grpc.channel_ready_future(channel).result(timeout=5.0)
    try:
        yield channel, adapter, service
    finally:
        channel.close()
        server.stop(grace=None)


def test_extract_returns_a_valid_payload(
    telomerase: tuple[grpc.Channel, TelomeraseAdapter, TelomeraseService],
) -> None:
    channel, adapter, _ = telomerase
    stub = hecate_pb2_grpc.TelomeraseStub(channel)
    payload = stub.Extract(hecate_pb2.ExtractRequest(adapter_id="local-1"), timeout=5.0)

    assert payload.adapter_id == "local-1"
    assert payload.base_model == "ncm-base"
    assert payload.rank == adapter.rank
    assert len(payload.tensors) == len(adapter.tensor_names)
    assert payload.samples == 0


def test_merge_averages_payloads_from_the_wire(
    telomerase: tuple[grpc.Channel, TelomeraseAdapter, TelomeraseService],
) -> None:
    channel, adapter, _ = telomerase
    stub = hecate_pb2_grpc.TelomeraseStub(channel)
    adapter.fit_local(local_task(), epochs=3)

    first = stub.Extract(hecate_pb2.ExtractRequest(adapter_id="a"), timeout=5.0)
    first.samples = 300
    second = hecate_pb2.AdapterPayload()
    second.CopyFrom(first)
    second.adapter_id = "b"
    second.samples = 100
    for tensor in second.tensors:
        tensor.data = bytes(len(tensor.data))

    merged = stub.Merge(
        hecate_pb2.MergeRequest(payloads=[first, second], adapter_id="colectivo"),
        timeout=5.0,
    )
    assert merged.adapter_id == "colectivo"
    assert merged.samples == 400
    assert merged.node_id == "swarm"
    assert merged.tensors


def test_merge_without_payloads_is_invalid_argument(
    telomerase: tuple[grpc.Channel, TelomeraseAdapter, TelomeraseService],
) -> None:
    channel, _, _ = telomerase
    stub = hecate_pb2_grpc.TelomeraseStub(channel)
    with pytest.raises(grpc.RpcError) as failure:
        stub.Merge(hecate_pb2.MergeRequest(), timeout=5.0)
    assert failure.value.code() is grpc.StatusCode.INVALID_ARGUMENT


def test_apply_injects_the_merged_adapter(
    telomerase: tuple[grpc.Channel, TelomeraseAdapter, TelomeraseService],
) -> None:
    channel, adapter, _ = telomerase
    stub = hecate_pb2_grpc.TelomeraseStub(channel)
    adapter.fit_local(local_task(), epochs=20, learning_rate=0.05)
    trained = stub.Extract(hecate_pb2.ExtractRequest(), timeout=5.0)

    # El adaptador vuelve a cero antes de recibir el fusionado.
    for parameter in adapter.parameters():
        parameter.data.zero_()
    baseline = adapter.evaluate(local_task())

    response = stub.Apply(hecate_pb2.ApplyRequest(payload=trained, scope="*"), timeout=5.0)
    assert response.applied
    assert response.adapter_id
    assert response.tensors_touched == len(adapter.tensor_names)
    assert response.parameter_count == adapter.parameter_count
    assert adapter.evaluate(local_task()) < baseline


def test_apply_rejects_an_empty_payload(
    telomerase: tuple[grpc.Channel, TelomeraseAdapter, TelomeraseService],
) -> None:
    channel, _, _ = telomerase
    stub = hecate_pb2_grpc.TelomeraseStub(channel)
    with pytest.raises(grpc.RpcError) as failure:
        stub.Apply(hecate_pb2.ApplyRequest(), timeout=5.0)
    assert failure.value.code() is grpc.StatusCode.INVALID_ARGUMENT


def test_stats_count_the_operations(
    telomerase: tuple[grpc.Channel, TelomeraseAdapter, TelomeraseService],
) -> None:
    channel, _adapter, _ = telomerase
    stub = hecate_pb2_grpc.TelomeraseStub(channel)
    payload = stub.Extract(hecate_pb2.ExtractRequest(), timeout=5.0)
    stub.Merge(hecate_pb2.MergeRequest(payloads=[payload]), timeout=5.0)
    stub.Apply(hecate_pb2.ApplyRequest(payload=payload), timeout=5.0)
    stats = stub.Stats(hecate_pb2.StatsRequest(), timeout=5.0)

    assert stats.adapters == 1
    assert stats.extracted == 1
    assert stats.merged == 1
    assert stats.applied == 1
    assert stats.last_operation_ms >= 0.0


def test_service_without_adapter_refuses_to_cede() -> None:
    """Un nodo sin telomerasa existe, pero no puede ceder ni adoptar carga."""
    plane = make_plane()
    server, port = build_server(plane, "127.0.0.1:0", max_workers=1, telomerase=TelomeraseService())
    server.start()
    channel = grpc.insecure_channel(f"127.0.0.1:{port}")
    grpc.channel_ready_future(channel).result(timeout=5.0)
    try:
        stub = hecate_pb2_grpc.TelomeraseStub(channel)
        with pytest.raises(grpc.RpcError) as failure:
            stub.Extract(hecate_pb2.ExtractRequest(), timeout=5.0)
        assert failure.value.code() is grpc.StatusCode.FAILED_PRECONDITION

        with pytest.raises(grpc.RpcError) as apply_failure:
            stub.Apply(
                hecate_pb2.ApplyRequest(
                    payload=hecate_pb2.AdapterPayload(adapter_id="x", base_model="ncm-base", rank=2)
                ),
                timeout=5.0,
            )
        assert apply_failure.value.code() is grpc.StatusCode.FAILED_PRECONDITION

        stats = stub.Stats(hecate_pb2.StatsRequest(), timeout=5.0)
        assert stats.adapters == 0
    finally:
        channel.close()
        server.stop(grace=None)


def test_profile_rpc_returns_the_declared_hardware() -> None:
    """``Profile`` da al orquestador lo que necesita para decidir el crecimiento."""
    plane = make_plane()
    plane.settings = PlaneSettings(
        node_id="nodo-perfil",
        model="ncm-base",
        hardware=HardwareProfile(
            vram_gb=6.0,
            ram_gb=32.0,
            npu_tops=8.0,
            latency_ms=2.5,
            has_telomerase=True,
            local_models=["ncm-vision"],
        ),
    )
    server, port = build_server(plane, "127.0.0.1:0", max_workers=1)
    server.start()
    channel = grpc.insecure_channel(f"127.0.0.1:{port}")
    grpc.channel_ready_future(channel).result(timeout=5.0)
    try:
        stub = hecate_pb2_grpc.DataPlaneStub(channel)
        profile = stub.Profile(hecate_pb2.ProfileRequest(), timeout=5.0)
        assert profile.node_id == "nodo-perfil"
        assert profile.vram_gb == pytest.approx(6.0)
        assert profile.ram_gb == pytest.approx(32.0)
        assert profile.npu_tops == pytest.approx(8.0)
        assert profile.latency_ms == pytest.approx(2.5)
        assert profile.has_telomerase
        assert list(profile.local_models) == ["ncm-vision"]
    finally:
        channel.close()
        server.stop(grace=None)


def test_hardware_profile_validates_its_ranges() -> None:
    with pytest.raises(DataPlaneError):
        HardwareProfile(vram_gb=-1.0)
    with pytest.raises(DataPlaneError):
        HardwareProfile(latency_ms=0.0)


def test_telomerase_error_is_a_value_error() -> None:
    """La jerarquía de errores importa: el servicio traduce ``TelomeraseError``."""
    assert issubclass(TelomeraseError, ValueError)
