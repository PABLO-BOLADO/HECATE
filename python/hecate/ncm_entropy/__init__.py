"""Entropia de la NCM: convertir ``P(token | contexto)`` en bytes.

Este paquete responde a una pregunta distinta de la que cerro el ADR 0027. Aquel
midio el **pipeline NCM completo** como compresor standalone (tokenizar, cuantizar,
codificar) y concluyo que perdia contra zstd. Aqui se mide otra cosa: si la
**distribucion de probabilidad** de la NCM es un buen modelo de entropia, es decir,
si alimentando un codificador aritmetico con ella se obtienen menos bits que con un
compresor clasico.

Las dos preguntas son compatibles: un pipeline puede perder por la cuantizacion del
tokenizador y su distribucion interna seguir siendo un buen modelo de entropia.
"""

from __future__ import annotations

from hecate.ncm_entropy.arithmetic import (
    BITS_PRECISION,
    TOTAL_FRECUENCIAS,
    CodificadorDeRango,
    DescodificadorDeRango,
    EntropyCodingError,
    TablaDeFrecuencias,
)

__all__ = [
    "BITS_PRECISION",
    "TOTAL_FRECUENCIAS",
    "CodificadorDeRango",
    "DescodificadorDeRango",
    "EntropyCodingError",
    "TablaDeFrecuencias",
]
