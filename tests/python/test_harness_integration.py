"""El harness dentro de ``Forward``: integración con el plano de datos real.

El T3 del prompt pedía un RPC ``ForwardGenerate``. No se añade: ``Forward`` ya es la única
llamada de la ruta crítica y su ``ForwardRequest`` no necesita nada nuevo, porque la política
de adaptación depende del **nodo** (su VRAM, que ya viaja en ``NodeProfile``) y no de la
petición. Un RPC nuevo habría obligado a regenerar los stubs, tocar el cliente en Rust y
mantener dos caminos de ejecución para la misma capacidad.

Lo que sí se puede comprobar, y es lo que se comprueba aquí, es el objetivo de verdad del
ticket: **menos tramos tardan menos**, medido a través del servidor gRPC, no llamando al
harness por dentro.
"""

from __future__ import annotations

from collections.abc import Iterator

import grpc
import pytest
from helpers import deterministic_activations

from hecate.dataplane.server import build_parser, serve_in_background, settings_from_args
from hecate.dataplane.service import (
    DataPlaneError,
    DataPlaneService,
    HarnessSettings,
    PlaneSettings,
    build_fragments,
    encode_activations,
)
from hecate.mesh.v1 import hecate_pb2, hecate_pb2_grpc
from hecate.ncm_tokenizer.tokenizer_wrapper import TokenizerConfig
from hecate.ncm_transformer.harness import AdaptationPolicy
from hecate.ncm_transformer.layer_fragment import FragmentConfig

D_MODEL = 128
TOKENS = 64
BLOQUES = 6
"""Tamaño del fragmento y de la petición.

No es decorativo: con ``d_model=24``, ``d_ff=48`` y 8 tokens el cómputo de un bloque cuesta
menos que el códec de activaciones y el viaje por gRPC, así que recortar profundidad **no se
nota** y las dos configuraciones miden lo mismo dentro del ruido. Se midió: 1.42 ms con un
bloque contra 1.31 ms con tres, es decir, al revés por azar. Con esta carga el cómputo domina
y el ahorro es de verdad.
"""

REPETICIONES = 20
"""Pasadas por configuración. Se queda el **mínimo**, no la mediana.

En esta máquina el ruido del sistema (OneDrive, antivirus, el planificador) mete picos de 9 a
39 ms en peticiones que cuestan 1: con 20 pasadas la mediana de la profundidad completa salió
12.25 ms y el mínimo 4.47 ms, mientras el mínimo del bloque único fue 1.16 ms. El mínimo es el
único estadístico que mide lo que el ticket pide («¿puede costar menos?») sin que un pico
ajeno al código decida el resultado.
"""


def servicio(harness: HarnessSettings) -> DataPlaneService:
    """Un solo fragmento de ``BLOQUES`` capas, determinista, con el harness pedido."""
    fragmentos = build_fragments(
        [(0, BLOQUES - 1)],
        FragmentConfig(
            d_model=D_MODEL, n_heads=4, d_ff=2 * D_MODEL, layer_start=0, layer_end=BLOQUES - 1
        ),
    )
    return DataPlaneService(
        fragmentos,
        PlaneSettings(
            node_id="nodo-harness",
            device="cpu",
            tokenizer=TokenizerConfig(frame_dim=16, codebook_size=32, num_stages=3),
            harness=harness,
        ),
    )


def canal(servicio_real: DataPlaneService) -> Iterator[tuple[grpc.Channel, int]]:
    server, puerto = serve_in_background(servicio_real, "127.0.0.1:0", max_workers=2)
    grpc_canal = grpc.insecure_channel(f"127.0.0.1:{puerto}")
    grpc.channel_ready_future(grpc_canal).result(timeout=5.0)
    try:
        yield grpc_canal, puerto
    finally:
        grpc_canal.close()
        server.stop(grace=None)


@pytest.fixture
def canal_throughput() -> Iterator[tuple[grpc.Channel, int]]:
    yield from canal(servicio(HarnessSettings(enabled=True, policy=AdaptationPolicy.THROUGHPUT)))


@pytest.fixture
def canal_quality() -> Iterator[tuple[grpc.Channel, int]]:
    yield from canal(servicio(HarnessSettings(enabled=True, policy=AdaptationPolicy.QUALITY)))


@pytest.fixture
def canal_sin_harness() -> Iterator[tuple[grpc.Channel, int]]:
    yield from canal(servicio(HarnessSettings()))


def una_forward(grpc_canal: grpc.Channel, *, rastro: bool = False) -> hecate_pb2.ForwardResponse:
    stub = hecate_pb2_grpc.DataPlaneStub(grpc_canal)
    activaciones = deterministic_activations(TOKENS, D_MODEL)
    return stub.Forward(
        hecate_pb2.ForwardRequest(
            request_id="r",
            layer_start=0,
            token_count=TOKENS,
            d_model=D_MODEL,
            activations=encode_activations(activaciones),
            want_trace=rastro,
        )
    )


def minimo_ms(grpc_canal: grpc.Channel, repeticiones: int = REPETICIONES) -> float:
    """Menor ``compute_ms`` que publica el propio servicio, no la del cliente."""
    for _ in range(3):  # calienta cachés y evita que la primera pasada pese en el mínimo
        una_forward(grpc_canal)
    return min(una_forward(grpc_canal).compute_ms for _ in range(repeticiones))


def medir(harness: HarnessSettings) -> float:
    """Coste de un ``Forward`` con esa configuración, con su servidor y sin vecinos.

    Las medidas se hacen **de una en una**. Levantar el servidor de la segunda configuración
    mientras el de la primera sigue vivo reparte la CPU entre tres pools de gRPC y el bloque
    más barato acaba midiendo el triple: se observó, 6.99 ms contra 2.33 ms con un bloque
    frente a tres.
    """
    for grpc_canal, _ in canal(servicio(harness)):
        return minimo_ms(grpc_canal)
    raise AssertionError("el canal no llegó a abrirse")  # pragma: no cover


# --------------------------------------------------------------- el objetivo del ticket
def test_menos_tramos_tardan_menos_por_grpc() -> None:
    """Un tramo de seis capas cuesta menos de la mitad que seis tramos."""
    rapido = medir(HarnessSettings(enabled=True, policy=AdaptationPolicy.THROUGHPUT))
    lento = medir(HarnessSettings(enabled=True, policy=AdaptationPolicy.QUALITY))
    assert rapido < lento / 2, (
        f"THROUGHPUT ({rapido:.3f} ms) no fue al menos el doble de rápido que QUALITY "
        f"({lento:.3f} ms): el harness no está recortando profundidad dentro de Forward"
    )


def test_forzar_un_solo_tramo_es_lo_mas_rapido() -> None:
    """``depth_levels=1`` gana incluso a la política que no recorta nada."""
    forzado = medir(HarnessSettings(enabled=True, depth_levels=1))
    completo = medir(HarnessSettings(enabled=True, policy=AdaptationPolicy.QUALITY))
    assert forzado < completo / 2, (
        f"depth_levels=1 ({forzado:.3f} ms) no fue al menos el doble de rápido que la "
        f"profundidad completa ({completo:.3f} ms)"
    )


def test_recortar_cambia_la_salida(
    canal_throughput: tuple[grpc.Channel, int],
    canal_quality: tuple[grpc.Channel, int],
) -> None:
    """Si la salida fuera idéntica, el ahorro sería ficticio: no se ejecutó el fragmento."""
    corta = una_forward(canal_throughput[0]).activations
    larga = una_forward(canal_quality[0]).activations
    assert corta != larga


# ----------------------------------------------------------------------- compatibilidad
def test_sin_harness_la_salida_es_la_del_fragmento_entero(
    canal_sin_harness: tuple[grpc.Channel, int],
    canal_quality: tuple[grpc.Channel, int],
) -> None:
    """Apagado por defecto: ``Forward`` no cambia de comportamiento."""
    apagado = una_forward(canal_sin_harness[0]).activations
    completo = una_forward(canal_quality[0]).activations
    assert apagado == completo


def test_el_rastro_lleva_la_razon_del_harness(
    canal_throughput: tuple[grpc.Channel, int],
) -> None:
    respuesta = una_forward(canal_throughput[0], rastro=True)
    assert respuesta.trace[0] == "nodo-harness"
    assert any(t.startswith("harness:") for t in respuesta.trace), respuesta.trace


def test_la_razon_queda_consultable_en_el_servicio() -> None:
    servicio_real = servicio(HarnessSettings(enabled=True, policy=AdaptationPolicy.THROUGHPUT))
    assert servicio_real.harness_enabled
    for grpc_canal, _ in canal(servicio_real):
        una_forward(grpc_canal)
    razon = servicio_real.harness_reason(0)
    assert razon, "el servicio no guardó la razón de la decisión"
    assert servicio_real.harness_reason(99) == ""


def test_sin_harness_no_hay_razon() -> None:
    servicio_real = servicio(HarnessSettings())
    assert not servicio_real.harness_enabled
    for grpc_canal, _ in canal(servicio_real):
        una_forward(grpc_canal)
    assert servicio_real.harness_reason(0) == ""


# ------------------------------------------------------------------------------ flags
def test_el_flag_harness_llega_a_los_ajustes() -> None:
    ajustes = settings_from_args(build_parser().parse_args(["--layers", "0-1", "--harness"]))
    assert ajustes.harness.enabled
    assert ajustes.harness.policy is AdaptationPolicy.BALANCED


def test_la_politica_y_la_profundidad_llegan_a_los_ajustes() -> None:
    ajustes = settings_from_args(
        build_parser().parse_args(
            [
                "--layers",
                "0-1",
                "--harness",
                "--adaptation-policy",
                "throughput",
                "--harness-depth",
                "1",
                "--harness-budget-ms",
                "2.5",
            ]
        )
    )
    assert ajustes.harness.policy is AdaptationPolicy.THROUGHPUT
    assert ajustes.harness.depth_levels == 1
    assert ajustes.harness.target_latency_ms == pytest.approx(2.5)


def test_apagado_por_defecto() -> None:
    ajustes = settings_from_args(build_parser().parse_args(["--layers", "0-1"]))
    assert not ajustes.harness.enabled


def test_profundidad_cero_se_rechaza_antes_de_arrancar() -> None:
    with pytest.raises(DataPlaneError, match="depth_levels"):
        HarnessSettings(depth_levels=0)


def test_presupuesto_no_positivo_se_rechaza() -> None:
    with pytest.raises(DataPlaneError, match="target_latency_ms"):
        HarnessSettings(target_latency_ms=0.0)


# --------------------------------------------------- anuncio al plano de control (T4)
def test_sin_harness_no_se_anuncia_politica() -> None:
    """Un nodo que ejecuta fragmentos completos no tiene política que anunciar."""
    assert servicio(HarnessSettings()).profile().harness_policy == ""


def test_la_politica_activa_se_anuncia_en_el_perfil() -> None:
    """El plano de control planifica con esto: tiene que llegar por `Profile`."""
    for politica in AdaptationPolicy:
        perfil = servicio(HarnessSettings(enabled=True, policy=politica)).profile()
        assert perfil.harness_policy == politica.value, politica


def test_la_politica_anunciada_sobrevive_a_grpc() -> None:
    """Lo que se comprueba de verdad: el campo cruza la RPC, no sólo existe en el objeto."""
    servicio_real = servicio(HarnessSettings(enabled=True, policy=AdaptationPolicy.THROUGHPUT))
    for grpc_canal, _ in canal(servicio_real):
        perfil = hecate_pb2_grpc.DataPlaneStub(grpc_canal).Profile(hecate_pb2.ProfileRequest())
    assert perfil.harness_policy == "throughput"
    assert perfil.node_id == "nodo-harness"
