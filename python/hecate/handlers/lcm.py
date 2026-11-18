"""Handler of a concept model (LCM): sentences in, one vector per sentence out.

A concept model does not read tokens: its unit is the sentence, embedded as one vector.
``preparar`` cuts the text into sentences —the concepts— or passes on a vector the tissue already
has. ``traducir`` takes the vectors the model returns and gives back the mean concept, with a
sentence that says how many concepts there were and how long the vector is. The vector is the
answer; the text only describes it.
"""

from __future__ import annotations

import math
import re

from hecate.handlers.base import Entrada, HandlerError, Salida, TipoDeEntrada, TipoDeSalida

_FIN_DE_FRASE = re.compile(r"(?<=[.!?])\s+")


def frases(texto: str) -> list[str]:
    """The sentences of a text, in order, without the empty ones."""
    return [trozo.strip() for trozo in _FIN_DE_FRASE.split(texto.strip()) if trozo.strip()]


class HandlerLcm:
    """Concept -> vector."""

    tipo_de_modelo: str = "LCM"
    entrada: TipoDeEntrada = "concepto"
    salida: TipoDeSalida = "vector"

    def preparar(self, entrada: Entrada) -> dict[str, object]:
        if entrada.vector is not None:
            if not entrada.vector:
                raise HandlerError("the concept vector is empty")
            return {"vectores": [list(entrada.vector)]}
        if not entrada.texto or not frases(entrada.texto):
            raise HandlerError("a concept model needs sentences or a vector")
        return {"frases": frases(entrada.texto)}

    def traducir(self, crudo: dict[str, object]) -> Salida:
        vectores = crudo.get("vectores")
        if not isinstance(vectores, list) or not vectores:
            raise HandlerError("the model returned no vector")
        filas: list[list[float]] = []
        for vector in vectores:
            if not isinstance(vector, (list, tuple)) or not vector:
                raise HandlerError("a concept is not a vector")
            fila: list[float] = []
            for valor in vector:
                if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                    raise HandlerError("a concept vector carries something that is not a number")
                fila.append(float(valor))
            filas.append(fila)
        dimension = len(filas[0])
        if any(len(fila) != dimension for fila in filas):
            raise HandlerError("the concepts do not share a dimension")
        media = tuple(sum(fila[i] for fila in filas) / len(filas) for i in range(dimension))
        norma = math.sqrt(sum(valor * valor for valor in media))
        texto = (
            f"{len(filas)} concept(s) of dimension {dimension}; "
            f"the mean concept has norm {norma:.4f}."
        )
        return Salida(tipo="vector", texto=texto, vector=media)
