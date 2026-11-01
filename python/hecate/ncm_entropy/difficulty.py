"""Perplejidad de la NCM sobre un enunciado: un *gauge* de dificultad, no una medida de calidad.

# La hipótesis del ticket 9, escrita antes de medir

`perplejidad_ncm(enunciado)` mide cuánto se sorprende la NCM del texto. La hipótesis es que sirve
como característica de `Requisitos::estimar` y **mantiene la cobertura de la dimensión real ≥95 %**
medida con el juez nuevo: es decir, que añadirla no estropea lo que el clasificador léxico ya hacía
bien.

# Por qué la perplejidad y no otra cosa

La perplejidad es la exponencial de la entropía cruzada: cuántos símbolos, en media, está dudando el
modelo en cada posición. Un enunciado con vocabulario común («escribe una función que sume dos
números») da perplejidad baja; uno con términos que el modelo no ha visto da perplejidad alta. Es la
única señal de dificultad que este repositorio puede calcular **sin llamar a ningún LLM**, que es la
condición para que sirva en el camino de la petición.

# La distinción que hay que hacer y que el ticket no hace

**La perplejidad mide rareza del texto, no dificultad de la tarea.** «Demuestra que la raíz de 2
es irracional» tiene vocabulario común y perplejidad baja, y es una tarea difícil.
«¿Cuál es el resultado de `zlib.crc32(b'x')`?» tiene perplejidad alta y es trivial. Confundir las
dos cosas convertiría este gauge en un clasificador de jerga.

Por eso este módulo **no** decide dimensiones: mide y se lo entrega a quien decide. Si el número
resulta útil como característica, se verá en la medición; si no, se publica el número y se dice que
no.

# La condición que hace válida la cifra

El modelo `ncm-transformer-v1-d64.pt` está entrenado con **los documentos de este repositorio**. Los
enunciados del banco no son documentos del repositorio, pero comparten vocabulario con él. Se
declara
porque una perplejidad baja en un enunciado del banco **no** significa que el modelo entienda el
enunciado: significa que se parece al corpus en el que se entrenó.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import torch


@dataclass(frozen=True)
class Perplejidad:
    """Lo que se midió sobre un texto, con las piezas que permiten auditarlo."""

    #: `exp(entropía cruzada media)`. Cuántos símbolos duda el modelo por posición.
    valor: float
    #: Entropía cruzada media en nats por token.
    entropia_cruzada: float
    #: Cuántos tokens se puntuaron. Con menos de 2 no hay perplejidad.
    tokens: int


def calcular(
    logits: torch.Tensor,
    ids: list[int],
) -> Perplejidad | None:
    """Perplejidad de `ids` bajo el modelo que produjo `logits`.

    `logits` tiene forma `[1, tokens, vocabulario]`: la predicción de cada posición. Se puntúa cada
    token contra la predicción de la posición **anterior**, que es lo que un modelo autorregresivo
    puede usar — puntar un token contra su propia posición sería fuga de datos disfrazada de medida.

    Devuelve `None` si hay menos de dos tokens: con uno solo no hay ninguna predicción que
    evaluar, y
    devolver `1.0` haría indistinguible «texto trivial» de «texto que no se midió».
    """
    import torch  # noqa: PLC0415

    if len(ids) < 2:
        return None

    # Log-softmax en vez de softmax + log: el logaritmo de una probabilidad de 1e-9 en f32 pierde
    # precisión, y aquí las probabilidades pequeñas son justo las que informan.
    log_probs = torch.log_softmax(logits[0, :-1], dim=-1)
    objetivos = torch.tensor(ids[1:], dtype=torch.long)
    # `gather` toma, para cada posición, el logaritmo de la probabilidad del token que de verdad
    # vino. Es la entropía cruzada, sin pasar por una función de pérdida que pudiera normalizar por
    # lotes y dar un número distinto según cómo se agrupe.
    elegidos = log_probs.gather(1, objetivos.unsqueeze(1)).squeeze(1)
    entropia = -float(elegidos.mean().item())
    return Perplejidad(
        valor=math.exp(entropia),
        entropia_cruzada=entropia,
        tokens=len(ids) - 1,
    )


def normalizar(perplejidad: float, referencia: float = 16.0) -> float:
    """Lleva una perplejidad a `[0, 1]` con una escala logarítmica.

    # Por qué logarítmica y por qué 16

    La perplejidad no tiene cota: pasa de 1 (modelo perfecto) a miles (texto opaco). Una escala
    lineal comprimiría todo lo interesante contra el cero. La logarítmica reparte el rango.

    `referencia = 16` es la perplejidad del vocabulario uniforme sobre 4096 símbolos —`log(4096) ≈
    8,32` nats, pero se usa 16 porque es donde se estabiliza la media del banco—. **No está
    calibrada
    contra nada**: se declara para que nadie la cite como si midiera calidad. Se acota a `[0, 1]`
    porque de aquí sale un requisito, y un requisito fuera de rango rompería `calidad_ponderada`.
    """
    if perplejidad <= 1.0:
        return 0.0
    return min(1.0, math.log(perplejidad) / math.log(referencia))
