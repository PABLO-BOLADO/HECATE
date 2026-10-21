"""HECATE · plano de datos de la NCM distribuida (Python + PyTorch).

HECATE es un clúster doméstico que reparte un modelo NCM (Neural Codebook Model) en
fragmentos de capas y los ejecuta en pipeline sobre varios equipos.

La arquitectura es **híbrida** y este paquete solo cubre la mitad de datos:

===========================  ==========================================  ============
Plano                        Tecnología                                  Dónde
===========================  ==========================================  ============
Control (red, plan, rutas)   Rust + Tokio + tonic (gRPC)                 ``crates/``
Datos (tensores)             Python + PyTorch + gRPC                     ``src/hecate``
Contrato entre ambos         Protobuf (``proto/hecate/mesh/v1``)         ambos
===========================  ==========================================  ============

* :mod:`hecate.ncm_transformer` — fragmentos ejecutables del transformer NCM.
* :mod:`hecate.ncm_tokenizer` — tokenizador VQ-VAE residual.
* :mod:`hecate.dataplane` — servicio gRPC que el worker en Rust invoca.
* :mod:`hecate.mesh.v1` — stubs generados del `.proto` compartido.

El plano de control **no** está aquí: cualquier cosa que abra sockets de pipeline, planifique
capas, enrute o haga failover vive en Rust. Si encuentras lógica de clúster en Python, es un
error de diseño.
"""

from __future__ import annotations

from hecate.ncm_tokenizer.tokenizer_wrapper import (
    NcmTokenizer,
    TokenizerConfig,
    VectorQuantizer,
)
from hecate.ncm_transformer.layer_fragment import (
    FragmentConfig,
    NcmLayerFragment,
)

__version__ = "0.2.0"
"""Versión del plano de datos (alineada con el workspace de Rust)."""

__all__ = [
    "FragmentConfig",
    "NcmLayerFragment",
    "NcmTokenizer",
    "TokenizerConfig",
    "VectorQuantizer",
    "__version__",
]
