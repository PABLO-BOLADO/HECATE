"""Componente de **razonamiento** del juez multi-componente (R84, ADR 0113).

# Por qué el razonamiento y no sólo el resultado

Dos respuestas pueden acabar en el número correcto y no valer lo mismo: una llega por un camino que
se puede seguir, la otra acierta por casualidad. Con sólo la corrección, las dos empatan.

El razonamiento mide **el proceso**: si la respuesta declara pasos, si esos pasos llevan al
resultado, y si el resultado aparece al final en vez de al principio. Es la parte que premia pensar
y
no la que premia escribir mucho — de hecho, castiga el texto largo sin estructura, que es el sesgo
que el juez anterior tenía.

# Lo que mide, exactamente

| señal | qué premia | qué castiga |
|---|---|---|
| pasos declarados | `1.`, `2.`, `=`, `porque`, `entonces`, `luego` | un párrafo sin estructura |
| resultado al final | el número o la referencia en la última frase | el dato enterrado en la
primera |
| coherencia numérica | los números intermedios son consistentes con el final | saltos que no se
siguen |

# Lo que NO hace

No evalúa si la lógica es correcta en sentido formal: eso exige un verificador por dominio, y no
existe para las siete categorías del banco. Mide **estructura y consistencia**, que es lo que se
puede medir sin inventar. El límite va escrito aquí y en el informe.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from .correccion import normalizar, numeros_de

_PASO: Final[re.Pattern[str]] = re.compile(
    r"(^\s*\d+[\).]\s)|(\bporque\b)|(\bentonces\b)|(\bluego\b)|(\bpor lo tanto\b)|"
    r"(\bsi\b.+\bentonces\b)|(=)|(\bprimero\b)|(\bsegundo\b)|(\bfinalmente\b)",
    re.IGNORECASE | re.MULTILINE,
)
#: Signos de que el texto divaga: muletillas y repeticiones sin contenido.
_MULETILLA: Final[re.Pattern[str]] = re.compile(
    r"(\ben conclusion\b)|(\bcomo (ya )?se ha dicho\b)|(\bes importante (destacar|senalar)\b)|"
    r"(\ben el mundo actual\b)|(\bdesde tiempos inmemoriales\b)",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class ResultadoRazonamiento:
    """Nota de razonamiento de una respuesta.

    Attributes:
        nota: en `[0, 1]`.
        pasos: cuántas marcas de paso se encontraron.
        resultado_al_final: si el dato verificable está en la última frase.
        detalle: qué decidió la nota, en una frase auditable.
    """

    nota: float
    pasos: int
    resultado_al_final: bool
    detalle: str


def _frases(texto: str) -> list[str]:
    """Trocea en frases por puntuación fuerte y por salto de línea."""
    trozos = re.split(r"[.!?\n]+", texto)
    return [t.strip() for t in trozos if t.strip()]


def puntuar(respuesta: str, referencia: str | None) -> ResultadoRazonamiento:
    """Puntúa la estructura y la consistencia del razonamiento.

    Args:
        respuesta: el texto que produjo la célula.
        referencia: la respuesta esperada, si existe. Se usa para saber si el resultado aparece al
            final, que es la señal más barata de que el texto concluye en vez de divagar.

    Returns:
        La nota, el número de pasos y si el resultado quedó al final.
    """
    texto = respuesta.strip()
    if not texto:
        return ResultadoRazonamiento(0.0, 0, False, "respuesta vacía")

    pasos = len(_PASO.findall(texto))
    frases = _frases(texto)

    # Señal 1 · estructura. Tres marcas de paso ya es un razonamiento declarado; más no suma, porque
    # un texto lleno de «entonces» no razona mejor que uno con tres pasos claros.
    estructura = min(1.0, pasos / 3.0)

    # Señal 2 · el resultado al final. Se compara el número de la última frase con el de la
    # referencia; si la tarea no es numérica, se acepta que el final exista y no repita la primera
    # frase, que es la firma de un texto que concluye.
    resultado_al_final = False
    if referencia:
        esperados = numeros_de(referencia)
        ultima = numeros_de(frases[-1]) if frases else []
        if esperados and ultima and ultima[-1] == esperados[0]:
            resultado_al_final = True
    if not resultado_al_final and len(frases) >= 2:
        resultado_al_final = normalizar(frases[-1]) != normalizar(frases[0])
    cierre = 1.0 if resultado_al_final else 0.0

    # Señal 3 · consistencia numérica. Si hay varios números y el último aparece antes, el texto se
    # repite o se contradice: las dos cosas son un fallo de razonamiento aunque el resultado sea
    # correcto.
    numeros = numeros_de(texto)
    consistencia = 1.0
    detalle_consistencia = "sin números intermedios"
    if len(numeros) >= 2:
        if numeros[-1] in numeros[:-1]:
            consistencia = 0.6
            detalle_consistencia = "el último número ya había aparecido antes"
        else:
            detalle_consistencia = f"{len(numeros)} números y el resultado cierra la serie"

    # Señal 4 · castigo por muletilla. No es corrección: es el sesgo que el juez anterior tenía a
    # favor del texto largo, y aquí se corrige.
    muletillas = len(_MULETILLA.findall(texto))
    castigo = min(0.3, 0.1 * muletillas)

    nota = 0.5 * estructura + 0.3 * cierre + 0.2 * consistencia
    nota = max(0.0, nota - castigo)
    detalle = (
        f"{pasos} paso(s), resultado al final: {'sí' if resultado_al_final else 'no'}, "
        f"{detalle_consistencia}" + (f", {muletillas} muletilla(s)" if muletillas else "")
    )
    return ResultadoRazonamiento(nota, pasos, resultado_al_final, detalle)
