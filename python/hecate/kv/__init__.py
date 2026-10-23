"""Caché KV comprimida.

Este paquete sólo contiene el empaquetado por bits. La cuantización base vive en
`mesh-worker-net::kv_cache` (Rust) porque es el nodo quien la aplica al servir; aquí se añade el
paso que reduce más: guardar cada bloque con el ancho de bits que necesita.
"""

from __future__ import annotations

from hecate.kv.cachegen import (
    DEFAULT_BITS,
    DEFAULT_BLOCK,
    CompressionError,
    PackedBlock,
    PackedKv,
    compress,
    decompress,
    reconstruction_error,
)

__all__ = [
    "DEFAULT_BITS",
    "DEFAULT_BLOCK",
    "CompressionError",
    "PackedBlock",
    "PackedKv",
    "compress",
    "decompress",
    "reconstruction_error",
]
