"""Tests del servicio gRPC del plano de datos.

Se levanta un servidor real en un puerto efímero y se le habla con el stub generado:
es la misma ruta que usa el worker en Rust, así que un fallo aquí se vería en producción.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator

import grpc
import pytest
import torch
from helpers import assert_tensors_close, deterministic_activations

from hecate.dataplane.server import (
    build_parser,
    main,
    parse_layers,
    serve,
    serve_in_background,
    settings_from_args,
)
from hecate.dataplane.service import (
    ELEMENT_BYTES,
    MAX_ELEMENTS,
    DataPlaneError,
    DataPlaneService,
    PlaneSettings,
    build_fragments,
    decode_activations,
    encode_activations,
)
from hecate.mesh.v1 import hecate_pb2, hecate_pb2_grpc
from hecate.ncm_tokenizer.tokenizer_wrapper import TokenizerConfig
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment


def make_service(layers: str = "0-5,6-11", **settings: str) -> DataPlaneService:
    """Servicio con dos fragmentos deterministas."""
    fragments = build_fragments(
        parse_layers(layers), FragmentConfig(d_model=24, n_heads=4, d_ff=48)
    )
    return DataPlaneService(
        fragments,
        PlaneSettings(
            node_id=settings.get("node_id", "nodo-a"),
            model=settings.get("model", "ncm-dev"),
            device="cpu",
            tokenizer=TokenizerConfig(frame_dim=16, codebook_size=32, num_stages=3),
        ),
    )


@pytest.fixture
def service() -> DataPlaneService:
    return make_service()


@pytest.fixture
def channel(service: DataPlaneService) -> Iterator[tuple[grpc.Channel, int]]:
    server, port = serve_in_background(service, "127.0.0.1:0", max_workers=2)
    grpc_channel = grpc.insecure_channel(f"127.0.0.1:{port}")
    grpc.channel_ready_future(grpc_channel).result(timeout=5.0)
    try:
        yield grpc_channel, port
    finally:
        grpc_channel.close()
        server.stop(grace=None)


# --------------------------------------------------------------------- utilidades
def test_activation_codec_roundtrip() -> None:
    original = deterministic_activations(2, 6)
    payload = encode_activations(original)
    assert len(payload) == 2 * 6 * ELEMENT_BYTES
    decoded = decode_activations(payload, 2, 6)
    assert_tensors_close(decoded, original)


def test_activation_codec_validation() -> None:
    with pytest.raises(DataPlaneError):
        decode_activations(b"", 0, 4)
    with pytest.raises(DataPlaneError):
        decode_activations(b"\x00" * 8, 2, 2)
    with pytest.raises(DataPlaneError):
        decode_activations(b"\x00" * 16, 4096, 4096)
    with pytest.raises(DataPlaneError):
        encode_activations(torch.zeros(4))
    with pytest.raises(DataPlaneError):
        encode_activations(torch.zeros(1, MAX_ELEMENTS + 1))


def test_parse_layers() -> None:
    assert parse_layers("0-5,6-11") == [(0, 5), (6, 11)]
    assert parse_layers("12") == [(12, 12)]
    assert parse_layers(" 3-4 , 5 ") == [(3, 4), (5, 5)]
    with pytest.raises(ValueError):
        parse_layers("")
    with pytest.raises(ValueError):
        parse_layers("5-1")
    with pytest.raises(ValueError):
        parse_layers("abc")


def test_build_fragments_validation() -> None:
    with pytest.raises(DataPlaneError):
        build_fragments([], FragmentConfig())
    with pytest.raises(DataPlaneError):
        build_fragments([(5, 1)], FragmentConfig())
    fragments = build_fragments([(0, 1), (2, 3)], FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    assert [fragment.layer_start for fragment in fragments] == [0, 2]


# ------------------------------------------------------------------ construcción
def test_service_validation() -> None:
    with pytest.raises(DataPlaneError):
        DataPlaneService([])
    duplicate = [
        NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_start=0, layer_end=1)),
        NcmLayerFragment(
            FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_start=0, layer_end=1, seed=5)
        ),
    ]
    with pytest.raises(DataPlaneError):
        DataPlaneService(duplicate)
    overlapping = [
        NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_start=0, layer_end=3)),
        NcmLayerFragment(
            FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_start=2, layer_end=5, seed=5)
        ),
    ]
    with pytest.raises(DataPlaneError):
        DataPlaneService(overlapping)


def test_service_metadata(service: DataPlaneService) -> None:
    description = service.describe()
    assert description["node_id"] == "nodo-a"
    assert description["d_model"] == 24
    assert description["layers"] == [(0, 5), (6, 11)]
    assert service.layers() == [(0, 5), (6, 11)]
    assert sorted(service.fragments) == [0, 6]
    health = service.health()
    assert health["alive"] is True
    assert health["served_requests"] == 0


# ------------------------------------------------------------------------ RPCs
def test_describe_rpc(channel: tuple[grpc.Channel, int]) -> None:
    grpc_channel, _ = channel
    stub = hecate_pb2_grpc.DataPlaneStub(grpc_channel)
    response = stub.Describe(hecate_pb2.DescribeRequest())
    assert response.node_id == "nodo-a"
    assert response.model == "ncm-dev"
    assert response.d_model == 24
    assert response.dtype_bytes == ELEMENT_BYTES
    assert [(layer.first, layer.last) for layer in response.layers] == [(0, 5), (6, 11)]
    assert response.tokenizer_vocab_size == 96
    assert response.device == "cpu"


def test_forward_rpc_matches_local_execution(
    channel: tuple[grpc.Channel, int], service: DataPlaneService
) -> None:
    grpc_channel, _ = channel
    stub = hecate_pb2_grpc.DataPlaneStub(grpc_channel)
    activations = deterministic_activations(3, 24)
    response = stub.Forward(
        hecate_pb2.ForwardRequest(
            request_id="req-1",
            layer_start=0,
            token_count=3,
            d_model=24,
            activations=encode_activations(activations),
            want_trace=True,
        )
    )
    assert response.request_id == "req-1"
    assert response.layer_end == 5
    assert response.token_count == 3
    assert response.d_model == 24
    assert list(response.trace) == ["nodo-a"]
    assert response.compute_ms >= 0.0

    expected = service.fragments[0](activations)
    assert_tensors_close(decode_activations(response.activations, 3, 24), expected)

    health = stub.Health(hecate_pb2.HealthRequest())
    assert health.alive is True
    assert health.served_requests == 1
    assert health.latency_ms >= 0.0


def test_forward_rpc_rejects_unknown_layer(channel: tuple[grpc.Channel, int]) -> None:
    grpc_channel, _ = channel
    stub = hecate_pb2_grpc.DataPlaneStub(grpc_channel)
    activations = deterministic_activations(1, 24)
    with pytest.raises(grpc.RpcError) as error:
        stub.Forward(
            hecate_pb2.ForwardRequest(
                request_id="bad",
                layer_start=3,
                token_count=1,
                d_model=24,
                activations=encode_activations(activations),
            )
        )
    assert error.value.code() == grpc.StatusCode.FAILED_PRECONDITION
    assert "empiece en 3" in error.value.details()


def test_forward_rpc_rejects_bad_dimension(channel: tuple[grpc.Channel, int]) -> None:
    grpc_channel, _ = channel
    stub = hecate_pb2_grpc.DataPlaneStub(grpc_channel)
    activations = deterministic_activations(1, 12)
    with pytest.raises(grpc.RpcError) as error:
        stub.Forward(
            hecate_pb2.ForwardRequest(
                request_id="bad",
                layer_start=0,
                token_count=1,
                d_model=12,
                activations=encode_activations(activations),
            )
        )
    assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    assert "d_model" in error.value.details()


def test_forward_rpc_rejects_bad_payload(channel: tuple[grpc.Channel, int]) -> None:
    grpc_channel, _ = channel
    stub = hecate_pb2_grpc.DataPlaneStub(grpc_channel)
    with pytest.raises(grpc.RpcError) as error:
        stub.Forward(
            hecate_pb2.ForwardRequest(
                request_id="bad",
                layer_start=0,
                token_count=2,
                d_model=24,
                activations=b"\x00" * 8,
            )
        )
    assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT


def test_forward_without_trace(channel: tuple[grpc.Channel, int]) -> None:
    grpc_channel, _ = channel
    stub = hecate_pb2_grpc.DataPlaneStub(grpc_channel)
    activations = deterministic_activations(1, 24)
    response = stub.Forward(
        hecate_pb2.ForwardRequest(
            request_id="quiet",
            layer_start=6,
            token_count=1,
            d_model=24,
            activations=encode_activations(activations),
            want_trace=False,
        )
    )
    assert response.layer_end == 11
    assert list(response.trace) == []


def test_two_fragments_execute_different_math(
    channel: tuple[grpc.Channel, int], service: DataPlaneService
) -> None:
    """Cada fragmento tiene pesos propios: el segundo no reproduce al primero."""
    grpc_channel, _ = channel
    stub = hecate_pb2_grpc.DataPlaneStub(grpc_channel)
    activations = deterministic_activations(2, 24)
    first = stub.Forward(
        hecate_pb2.ForwardRequest(
            request_id="a",
            layer_start=0,
            token_count=2,
            d_model=24,
            activations=encode_activations(activations),
        )
    )
    second = stub.Forward(
        hecate_pb2.ForwardRequest(
            request_id="b",
            layer_start=6,
            token_count=2,
            d_model=24,
            activations=encode_activations(activations),
        )
    )
    left = decode_activations(first.activations, 2, 24)
    right = decode_activations(second.activations, 2, 24)
    assert not torch.allclose(left, right)
    assert_tensors_close(right, service.fragments[6](activations))


# --------------------------------------------------- perfil de hardware (R4, 2026-10-27)
def test_vram_gb_llega_al_perfil() -> None:
    """``--vram-gb`` debe aparecer en ``Profile`` a través de gRPC.

    Antes de la corrección de R4, ``PlaneSettings`` se construía sin ``hardware=`` y todo
    nodo real anunciaba ``vram_gb=0.0`` por mucho que se le pasara el argumento. El bug no
    rompía ningún test porque nadie leía el perfil de vuelta.
    """
    arguments = build_parser().parse_args(["--layers", "0-5", "--vram-gb", "24"])
    settings = settings_from_args(arguments)
    assert settings.hardware.vram_gb == 24.0

    fragments = build_fragments([(0, 5)], FragmentConfig(d_model=24, n_heads=4, d_ff=48))
    service = DataPlaneService(fragments, settings)
    server, port = serve_in_background(service, "127.0.0.1:0", max_workers=2)
    grpc_channel = grpc.insecure_channel(f"127.0.0.1:{port}")
    grpc.channel_ready_future(grpc_channel).result(timeout=5.0)
    try:
        stub = hecate_pb2_grpc.DataPlaneStub(grpc_channel)
        profile = stub.Profile(hecate_pb2.ProfileRequest())
    finally:
        grpc_channel.close()
        server.stop(grace=None)

    assert profile.vram_gb == pytest.approx(24.0)
    assert profile.ram_gb == pytest.approx(16.0)


def test_local_models_y_telomerasa_se_anuncian() -> None:
    """Un nodo que cede IA local anuncia sus modelos y su telomerasa."""
    arguments = build_parser().parse_args(
        ["--layers", "0-5", "--telomerase", "--local-model", "ncm-a", "--local-model", "ncm-b"]
    )
    profile = DataPlaneService(
        build_fragments([(0, 5)], FragmentConfig(d_model=24, n_heads=4, d_ff=48)),
        settings_from_args(arguments),
    ).profile()
    assert profile.has_telomerase is True
    assert list(profile.local_models) == ["ncm-a", "ncm-b"]


def test_local_model_sin_telomerasa_falla_al_arrancar() -> None:
    """Declarar modelos propios sin telomerasa se rechaza en vez de ignorarse.

    ``has_local_intelligence`` exige las dos cosas; anunciar sólo una haría que el
    planificador ignorara el nodo en silencio.
    """
    arguments = build_parser().parse_args(["--layers", "0-5", "--local-model", "ncm-a"])
    with pytest.raises(DataPlaneError):
        settings_from_args(arguments)


def test_sin_argumentos_el_perfil_es_el_declarado_por_defecto() -> None:
    """Los valores por defecto siguen siendo los documentados."""
    settings = settings_from_args(build_parser().parse_args(["--layers", "0-5"]))
    assert settings.hardware.vram_gb == 0.0
    assert settings.hardware.ram_gb == 16.0
    assert settings.hardware.has_telomerase is False
    assert settings.hardware.local_models == []


# --------------------------------------------------- arranque y CLI (`main`, `serve`)
def test_main_arranca_y_devuelve_cero(monkeypatch: pytest.MonkeyPatch) -> None:
    """``main`` construye el servicio y delega en ``serve``.

    Se intercepta ``serve`` porque bloquea hasta SIGINT: sin interceptarlo el test colgaría.
    Lo que se verifica es la **construcción** (capas, fragmentos, ajustes) y el código de
    salida, no el bucle del servidor.
    """
    visto: dict[str, object] = {}

    def fake_serve(service: DataPlaneService, listen: str, **kwargs: object) -> None:
        visto["service"] = service
        visto["listen"] = listen
        visto["kwargs"] = kwargs

    monkeypatch.setattr("hecate.dataplane.server.serve", fake_serve)
    code = main(["--layers", "0-5", "--listen", "127.0.0.1:0", "--vram-gb", "12"])
    assert code == 0
    assert visto["listen"] == "127.0.0.1:0"
    service = visto["service"]
    assert isinstance(service, DataPlaneService)
    assert service.settings.hardware.vram_gb == 12.0


def test_main_con_telomerase_la_registra(monkeypatch: pytest.MonkeyPatch) -> None:
    """``--telomerase`` construye el servicio secundario y lo pasa a ``serve``."""
    visto: dict[str, object] = {}

    def fake_serve(service: DataPlaneService, listen: str, **kwargs: object) -> None:
        visto["kwargs"] = kwargs

    monkeypatch.setattr("hecate.dataplane.server.serve", fake_serve)
    code = main(["--layers", "0-5", "--telomerase", "--adapter-rank", "2"])
    assert code == 0
    assert visto["kwargs"]["telomerase"] is not None


def test_main_devuelve_dos_si_las_capas_son_invalidas(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Un rango de capas inválido es error de uso: código 2 y mensaje en stderr."""
    code = main(["--layers", "5-1"])
    assert code == 2
    assert "rango de capas inválido" in capsys.readouterr().err


def test_main_devuelve_dos_si_el_hardware_es_incoherente(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``--local-model`` sin ``--telomerase`` se rechaza al arrancar, no se ignora."""
    code = main(["--layers", "0-5", "--local-model", "ncm-a"])
    assert code == 2
    assert "telomerase" in capsys.readouterr().err


def test_serve_arranca_y_se_detiene_con_una_senal(monkeypatch: pytest.MonkeyPatch) -> None:
    """``serve`` registra los manejadores de señal, sirve y se detiene sin colgar.

    La parada se simula disparando el manejador registrado en vez de enviar una señal real:
    enviar SIGINT al propio proceso abortaría pytest, y lanzar un subproceso no permitiría
    medir la cobertura de esta función.
    """
    fragments = build_fragments([(0, 5)], FragmentConfig(d_model=24, n_heads=4, d_ff=48))
    service = DataPlaneService(fragments, PlaneSettings(node_id="nodo-signal"))

    handlers: dict[int, object] = {}

    def fake_signal(signum: int, handler: object) -> None:
        handlers[signum] = handler

    monkeypatch.setattr("hecate.dataplane.server.signal.signal", fake_signal)
    monkeypatch.setattr("hecate.dataplane.server.signal.SIGINT", 2)
    monkeypatch.setattr("hecate.dataplane.server.signal.SIGTERM", 15)

    class EventoInmediato(threading.Event):
        """``wait`` devuelve de inmediato tras ejecutar la parada registrada."""

        def wait(self, timeout: float | None = None) -> bool:
            del timeout
            # Se dispara el manejador para ejercitar ``_handle``.
            for handler in handlers.values():
                assert callable(handler)
                handler(2, None)
            return True

    monkeypatch.setattr("hecate.dataplane.server.threading.Event", EventoInmediato)
    monkeypatch.setattr("hecate.dataplane.server.threading", threading, raising=False)

    serve(service, "127.0.0.1:0", max_workers=1)
    assert set(handlers) == {2, 15}
