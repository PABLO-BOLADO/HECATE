"""Handler of a segmentation model (SAM): an image in, a mask and a sentence about it out.

``preparar`` asks for the object under one point of the image; without a point in the text it
asks for the centre. ``traducir`` takes the mask the model returns —rows of 0 and 1— and says in
words what it covers, because the tissue composes text: the area as a fraction of the image and
the bounding box. The mask itself travels beside the text as run-length pairs.
"""

from __future__ import annotations

import re

from hecate.handlers.base import Entrada, HandlerError, Salida, TipoDeEntrada, TipoDeSalida

_PUNTO = re.compile(r"(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)")


def _punto_del_texto(texto: str | None) -> tuple[float, float]:
    """The point `x,y` the text names, as fractions of the image; the centre when it names none."""
    if texto:
        hallado = _PUNTO.search(texto)
        if hallado:
            x, y = float(hallado.group(1)), float(hallado.group(2))
            if 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0:
                return (x, y)
            raise HandlerError(f"the point ({x}, {y}) is not a fraction of the image in [0, 1]")
    return (0.5, 0.5)


def codifica_mascara(filas: list[list[int]]) -> tuple[tuple[int, int], ...]:
    """Run-length pairs `(value, length)` of the mask read row by row."""
    plana = [1 if celda else 0 for fila in filas for celda in fila]
    pares: list[tuple[int, int]] = []
    for valor in plana:
        if pares and pares[-1][0] == valor:
            pares[-1] = (valor, pares[-1][1] + 1)
        else:
            pares.append((valor, 1))
    return tuple(pares)


class HandlerSam:
    """Image -> text and mask."""

    tipo_de_modelo: str = "SAM"
    entrada: TipoDeEntrada = "imagen"
    salida: TipoDeSalida = "texto_y_mascara"

    def preparar(self, entrada: Entrada) -> dict[str, object]:
        if not entrada.imagen:
            raise HandlerError("a segmentation model needs the bytes of an image")
        return {"imagen": entrada.imagen, "punto": _punto_del_texto(entrada.texto)}

    def traducir(self, crudo: dict[str, object]) -> Salida:
        mascara = crudo.get("mascara")
        if not isinstance(mascara, list) or not mascara or not isinstance(mascara[0], list):
            raise HandlerError("the model returned no mask")
        filas: list[list[int]] = [[1 if celda else 0 for celda in fila] for fila in mascara]
        ancho = len(filas[0])
        if ancho == 0 or any(len(fila) != ancho for fila in filas):
            raise HandlerError("the mask is not a rectangle")
        alto = len(filas)
        cubiertas = [
            (x, y) for y, fila in enumerate(filas) for x, celda in enumerate(fila) if celda
        ]
        if not cubiertas:
            return Salida(
                tipo="texto_y_mascara",
                texto=f"The mask is empty: no pixel of the {ancho}x{alto} image is selected.",
                mascara=codifica_mascara(filas),
            )
        xs = [x for x, _ in cubiertas]
        ys = [y for _, y in cubiertas]
        fraccion = len(cubiertas) / (ancho * alto)
        texto = (
            f"The mask covers {len(cubiertas)} of {ancho * alto} pixels "
            f"({fraccion:.1%} of the {ancho}x{alto} image), inside the box "
            f"x {min(xs)}-{max(xs)}, y {min(ys)}-{max(ys)}."
        )
        return Salida(tipo="texto_y_mascara", texto=texto, mascara=codifica_mascara(filas))
