"""Componente de **calibración** del juez multi-componente (R84, ADR 0113).

# Qué mide

Si la confianza que la célula declara coincide con su acierto real. Una célula que dice «estoy
seguro»
y acierta el 50 % está **mal calibrada** aunque acierte mucho: el tejido no puede ponderar su voto
si
la confianza miente.

La cifra es el **ECE** (*Expected Calibration Error*), agrupado por tramos de confianza:

```
ECE = Σ_b (n_b / n) · |acierto_medio_b − confianza_media_b|
```

Un ECE de `0` es calibración perfecta; `1` es lo contrario en todo. La nota del componente es
`1 − ECE`, que la deja en la misma escala que las otras dos.

# Por qué el ECE y no la precisión

La precisión dice «cuánto acierta»; el ECE dice «cuánto sabe cuánto acierta». La primera ya la mide
el
componente de corrección. Repetirla con otro nombre no añadiría nada, y el ADR 0113 exige tres
componentes que midan **cosas distintas**.

# Cuando no hay confianza declarada

Si la célula no declara confianza, el componente devuelve `None` y el combinador reparte su peso
entre los otros dos. Devolver `1,0` supondría dar por bien calibrada una célula que no se ha
pronunciado, y `0,0` castigarla por lo mismo.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

#: Tramos del ECE. Diez es el estándar de la literatura (Guo et al., 2017, arXiv:1706.04599) y con
#: 50 tareas da cinco por tramo, que es el mínimo para que la media de un tramo signifique algo.
TRAMOS: Final[int] = 10


@dataclass(frozen=True, slots=True)
class ResultadoCalibracion:
    """Calibración de una tanda de respuestas.

    Attributes:
        nota: `1 − ECE`, en `[0, 1]`.
        ece: el error de calibración, en `[0, 1]`.
        n: cuántas respuestas entraron.
        detalle: qué tramos dominaron el error.
    """

    nota: float
    ece: float
    n: int
    detalle: str


def ece(confianzas: list[float], aciertos: list[bool]) -> float:
    """Error de calibración esperado, agrupado en [`TRAMOS`] tramos.

    Args:
        confianzas: la confianza declarada de cada respuesta, en `[0, 1]`.
        aciertos: si cada respuesta fue correcta.

    Returns:
        El ECE en `[0, 1]`. `0.0` si no hay muestras: sin datos no hay error medible, y ese cero no
        debe leerse como calibración perfecta —el llamante comprueba `n`—.
    """
    if not confianzas or len(confianzas) != len(aciertos):
        return 0.0
    total = len(confianzas)
    error = 0.0
    for tramo in range(TRAMOS):
        bajo = tramo / TRAMOS
        alto = (tramo + 1) / TRAMOS
        # El último tramo incluye el 1,0, que si no quedaría fuera por el `<`.
        en_tramo = [
            (c, a)
            for c, a in zip(confianzas, aciertos, strict=True)
            if (bajo <= c < alto) or (tramo == TRAMOS - 1 and c == 1.0)
        ]
        if not en_tramo:
            continue
        confianza_media = sum(c for c, _ in en_tramo) / len(en_tramo)
        acierto_medio = sum(1.0 for _, a in en_tramo if a) / len(en_tramo)
        error += (len(en_tramo) / total) * abs(acierto_medio - confianza_media)
    return error


def puntuar(confianzas: list[float], aciertos: list[bool]) -> ResultadoCalibracion:
    """Puntúa la calibración de una tanda, con el detalle de los tramos que más fallan.

    Args:
        confianzas: confianza declarada por respuesta.
        aciertos: corrección de cada respuesta.

    Returns:
        La nota `1 − ECE` y el detalle.
    """
    if not confianzas or len(confianzas) != len(aciertos):
        return ResultadoCalibracion(
            0.0, 0.0, 0, "sin confianza declarada; el peso pasa a los otros dos componentes"
        )
    error = ece(confianzas, aciertos)
    # El tramo que más contribuye al error: es lo que un operador necesita para arreglarlo.
    peor_tramo = 0
    peor_valor = 0.0
    for tramo in range(TRAMOS):
        bajo = tramo / TRAMOS
        alto = (tramo + 1) / TRAMOS
        en_tramo = [
            (c, a)
            for c, a in zip(confianzas, aciertos, strict=True)
            if (bajo <= c < alto) or (tramo == TRAMOS - 1 and c == 1.0)
        ]
        if not en_tramo:
            continue
        confianza_media = sum(c for c, _ in en_tramo) / len(en_tramo)
        acierto_medio = sum(1.0 for _, a in en_tramo if a) / len(en_tramo)
        aportacion = (len(en_tramo) / len(confianzas)) * abs(acierto_medio - confianza_media)
        if aportacion > peor_valor:
            peor_valor = aportacion
            peor_tramo = tramo
    detalle = (
        f"ECE {error:.4f} sobre {len(confianzas)} muestra(s); "
        f"el tramo [{peor_tramo / TRAMOS:.1f}, {(peor_tramo + 1) / TRAMOS:.1f}) aporta "
        f"{peor_valor:.4f}"
    )
    return ResultadoCalibracion(max(0.0, 1.0 - error), error, len(confianzas), detalle)
