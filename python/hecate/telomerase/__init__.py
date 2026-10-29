"""Telomerasa: integración de las IAs locales en el enjambre (Pilar C).

El nombre viene de la biología: la telomerasa es la enzima que permite a una célula
renovar su material genético sin perder información. Aquí hace lo mismo con el
conocimiento: permite que una IA local ceda lo aprendido al enjambre **sin centralizar
sus datos**.

El flujo completo:

```text
nodo autónomo                    fusionador                     enjambre
     │                               │                             │
  fit_local(datos locales)           │                             │
     │                               │                             │
  extract_local_payload() ─────────► │                             │
     │       bytes                   │  merge_payloads([...])      │
     │                               │  (FedAvg por muestras)      │
     │                               │ ────────────────────────────►│
     │                               │        apply_to_swarm()      │
```

Cada pieza es independiente y se puede usar por separado:

* :class:`~hecate.telomerase.adapter.TelomeraseAdapter` — el adaptador LoRA entrenable.
* :func:`~hecate.telomerase.federated.merge_payloads` — la fusión federada.
* :class:`~hecate.telomerase.service.TelomeraseService` — el extremo gRPC.
"""

from __future__ import annotations

from hecate.telomerase.adapter import (
    ADAPTER_FORMAT_VERSION,
    DEFAULT_ALPHA,
    DEFAULT_RANK,
    DEFAULT_TARGETS,
    ApplyReport,
    LoraConfig,
    LoraLinear,
    TelomeraseAdapter,
)
from hecate.telomerase.codec import (
    ELEMENT_BYTES,
    MAX_ADAPTER_ELEMENTS,
    TelomeraseError,
    bytes_to_payload,
    decode_tensor,
    encode_tensor,
    payload_to_bytes,
    tensor_names,
    validate_payload,
)
from hecate.telomerase.federated import (
    MERGED_ADAPTER_ID,
    MERGED_NODE_ID,
    federated_average,
    merge_messages,
    merge_payloads,
)
from hecate.telomerase.growth import (
    DEFAULT_NASH_FLOOR,
    DepthGrowthReport,
    GrowingSubstrate,
    MixtureOfExperts,
    NashWeights,
    merge_with_nash,
    nash_weights,
)
from hecate.telomerase.service import TelomeraseService, merge_client_payloads
from hecate.telomerase.tap_adapter import (
    TAP_DEFAULT_THRESHOLD,
    TapPair,
    TapTrainReport,
    build_samples,
    default_fragment,
    encode_pair,
    extract_training_pairs,
    preferred_pairs,
    read_tap,
    text_pairs,
    train_from_tap,
)

__all__ = [
    "ADAPTER_FORMAT_VERSION",
    "DEFAULT_ALPHA",
    "DEFAULT_NASH_FLOOR",
    "DEFAULT_RANK",
    "DEFAULT_TARGETS",
    "ELEMENT_BYTES",
    "MAX_ADAPTER_ELEMENTS",
    "MERGED_ADAPTER_ID",
    "MERGED_NODE_ID",
    "TAP_DEFAULT_THRESHOLD",
    "ApplyReport",
    "DepthGrowthReport",
    "GrowingSubstrate",
    "LoraConfig",
    "LoraLinear",
    "MixtureOfExperts",
    "NashWeights",
    "TapPair",
    "TapTrainReport",
    "TelomeraseAdapter",
    "TelomeraseError",
    "TelomeraseService",
    "build_samples",
    "bytes_to_payload",
    "decode_tensor",
    "default_fragment",
    "encode_pair",
    "encode_tensor",
    "extract_training_pairs",
    "federated_average",
    "merge_client_payloads",
    "merge_messages",
    "merge_payloads",
    "merge_with_nash",
    "nash_weights",
    "payload_to_bytes",
    "preferred_pairs",
    "read_tap",
    "tensor_names",
    "text_pairs",
    "train_from_tap",
    "validate_payload",
]
