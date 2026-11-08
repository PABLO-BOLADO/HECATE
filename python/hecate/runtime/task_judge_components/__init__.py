"""Los tres componentes del juez multi-componente de R84 ([ADR 0113]).

El combinador vive un nivel arriba, en `hecate.runtime.task_judge`, porque es la pieza que se
importa desde fuera y tenerlo dentro del paquete de componentes obligaria a escribir
`task_judge.combinador.TaskJudge` en cada llamante.

| componente | módulo | peso | qué responde |
| --- | --- | --- | --- |
| corrección | [`correccion`] | 0,40 | ¿el resultado es el correcto? |
| razonamiento | [`razonamiento`] | 0,40 | ¿el proceso lleva al resultado? |
| calibración | [`calibracion`] | 0,20 | ¿la confianza declarada coincide con el acierto? |

Los pesos se declaran **aquí**, en el ADR y en el combinador, y no se ajustan después de ver el
resultado. Es la lección del denominador: el criterio se declara antes de medir.
"""

from __future__ import annotations

from .calibracion import ResultadoCalibracion, ece
from .calibracion import puntuar as puntuar_calibracion
from .correccion import (
    VIA_CONTENCION,
    VIA_COSENO,
    VIA_EXACTA,
    VIA_SIN_REFERENCIA,
    ResultadoCorreccion,
    es_verificable,
    normalizar,
    numeros_de,
)
from .correccion import (
    puntuar as puntuar_correccion,
)
from .razonamiento import ResultadoRazonamiento
from .razonamiento import puntuar as puntuar_razonamiento

__all__ = [
    "VIA_CONTENCION",
    "VIA_COSENO",
    "VIA_EXACTA",
    "VIA_SIN_REFERENCIA",
    "ResultadoCalibracion",
    "ResultadoCorreccion",
    "ResultadoRazonamiento",
    "ece",
    "es_verificable",
    "normalizar",
    "numeros_de",
    "puntuar_calibracion",
    "puntuar_correccion",
    "puntuar_razonamiento",
]
