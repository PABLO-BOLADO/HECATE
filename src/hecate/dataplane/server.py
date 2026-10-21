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
    PlaneSettings,
    build_fragments,
)
from hecate.mesh.v1 import dataplane_pb2_grpc
from hecate.ncm_tokenizer.tokenizer_wrapper import TokenizerConfig
from hecate.ncm_transformer.layer_fragment import FragmentConfig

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
) -> tuple[grpc.Server, int]:
    """Crea y arranca un servidor gRPC.

    Args:
        service: Implementación del servicio.
        listen: ``host:puerto`` (``:0`` = puerto efímero).
        max_workers: Tamaño del pool de hilos.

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
    dataplane_pb2_grpc.add_DataPlaneServicer_to_server(  # type: ignore[no-untyped-call]
        service, server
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
) -> None:
    """Sirve hasta que llegue SIGINT/SIGTERM."""
    server, port = build_server(service, listen, max_workers=max_workers)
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
) -> tuple[grpc.Server, int]:
    """Arranca el servidor sin bloquear (tests y benchmarks).

    Returns:
        ``(servidor, puerto_efectivo)``; el llamante debe invocar ``server.stop(None)``.
    """
    server, port = build_server(service, listen, max_workers=max_workers)
    server.start()
    return server, port


def main(argv: Sequence[str] | None = None) -> int:
    """Punto de entrada de ``python -m hecate.dataplane``."""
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
    arguments = parser.parse_args(argv)

    try:
        layers = parse_layers(arguments.layers)
        template = FragmentConfig(
            d_model=arguments.d_model,
            n_heads=arguments.n_heads,
            d_ff=arguments.d_ff,
            seed=arguments.seed,
        )
        fragments = build_fragments(layers, template, device=arguments.device)
        settings = PlaneSettings(
            node_id=arguments.node_id,
            model=arguments.model,
            device=arguments.device,
            tokenizer=TokenizerConfig(
                frame_dim=arguments.frame_dim,
                codebook_size=arguments.codebook_size,
                num_stages=arguments.num_stages,
                seed=arguments.seed,
            ),
        )
        service = DataPlaneService(fragments, settings)
    except (ValueError, DataPlaneError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    serve(service, arguments.listen, max_workers=arguments.max_workers)
    return 0


if __name__ == "__main__":  # pragma: no cover - entrada de proceso
    raise SystemExit(main())
