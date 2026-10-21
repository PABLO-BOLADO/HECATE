"""HECATE · clúster doméstico de NCM distribuida.

HECATE reparte un modelo NCM (Neural Codebook Model) en fragmentos de capas y los
ejecuta en varios equipos de la LAN en *pipeline*. El paquete expone las cinco piezas
que se pueden usar por separado:

* :mod:`hecate.scheduler` — reparto ponderado de capas y mapa de redundancia.
* :mod:`hecate.router` — enrutamiento por coste y failover por réplica.
* :mod:`hecate.ncm_transformer` — fragmento transformer ejecutable.
* :mod:`hecate.ncm_tokenizer` — tokenizador VQ-VAE residual.
* :mod:`hecate.worker` — demonio de nodo (TCP).
* :mod:`hecate.orchestrator` — coordinación del clúster.
* :mod:`hecate.discovery` — anuncio y descubrimiento mDNS.

La verificación es 100 % local (``scripts/verify.sh``): el proyecto no depende de
GitHub Actions ni de ningún CI en la nube.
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
    decode_activations,
    encode_activations,
)
from hecate.router.cost_aware_router import (
    NodeState,
    NoRouteAvailable,
    Route,
    RouteWeights,
    RoutingFailure,
    RoutingRequest,
    failover,
    score_route,
)
from hecate.scheduler.weighted_sharding import (
    NodeCapacity,
    ShardingPlan,
    assign_layers,
    capacity_score,
    rebalance,
)

__version__ = "0.1.0"
"""Versión de HECATE (sincronizada con ``pyproject.toml``)."""

__all__ = [
    "FragmentConfig",
    "NcmLayerFragment",
    "NcmTokenizer",
    "NoRouteAvailable",
    "NodeCapacity",
    "NodeState",
    "Route",
    "RouteWeights",
    "RoutingFailure",
    "RoutingRequest",
    "ShardingPlan",
    "TokenizerConfig",
    "VectorQuantizer",
    "__version__",
    "assign_layers",
    "capacity_score",
    "decode_activations",
    "encode_activations",
    "failover",
    "rebalance",
    "score_route",
]
