"""Crecimiento del enjambre: profundidad y composición.

El crecimiento de este paquete **no reentrena el modelo base**. Dos formas de crecer sin
olvidar:

* [:mod:`hecate.growth.depth`] apila una capa congelando lo anterior.
* [:mod:`hecate.growth.compose`] suma las salidas de varios especialistas con peso por desempeño.

La tercera forma —fusionar adaptadores en los pesos— vive en :mod:`hecate.telomerase.merge`,
porque su problema es otro: allí lo que se combina son actualizaciones, no módulos.
"""

from __future__ import annotations

from hecate.growth.compose import (
    DEFAULT_FLOOR,
    ComposedModel,
    ComposeReport,
    compose,
    performance_weights,
)
from hecate.growth.depth import (
    MAX_FORGETTING,
    MIN_NEW_GAIN,
    GrowDepthReport,
    GrownModel,
    grow_depth,
)

__all__ = [
    "DEFAULT_FLOOR",
    "MAX_FORGETTING",
    "MIN_NEW_GAIN",
    "ComposeReport",
    "ComposedModel",
    "GrowDepthReport",
    "GrownModel",
    "compose",
    "grow_depth",
    "performance_weights",
]
