"""Juez con referencia graduada: la referencia se parte en componentes con peso.

# La idea del ticket 5

Una referencia monolítica premia repetirla entera. Si se parte en 3–5 componentes con peso, cada
uno se puntúa por separado y una respuesta que acierta lo esencial vale más que una que suelta
todas las palabras en cualquier orden.

# El problema con el que se topa

El banco **no tiene referencias descomponibles**. Medido sobre `examples/judge-tasks.json`: la
referencia mediana tiene **2 palabras**; solo 63 de 140 tareas llegan a 3 y solo 8 a 6. No se puede
partir «4» en tres componentes con peso.

Este módulo implementa el juez de todas formas, con una descomposición defendible (por cláusulas),
y deja que la medición diga lo que pasa. Si el resultado es que el juez graduado converge al
`MockEvaluator`, eso no es un defecto de la implementación: es que **para este banco, graduar una
referencia de dos palabras es contar sus palabras**, que es lo que el juez viejo ya hacía.

# La descomposición, y por qué por cláusulas

Se parte por puntuación de separación fuerte (`,`, `;`, `:`, ` y `) y por saltos de línea. Es la
única segmentación que no exige saber de qué habla la tarea, y por tanto la única que se puede
aplicar a las 140 sin escribir 140 reglas a mano.

El peso de cada componente es proporcional a su número de palabras con contenido: una cláusula que
dice más pesa más. Un peso uniforme daría lo mismo a un artículo que a la respuesta.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Separadores de cláusula. Se incluye « y » porque es como el banco encadena condiciones
# («nombra la herramienta y da el resultado»).
_SEPARADORES = re.compile(r"[,;:\n]|\s+y\s+", re.IGNORECASE)

# Palabras que no cuentan como contenido. Lista corta y explícita: una lista larga haría que el
# juez dependiera de un diccionario, y entonces dos versiones del juez no serían comparables.
_VACIAS = frozenset(
    {
        "el", "la", "los", "las", "un", "una", "unos", "unas",
        "de", "del", "al", "a", "en", "con", "por", "para", "que",
        "es", "son", "y", "o", "the", "of", "and", "to", "is",
    }
)  # fmt: skip


def normalizar(texto: str) -> str:
    """Minúsculas y sin acentos, para que «París» y «paris» cuenten igual."""
    return "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(caracter) != "Mn"
    )


def raiz(palabra: str) -> str:
    """Stemming ligero: quita la `s` final de plural.

    No se usa un stemmer de verdad a propósito: `snowball` es otra dependencia y cambia el
    resultado de una versión a otra. Con plurales basta para que «tokens» y «token» coincidan.
    """
    limpia = re.sub(r"[^\w]", "", normalizar(palabra))
    if len(limpia) > 3 and limpia.endswith("s"):
        return limpia[:-1]
    return limpia


def contenido(texto: str) -> list[str]:
    """Palabras con contenido, ya normalizadas y reducidas a su raíz."""
    return [
        raiz(palabra)
        for palabra in texto.split()
        if normalizar(palabra).strip(".,;:!?()[]") not in _VACIAS and raiz(palabra) != ""
    ]


@dataclass(frozen=True, slots=True)
class Componente:
    """Una pieza de la referencia, con su peso."""

    texto: str
    peso: float
    tokens: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReferenciaGraduada:
    """La referencia de una tarea, partida en componentes."""

    id: str
    componentes: tuple[Componente, ...]

    @property
    def descomponible(self) -> bool:
        """Cumple el formato que pide el ticket: entre 3 y 5 componentes."""
        return 3 <= len(self.componentes) <= 5


def graduar(identificador: str, referencia: str) -> ReferenciaGraduada:
    """Parte una referencia en componentes con peso.

    Si la referencia no da para tres componentes, se devuelve lo que haya. **No se inventan
    componentes de relleno**: un componente vacío con peso 0.1 puntuaría a todo el mundo igual y
    ocultaría que la tarea no es graduable.
    """
    trozos = [t.strip() for t in _SEPARADORES.split(referencia) if t.strip()]
    if not trozos:
        trozos = [referencia.strip()]

    piezas: list[tuple[str, tuple[str, ...]]] = []
    for trozo in trozos:
        tokens = tuple(contenido(trozo))
        if tokens:
            piezas.append((trozo, tokens))

    if not piezas:
        # Referencia sin palabras con contenido (solo signos): un único componente con el texto
        # crudo, para que el juez no divida por cero.
        piezas = [(referencia.strip(), ())]

    total = sum(len(tokens) for _, tokens in piezas) or 1
    componentes = tuple(
        Componente(
            texto=trozo,
            peso=len(tokens) / total,
            tokens=tokens,
        )
        for trozo, tokens in piezas
    )
    return ReferenciaGraduada(id=identificador, componentes=componentes)


class GradedJudge:
    """Puntúa `Σ peso_i · cobertura_i(respuesta)` sobre una referencia graduada.

    `cobertura_i` es la fracción de tokens del componente `i` que aparecen en la respuesta. Es
    decir: cobertura de palabras, pero **de la referencia** y **por componentes**, no del
    enunciado.
    """

    def __init__(self, referencias: dict[str, ReferenciaGraduada]) -> None:
        self.referencias = referencias

    def score(self, prompt: str, respuesta: str, tarea: str) -> float:
        """Nota en `[0, 1]`. `tarea` es el id, que es como se busca la referencia graduada.

        El `prompt` se acepta por compatibilidad y **no se usa**: mirar el enunciado es el defecto
        del juez viejo.
        """
        _ = prompt
        graduada = self.referencias.get(tarea)
        if graduada is None:
            return 0.0
        if not respuesta.strip():
            return 0.0
        presentes = set(contenido(respuesta))
        total = 0.0
        for componente in graduada.componentes:
            if not componente.tokens:
                continue
            aciertos = sum(1 for token in componente.tokens if token in presentes)
            total += componente.peso * (aciertos / len(componente.tokens))
        return max(0.0, min(1.0, total))


def graduar_banco(tareas: list[dict[str, object]]) -> dict[str, ReferenciaGraduada]:
    """Construye las referencias graduadas de todo el banco."""
    return {str(t["id"]): graduar(str(t["id"]), str(t["referencia"])) for t in tareas}
