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

#: Marcadores que **declaran** la respuesta final. Se buscan antes que nada porque cuando existen no
#: hay que adivinar: el texto dice cuál es la conclusión.
_MARCADORES_FINALES: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"\\boxed\{\s*(-?\d+(?:[.,]\d+)?)\s*\}"),
    re.compile(
        r"(?:respuesta|resultado|soluci[oó]n|answer|result)\s*(?:final)?\s*[:=]\s*(-?\d+(?:[.,]\d+)?)"
    ),
    re.compile(r"(?:por tanto|en consecuencia|therefore|thus)\s*,?\s*(-?\d+(?:[.,]\d+)?)"),
    re.compile(r"=\s*(-?\d+(?:[.,]\d+)?)\s*$"),
)

#: Un número **afirmado**: le precede un verbo copulativo o un igual. Un número **mencionado** va
#: detrás de «línea», forma parte de una fecha o de un identificador. La distinción es la que separa
#: «el resultado es 12» de «el fallo está en la línea 12».
_AFIRMADO: Final[re.Pattern[str]] = re.compile(
    r"(?:es|son|da|resulta|queda|totales|total|igual a|=)\s*(-?\d+(?:[.,]\d+)?)"
)

#: Contextos donde un número **no** es una respuesta, aunque sea el último del texto.
_MENCIONADO: Final[re.Pattern[str]] = re.compile(
    r"(?:linea|lineas|paso|version|capitulo|pagina|ejemplo|iteracion|indice|indices"
    r"|de (?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre"
    r"|diciembre))\s*(-?\d+(?:[.,]\d+)?)"
)

#: Unidades que pueden acompañar a una referencia numérica sin dejar de ser un número.
_UNIDADES_NUMERICAS: Final[frozenset[str]] = frozenset(
    {
        "",
        "kg",
        "g",
        "m",
        "cm",
        "km",
        "mm",
        "s",
        "ms",
        "h",
        "min",
        "l",
        "ml",
        "gb",
        "mb",
        "kb",
        "%",
        "grados",
        "eur",
        "usd",
    }
)
_SOLO_UN_NUMERO: Final[re.Pattern[str]] = re.compile(r"(-?\d+(?:[.,]\d+)?)")
#: Cuántas palabras puede tener una referencia numérica alrededor del número. Medido: con 0 se
#: perdían las 9 tareas de `calculator 12`; con 4 entraban las de código. Dos separa las dos cosas.
_PALABRAS_MAXIMAS_DE_ETIQUETA: Final[int] = 2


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


def plano_con_signos(texto: str) -> str:
    """Minúsculas y sin acentos, pero **conservando la puntuación**.

    # Por qué hace falta un segundo aplanado

    Los patrones de respuesta final se apoyan en signos: `= 20` es una afirmación y `es 4` no
    siempre lo es. Medido: aplicándolos sobre `normalizar()`, el `=` desaparece y
    `4 * 5 = 20` se leía como `es 4`, así que el juez **empeoró 5 tareas de matemáticas** que
    antes acertaba. Los signos son la señal; borrarlos antes de buscar la señal no funciona.
    """
    descompuesto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn").lower()


def numeros_de(texto: str) -> list[str]:
    """Los números del texto, normalizados a punto decimal.

    Se extraen del texto normalizado porque `1,5` y `1.5` son el mismo número y compararlos como
    cadenas los haría distintos.
    """
    encontrados = _NUMERO.findall(normalizar(texto))
    return [n.replace(",", ".") for n in encontrados]


def referencia_es_numero(referencia: str | None) -> bool:
    """¿La referencia es **un número** y no un texto que contiene números?.

    # Por qué no basta con «la referencia tiene un número»

    Medido sobre las 176 respuestas con referencia numérica de los dos bancos ciegos: con el
    criterio laxo, la rama numérica se aplicaba a **39 respuestas** cuya referencia era **código**
    —`for i in range(10):`, `let v: Vec<i32> = Vec::new();`— y comparaba el `32` de `i32` con el
    último número de una respuesta que no había calculado nada. Eso no es medir corrección: es
    comparar dos identificadores.

    # Por qué tampoco vale «sólo dígitos»

    El criterio opuesto —exigir que no quede nada salvo unidades— rompía `uso_herramientas`, cuyas
    referencias son `calculator 12`, `calculator 225`: un nombre de herramienta y el número que
    devuelve. Con el criterio estricto, esas 9 tareas caían de 1,00 a 0,50.

    # El criterio

    Un número, y **como mucho dos palabras** alrededor. `12` → sí. `calculator 12` → sí. `1,5 kg` →
    sí. `for i in range 10` → no, son cuatro palabras. `let v vec i32 vec new` → no, son seis.
    """
    if referencia is None:
        return False
    # Se aplana **conservando la puntuación**: con `normalizar()` un decimal como `1,5` se parte en
    # dos números (`1 5`) y la referencia deja de reconocerse como numérica.
    plano = plano_con_signos(referencia)
    if len(_SOLO_UN_NUMERO.findall(plano)) != 1:
        return False
    resto = re.sub(r"[^\w%]", " ", _SOLO_UN_NUMERO.sub(" ", plano))
    palabras = [p for p in resto.split() if p not in _UNIDADES_NUMERICAS]
    return len(palabras) <= _PALABRAS_MAXIMAS_DE_ETIQUETA


def respuesta_final(texto: str) -> str | None:
    """El número que la respuesta **afirma** como conclusión, no el último que menciona.

    # El defecto que corrige

    La versión anterior comparaba `numeros_de(respuesta)[-1]`, que es el último número del texto.
    Medido: de 176 respuestas con referencia numérica, **15** traían el número correcto pero no al
    final y se suspendían, y **1** (`m05`) se habría aprobado con un arreglo ingenuo porque el
    número correcto aparecía como dato intermedio de una respuesta **equivocada**.

    # El orden de las reglas, y por qué este

    1. **Marcador explícito** (`\\boxed{}`, `respuesta:`, `resultado:`, `por tanto`). Cuando el
       texto declara su conclusión, no hay nada que adivinar. Medido: **0 de 176** respuestas de
       los bancos lo usan, así que esta regla no infla nada aquí; existe para el caso general.
    2. **Número afirmado**: el que sigue a `es`, `da`, `=`, `total`. Es la forma normal de concluir
       en español. Se toma el **último** afirmado, que es donde acaba una cadena de pasos.
    3. **Número no mencionado**: se descartan los que van detrás de `línea`, `paso`, `capítulo` o
       forman parte de una fecha.
    4. **Último número**: el comportamiento anterior, como suelo declarado.

    # Lo que esta función **no** hace

    No acepta «cualquier número de la respuesta». Esa regla habría ganado las mismas 15 tareas y
    además habría aprobado `m05`, cuya respuesta dice `144 dividido 12 es 112` cuando el resultado
    es 12: un falso positivo fabricado por el arreglo. La detección por contexto **no** lo comete
    porque `112` está afirmado y `12` no.
    """
    plano = plano_con_signos(texto)
    if not plano.strip():
        return None

    for patron in _MARCADORES_FINALES:
        encontrados = patron.findall(plano)
        if encontrados:
            return str(encontrados[-1]).replace(",", ".")

    afirmados = [m.group(1).replace(",", ".") for m in _AFIRMADO.finditer(plano)]
    if afirmados:
        return afirmados[-1]

    mencionados = {m.group(1).replace(",", ".") for m in _MENCIONADO.finditer(plano)}
    todos_numeros: list[str] = [n.replace(",", ".") for n in _NUMERO.findall(plano)]
    candidatos = [n for n in todos_numeros if n not in mencionados]
    if candidatos:
        return str(candidatos[-1])
    if todos_numeros:
        # Todos los números del texto están en una mención (`línea 42`, una fecha). No hay
        # conclusión que leer, y devolver el último sería volver a leer por posición.
        return None
    return None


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

    # 1 · Coincidencia exacta del texto completo.
    if referencia:
        esperado = normalizar(referencia)
        if texto == esperado:
            return ResultadoCorreccion(1.0, VIA_EXACTA, "el texto normalizado coincide")

    # 2 · Contención, sólo si la referencia **no** es un número. La contención es una prueba de
    #     subcadena sobre el texto normalizado, y ahí `12` aparece dentro de `12.5` — medido: daba
    #     1.0 a `12.5 6.25 3.125` frente a una referencia de `12`. Con una referencia de texto la
    #     subcadena sí es la prueba correcta.
    if referencia and not referencia_es_numero(referencia):
        esperado = normalizar(referencia)
        if esperado and esperado in texto:
            return ResultadoCorreccion(1.0, VIA_CONTENCION, "la referencia aparece en el texto")
        if esperado and texto in esperado:
            return ResultadoCorreccion(
                0.5, VIA_CONTENCION, "la respuesta es un fragmento de la referencia"
            )

    # 3 · Número, SOLO si la referencia es un número (R111). Si la referencia es código o una lista,
    #     sus cifras son identificadores y comparar la última de la respuesta no mide nada.
    if referencia and referencia_es_numero(referencia):
        esperado_num = numeros_de(referencia)[0]
        obtenido = respuesta_final(respuesta)
        if obtenido is None:
            return ResultadoCorreccion(
                0.0, VIA_EXACTA, "la referencia es numérica y la respuesta no trae número"
            )
        if obtenido == esperado_num:
            return ResultadoCorreccion(1.0, VIA_EXACTA, f"la respuesta final es {esperado_num}")
        return ResultadoCorreccion(
            0.0,
            VIA_EXACTA,
            f"se esperaba {esperado_num} y la respuesta final es {obtenido}",
        )

    # 4 · Keywords: todas tienen que estar.
    if keywords:
        presentes = [k for k in keywords if normalizar(k) in texto]
        nota = len(presentes) / len(keywords)
        return ResultadoCorreccion(
            nota,
            VIA_CONTENCION,
            f"{len(presentes)} de {len(keywords)} palabras clave presentes",
        )

    # 5 · Coseno, declarado como tal.
    if coseno is not None:
        return ResultadoCorreccion(
            max(0.0, min(1.0, coseno)),
            VIA_COSENO,
            f"similitud semántica {coseno:.4f}; no verifica corrección",
        )

    # 6 · Sin referencia ni keywords ni coseno: no se inventa una nota.
    return ResultadoCorreccion(
        0.0,
        VIA_SIN_REFERENCIA,
        "la tarea no trae referencia verificable; la nota es 0 y se declara",
    )


def es_verificable(referencia: str | None, keywords: list[str] | None) -> bool:
    """`True` si la tarea se puede verificar por coincidencia, no por parecido."""
    return bool(referencia) or bool(keywords)
