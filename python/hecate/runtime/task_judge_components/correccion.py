"""Componente de **corrección** del juez multi-componente (R84, ADR 0113).

# Qué mide, y en qué se diferencia del coseno

El juez anterior compara la respuesta con la referencia en un espacio de embeddings. Eso mide
**parecido**, y parecido no es corrección:

| caso | coseno | corrección |
|---|---|---|
| respuesta larga que repite el vocabulario de la referencia | alto | baja |
| respuesta corta y exacta (`17`) | depende de la longitud de la referencia | **alta** |
| respuesta que llega al número por un camino inválido | alto | baja |

Este componente mide lo segundo cuando la tarea permite verificarlo, y **lo dice** cuando no.

# Las tres vías, en orden de fiabilidad

1. **Exacta normalizada** — el número, el identificador o el token final coincide tras normalizar
   (minúsculas, sin acentos, sin puntuación). Es la más fiable y la que se aplica a matemáticas y a
   tareas con `keywords`.
2. **Contención de la referencia** — la referencia completa aparece como subcadena del texto
   normalizado. Sirve para respuestas de una palabra dentro de una frase.
3. **Coseno** — sólo si las dos anteriores no aplican. Se aplica a creatividad y a texto libre, y
   **se marca como tal** en el campo `via`, porque una nota por coseno no vale lo mismo que una por
   coincidencia exacta.

# Lo que no hace

No inventa una nota cuando no hay referencia. Una tarea sin referencia no se puede verificar por
esta vía, y devolver un `0,5` la trataría como medio correcta: eso sería una medición que no se ha
hecho.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

#: Vías posibles, en orden de fiabilidad. Se publican en el artefacto.
VIA_EXACTA: Final[str] = "exacta"
VIA_CONTENCION: Final[str] = "contencion"
VIA_COSENO: Final[str] = "coseno"
VIA_SIN_REFERENCIA: Final[str] = "sin_referencia"

_PUNTUACION: Final[re.Pattern[str]] = re.compile(r"[^\w\s]", re.UNICODE)
_ESPACIOS: Final[re.Pattern[str]] = re.compile(r"\s+")
#: Un número con signo y separadores de miles/decimales. Es lo que se compara en matemáticas.
_NUMERO: Final[re.Pattern[str]] = re.compile(r"-?\d+(?:[.,]\d+)?")


@dataclass(frozen=True, slots=True)
class ResultadoCorreccion:
    """Nota de corrección de una respuesta.

    Attributes:
        nota: en `[0, 1]`. `1` es corrección verificada; `0` es fallo verificado.
        via: por qué vía se obtuvo la nota. Sin esto, dos notas iguales no son comparables.
        detalle: una frase con lo que decidió, para poder auditar el caso concreto.
    """

    nota: float
    via: str
    detalle: str


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos, sin puntuación y con espacios colapsados."""
    descompuesto = unicodedata.normalize("NFD", texto)
    sin_acentos = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    sin_puntuacion = _PUNTUACION.sub(" ", sin_acentos)
    return _ESPACIOS.sub(" ", sin_puntuacion).strip().lower()


def numeros_de(texto: str) -> list[str]:
    """Los números del texto, normalizados a punto decimal.

    Se extraen del texto normalizado porque `1,5` y `1.5` son el mismo número y compararlos como
    cadenas los haría distintos.
    """
    encontrados = _NUMERO.findall(normalizar(texto))
    return [n.replace(",", ".") for n in encontrados]


def puntuar(  # noqa: PLR0911
    respuesta: str,
    referencia: str | None,
    keywords: list[str] | None = None,
    coseno: float | None = None,
) -> ResultadoCorreccion:
    """Puntúa la corrección de `respuesta` contra `referencia`.

    Args:
        respuesta: el texto que produjo la célula.
        referencia: la respuesta esperada, si el banco la trae.
        keywords: palabras que **tienen** que aparecer. Es la vía de las tareas que no tienen una
            respuesta única pero sí un contenido obligatorio.
        coseno: la similitud semántica ya calculada, si el llamante la tiene. Sólo se usa cuando las
            vías exactas no aplican.

    Returns:
        La nota, la vía y el detalle.
    """
    texto = normalizar(respuesta)
    if not texto:
        return ResultadoCorreccion(0.0, VIA_EXACTA, "respuesta vacía")

    # 1 · Coincidencia exacta. Es la que más vale y la que decide en matemáticas.
    if referencia:
        esperado = normalizar(referencia)
        if texto == esperado:
            return ResultadoCorreccion(1.0, VIA_EXACTA, "el texto normalizado coincide")
        # Un número: se compara el ÚLTIMO número de la respuesta, que es donde una cadena de pasos
        # deja el resultado. Comparar el primero daría por buena una respuesta que empieza con el
        # dato y acaba en otra cifra.
        numeros_esperados = numeros_de(referencia)
        if numeros_esperados:
            numeros_respuesta = numeros_de(respuesta)
            if numeros_respuesta and numeros_respuesta[-1] == numeros_esperados[0]:
                return ResultadoCorreccion(
                    1.0, VIA_EXACTA, f"el último número es {numeros_esperados[0]}"
                )
            if not numeros_respuesta:
                return ResultadoCorreccion(
                    0.0, VIA_EXACTA, "la referencia es numérica y la respuesta no trae número"
                )
            return ResultadoCorreccion(
                0.0,
                VIA_EXACTA,
                f"se esperaba {numeros_esperados[0]} y se obtuvo {numeros_respuesta[-1]}",
            )

    # 2 · Contención: la referencia aparece dentro de la respuesta.
    if referencia:
        esperado = normalizar(referencia)
        if esperado and esperado in texto:
            return ResultadoCorreccion(1.0, VIA_CONTENCION, "la referencia aparece en el texto")
        if esperado and texto in esperado:
            return ResultadoCorreccion(
                0.5, VIA_CONTENCION, "la respuesta es un fragmento de la referencia"
            )

    # 3 · Keywords: todas tienen que estar.
    if keywords:
        presentes = [k for k in keywords if normalizar(k) in texto]
        nota = len(presentes) / len(keywords)
        return ResultadoCorreccion(
            nota,
            VIA_CONTENCION,
            f"{len(presentes)} de {len(keywords)} palabras clave presentes",
        )

    # 4 · Coseno, declarado como tal.
    if coseno is not None:
        return ResultadoCorreccion(
            max(0.0, min(1.0, coseno)),
            VIA_COSENO,
            f"similitud semántica {coseno:.4f}; no verifica corrección",
        )

    # 5 · Sin referencia ni keywords ni coseno: no se inventa una nota.
    return ResultadoCorreccion(
        0.0,
        VIA_SIN_REFERENCIA,
        "la tarea no trae referencia verificable; la nota es 0 y se declara",
    )


def es_verificable(referencia: str | None, keywords: list[str] | None) -> bool:
    """`True` si la tarea se puede verificar por coincidencia, no por parecido."""
    return bool(referencia) or bool(keywords)
