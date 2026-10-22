"""Catálogo de variantes de modelo y perfil de capacidad del nodo.

Este paquete es la mitad de **datos** de la asignación de modelos. El plano de control
(Rust) decide qué variante corresponde; el plano de datos necesita poder:

1. **Leer el mismo catálogo** que el plano de control, para que la decisión sea auditable
   desde los dos lados y no una caja negra.
2. **Repetir la selección** con los mismos criterios y comprobar que coincide
   (:meth:`~hecate.model_zoo.selector.DeviceAwareModelZoo.select_for_node`). Si Rust y
   Python discrepan, hay un fallo de contrato y se ve en los tests, no en producción.
3. **Cargar la variante elegida** con su cuantización aplicada
   (:meth:`~hecate.model_zoo.selector.DeviceAwareModelZoo.load_variant`).

El formato JSON del catálogo es idéntico al que consume `mesh_scheduler::ModelZoo`:
`quantization` es `fp16`/`int8`/`int4`/`ternary` y las claves están en `snake_case`.
"""

from __future__ import annotations

from hecate.model_zoo.catalog import (
    ModelVariant,
    ModelZoo,
    Quantization,
    ReferenceDevice,
)
from hecate.model_zoo.errors import ModelZooError
from hecate.model_zoo.layers import VariantTransformer, build_variant_module
from hecate.model_zoo.profiles import (
    FieldSource,
    NodeCapabilityProfile,
    StorageKind,
)
from hecate.model_zoo.quantization import (
    quantize_int4,
    quantize_int8,
    quantize_ternary,
    unpack_int4,
    unpack_ternary,
)
from hecate.model_zoo.selector import (
    DeviceAwareModelZoo,
    Objective,
    Rejection,
    Selection,
    SelectionError,
)

__all__ = [
    "DeviceAwareModelZoo",
    "FieldSource",
    "ModelVariant",
    "ModelZoo",
    "ModelZooError",
    "NodeCapabilityProfile",
    "Objective",
    "Quantization",
    "ReferenceDevice",
    "Rejection",
    "Selection",
    "SelectionError",
    "StorageKind",
    "VariantTransformer",
    "build_variant_module",
    "quantize_int4",
    "quantize_int8",
    "quantize_ternary",
    "unpack_int4",
    "unpack_ternary",
]
