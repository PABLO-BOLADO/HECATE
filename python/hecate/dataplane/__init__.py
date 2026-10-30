"""Plano de datos gRPC: sirve fragmentos NCM a los workers del plano de control.

Este paquete es la **frontera** entre Rust y Python:

* El worker en Rust (Tokio) abre una llamada ``Forward`` por salto del pipeline.
* El servidor de aquí (Python + PyTorch) ejecuta el fragmento y devuelve activaciones.

Todo el estado de tensores vive de este lado; el worker solo mueve bytes. El contrato
está en ``proto/hecate/mesh/v1/dataplane.proto`` y los stubs generados en
:mod:`hecate.mesh.v1`.
"""

from __future__ import annotations

from hecate.dataplane.server import serve, serve_in_background
from hecate.dataplane.service import DataPlaneService, HarnessSettings, PlaneSettings

__all__ = ["DataPlaneService", "HarnessSettings", "PlaneSettings", "serve", "serve_in_background"]
