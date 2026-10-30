"""Servidor gRPC del plano de datos.

Uso como módulo::

    python -m hecate.dataplane --node-id nodo-a --listen 127.0.0.1:50051 \\
        --layers 0-5 --d-model 24 --model ncm-dev

El worker en Rust se conecta a ``--listen`` y lo invoca con ``Forward`` una vez por
salto. El servidor no conoce el clúster: solo sabe qué fragmentos ejecuta.
"""

from __future__ import annotations

import argparse
import signal
import sys
import threading
from collections.abc import Sequence
from concurrent import futures

import grpc

from hecate.dataplane.service import (
    DataPlaneError,
    DataPlaneService,
    HardwareProfile,
    HarnessSettings,
    PlaneSettings,
    build_fragments,
)
from hecate.mesh.v1 import hecate_pb2_grpc
from hecate.ncm_tokenizer.tokenizer_wrapper import TokenizerConfig
from hecate.ncm_transformer.harness import AdaptationPolicy
from hecate.ncm_transformer.layer_fragment import FragmentConfig
from hecate.telomerase.adapter import LoraConfig, TelomeraseAdapter
from hecate.telomerase.service import TelomeraseService

MAX_WORKERS = 8
"""Hilos del pool gRPC. Cada ``Forward`` es CPU-bound y libera el GIL en PyTorch."""


def parse_layers(raw: str) -> list[tuple[int, int]]:
    """Convierte ``"0-5,6-11,12"`` en ``[(0, 5), (6, 11), (12, 12)]``.

    Raises:
        ValueError: Si algún rango no tiene el formato esperado.
    """
    layers: list[tuple[int, int]] = []
    for raw_chunk in raw.split(","):
        chunk = raw_chunk.strip()
        if not chunk:
            continue
        first, _, last = chunk.partition("-")
        start = int(first.strip())
        end = int(last.strip()) if last.strip() else start
        if start > end:
            raise ValueError(f"rango de capas inválido: {chunk}")
        layers.append((start, end))
    if not layers:
        raise ValueError("no se indicó ningún rango de capas")
    return layers


def build_server(
    service: DataPlaneService,
    listen: str,
    *,
    max_workers: int = MAX_WORKERS,
    telomerase: TelomeraseService | None = None,
) -> tuple[grpc.Server, int]:
    """Crea y arranca un servidor gRPC.

    Args:
        service: Implementación del servicio del plano de datos.
        listen: ``host:puerto`` (``:0`` = puerto efímero).
        max_workers: Tamaño del pool de hilos.
        telomerase: Servicio de telomerasa a registrar en el mismo puerto. Un nodo con
            IA local expone los dos servicios juntos: no tiene sentido abrir otro
            puerto para algo que solo se usa cada ``merge_interval``.

    Returns:
        ``(servidor, puerto_efectivo)``.
    """
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=max_workers),
        options=[
            # 32 MiB de mensaje de entrada: el mismo techo que el worker en Rust.
            ("grpc.max_receive_message_length", 32 * 1024 * 1024),
            ("grpc.max_send_message_length", 32 * 1024 * 1024),
            # Keepalive agresivo: el pipeline es local, no queremos conexiones ociosas
            # cerrándose entre ráfagas de peticiones.
            ("grpc.keepalive_time_ms", 10_000),
            ("grpc.keepalive_timeout_ms", 5_000),
            ("grpc.keepalive_permit_without_calls", 1),
        ],
    )
    # Código generado por ``grpc_tools.protoc`` sin anotaciones: no se puede tipar.
    hecate_pb2_grpc.add_DataPlaneServicer_to_server(  # type: ignore[no-untyped-call]
        service, server
    )
    if telomerase is not None:
        hecate_pb2_grpc.add_TelomeraseServicer_to_server(  # type: ignore[no-untyped-call]
            telomerase, server
        )
    port = server.add_insecure_port(listen)
    if port == 0:
        raise DataPlaneError(f"no se pudo reservar {listen}")
    return server, port


def serve(
    service: DataPlaneService,
    listen: str,
    *,
    max_workers: int = MAX_WORKERS,
    telomerase: TelomeraseService | None = None,
) -> None:
    """Sirve hasta que llegue SIGINT/SIGTERM."""
    server, port = build_server(service, listen, max_workers=max_workers, telomerase=telomerase)
    server.start()
    description = service.describe()
    print(
        f"dataplane {description['node_id']} escuchando en {listen} (puerto {port}) "
        f"capas={description['layers']} d_model={description['d_model']} "
        f"device={description['device']}",
        flush=True,
    )
    stop = threading.Event()

    def _handle(_signum: int, _frame: object) -> None:
        stop.set()

    signal.signal(signal.SIGINT, _handle)
    signal.signal(signal.SIGTERM, _handle)
    stop.wait()
    server.stop(grace=1.0).wait()
    print("dataplane detenido", flush=True)


def serve_in_background(
    service: DataPlaneService,
    listen: str = "127.0.0.1:0",
    *,
    max_workers: int = MAX_WORKERS,
    telomerase: TelomeraseService | None = None,
) -> tuple[grpc.Server, int]:
    """Arranca el servidor sin bloquear (tests y benchmarks).

    Returns:
        ``(servidor, puerto_efectivo)``; el llamante debe invocar ``server.stop(None)``.
    """
    server, port = build_server(service, listen, max_workers=max_workers, telomerase=telomerase)
    server.start()
    return server, port


def settings_from_args(arguments: argparse.Namespace) -> PlaneSettings:
    """Construye los ajustes del plano de datos a partir de la CLI.

    El perfil de hardware **no** es decorativo: es la entrada de ``plan_swarm`` y de
    ``growth_decision``. Hasta la corrección de R4 (auditoría del 2026-10-27) esta función
    no existía y ``PlaneSettings`` se construía sin ``hardware=``, así que **todo nodo real
    anunciaba** ``vram_gb=0.0`` y ``has_telomerase=False`` por mucho que se le pasara
    ``--vram-gb``. Consecuencia: ``NodeProfile::has_local_intelligence`` era siempre falso y
    ``GrowthAction::AddExpert`` no podía dispararse nunca desde un nodo vivo.

    Args:
        arguments: Namespace de ``argparse`` con los campos de ``main``.

    Returns:
        Los ajustes, con el perfil de hardware y el identificador de experto ya rellenos.
    """
    hardware = HardwareProfile(
        vram_gb=arguments.vram_gb,
        ram_gb=arguments.ram_gb,
        npu_tops=arguments.npu_tops,
        latency_ms=arguments.latency_ms,
        has_telomerase=bool(arguments.telomerase),
        local_models=list(arguments.local_model),
    )
    # Un nodo que declara modelos propios y no expone telomerasa no puede cederlos: el
    # planificador exige las dos cosas para tratarlo como experto (``has_local_intelligence``
    # es ``has_telomerase && !local_models.is_empty()``). Se falla al arrancar en vez de
    # anunciar un perfil que el plano de control ignorará en silencio.
    if hardware.local_models and not hardware.has_telomerase:
        raise DataPlaneError(
            "--local-model exige --telomerase: sin telomerasa el nodo no puede ceder carga "
            "neuronal y el planificador ignorará sus modelos locales"
        )
    return PlaneSettings(
        node_id=arguments.node_id,
        model=arguments.model,
        device=arguments.device,
        tokenizer=TokenizerConfig(
            frame_dim=arguments.frame_dim,
            codebook_size=arguments.codebook_size,
            num_stages=arguments.num_stages,
            seed=arguments.seed,
        ),
        hardware=hardware,
        harness=HarnessSettings(
            enabled=bool(arguments.harness),
            policy=AdaptationPolicy.parse(arguments.adaptation_policy),
            target_latency_ms=arguments.harness_budget_ms,
            depth_levels=arguments.harness_depth,
        ),
    )


def build_parser() -> argparse.ArgumentParser:
    """Construye el analizador de la CLI.

    Se separa de :func:`main` para que los tests puedan parsear argumentos reales sin
    arrancar un servidor. Sin esto, verificar que ``--vram-gb`` llega al perfil exigiría
    levantar el proceso entero y matarlo, que es más frágil y más lento.
    """
    parser = argparse.ArgumentParser(
        prog="hecate-dataplane",
        description="Plano de datos gRPC de HECATE (tokenizador VQ-VAE + fragmentos NCM).",
    )
    parser.add_argument("--node-id", default="dataplane")
    parser.add_argument("--listen", default="127.0.0.1:50051")
    parser.add_argument("--layers", required=True, help="rangos, p. ej. 0-5,6-11")
    parser.add_argument("--model", default="ncm-dev")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--d-model", type=int, default=24)
    parser.add_argument("--n-heads", type=int, default=4)
    parser.add_argument("--d-ff", type=int, default=48)
    parser.add_argument("--seed", type=int, default=1103)
    parser.add_argument("--frame-dim", type=int, default=16)
    parser.add_argument("--codebook-size", type=int, default=32)
    parser.add_argument("--num-stages", type=int, default=3)
    parser.add_argument("--max-workers", type=int, default=MAX_WORKERS)
    parser.add_argument(
        "--telomerase",
        action="store_true",
        help="expone el servicio Telomerase para ceder carga neuronal al enjambre",
    )
    parser.add_argument("--adapter-rank", type=int, default=4)
    parser.add_argument(
        "--harness",
        action="store_true",
        help="adapta el fragmento al hardware dentro de Forward (profundidad, precision)",
    )
    parser.add_argument(
        "--adaptation-policy",
        default="balanced",
        choices=["throughput", "quality", "balanced"],
        help="qué prioriza --harness cuando hay que recortar",
    )
    parser.add_argument(
        "--harness-budget-ms",
        type=float,
        default=None,
        help="presupuesto de latencia por salto para --harness (sin calibrar, se ignora)",
    )
    parser.add_argument(
        "--harness-depth",
        type=int,
        default=None,
        help="tramos a ejecutar con --harness, forzado (por defecto lo decide la política)",
    )
    parser.add_argument("--vram-gb", type=float, default=0.0)
    parser.add_argument("--ram-gb", type=float, default=16.0)
    parser.add_argument("--npu-tops", type=float, default=0.0)
    parser.add_argument("--latency-ms", type=float, default=1.0)
    parser.add_argument(
        "--local-model",
        action="append",
        default=[],
        help="modelo local propio del nodo (repetible)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Punto de entrada de ``python -m hecate.dataplane``."""
    arguments = build_parser().parse_args(argv)

    try:
        layers = parse_layers(arguments.layers)
        template = FragmentConfig(
            d_model=arguments.d_model,
            n_heads=arguments.n_heads,
            d_ff=arguments.d_ff,
            seed=arguments.seed,
        )
        fragments = build_fragments(layers, template, device=arguments.device)
        settings = settings_from_args(arguments)
        service = DataPlaneService(fragments, settings)
        telomerase = None
        if arguments.telomerase:
            adapter = TelomeraseAdapter(
                next(iter(service.fragments.values())),
                LoraConfig(rank=arguments.adapter_rank),
                base_model=arguments.model,
            )
            telomerase = TelomeraseService(adapter)
    except (ValueError, DataPlaneError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    serve(
        service,
        arguments.listen,
        max_workers=arguments.max_workers,
        telomerase=telomerase,
    )
    return 0


if __name__ == "__main__":  # pragma: no cover - entrada de proceso
    raise SystemExit(main())
