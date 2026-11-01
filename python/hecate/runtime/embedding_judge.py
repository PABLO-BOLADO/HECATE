"""Juez por similitud de embeddings: la respuesta se compara con la referencia en significado.

# El problema que ataca

El juez actual (`MockEvaluator`) es `0,55 · longitud + 0,45 · cobertura_de_palabras_del_prompt`.
El ADR 0033 midió el resultado: un loro que repite el enunciado gana a la respuesta correcta en
las 140 tareas del banco, y el 90,76 % de la varianza de la nota la explica el número de
caracteres.

La causa concreta es la segunda componente: **cobertura de las palabras del enunciado**. Eso no
mide si la respuesta contesta; mide si repite el vocabulario de la pregunta. Una respuesta que
dice «la capital de Francia es Lyon, y la de Italia Roma» repite el enunciado y saca más que
«París».

# La hipótesis de este juez

Comparar la respuesta con la **referencia** (no con el enunciado) en un espacio semántico. Si el
significado de la respuesta se parece al de la referencia, es buena; si no, no lo es, mida lo que
mida de largo.

Los dos primeros criterios de falsación, del ticket 4:

- ``R²`` de longitud prediciendo la nueva nota ``> 0,50`` → sigue sesgado, **falsado**.
- ``ρ`` de Spearman contra el juez de referencia ``< 0,50`` → no mide lo mismo, **falsado**.

# Lo que este juez NO arregla

Un embedding no sabe si «4» es la respuesta correcta a «¿cuánto es 2 + 2?»; sabe si se parece a
la referencia. Para respuestas cortas y numéricas eso es casi lo mismo; para creatividad, donde
la referencia es **una** respuesta válida entre muchas, castigará injustamente una respuesta
buena y distinta. Ese límite va escrito en el informe, no escondido.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import numpy as np

MODELO_POR_OMISION = "sentence-transformers/all-MiniLM-L6-v2"


@dataclass(frozen=True, slots=True)
class CargaDelModelo:
    """Cuánto costó cargar el modelo, para que el informe pueda decirlo."""

    segundos: float
    dimension: int


class EmbeddingJudge:
    """Puntúa por similitud coseno entre la respuesta y la referencia.

    Example:
        >>> juez = EmbeddingJudge()                       # doctest: +SKIP
        >>> juez.score("Cuanto es 2 + 2?", "4", "4")      # doctest: +SKIP
        1.0

    Args:
        nombre: identificador del modelo en HuggingFace. Se puede cambiar para medir el efecto
            del modelo elegido, pero el valor por omisión es el que se documenta.
    """

    def __init__(self, nombre: str = MODELO_POR_OMISION) -> None:
        self.nombre = nombre
        self._modelo: Any = None
        self._carga: CargaDelModelo | None = None

    def cargar(self) -> CargaDelModelo:
        """Carga el modelo una sola vez y devuelve el coste medido."""
        if self._carga is None:
            # Importacion perezosa a proposito: este modulo tiene que poder importarse sin
            # `sentence-transformers` instalado, para que la suite del plano de datos no dependa
            # de un paquete de 90 MB ni de red.
            from sentence_transformers import SentenceTransformer  # noqa: PLC0415

            inicio = time.perf_counter()
            self._modelo = SentenceTransformer(self.nombre)
            segundos = time.perf_counter() - inicio
            # `sentence-transformers` 6.x renombro `get_sentence_embedding_dimension` a
            # `get_embedding_dimension`. Se prueban las dos porque el rango de versiones que este
            # proyecto admite no esta fijado, y una deprecacion aqui revienta la suite entera
            # (`filterwarnings = error` en `pyproject.toml`).
            obtener = getattr(self._modelo, "get_embedding_dimension", None) or getattr(
                self._modelo, "get_sentence_embedding_dimension", None
            )
            if obtener is None:  # pragma: no cover - solo con una version futura incompatible
                raise RuntimeError(
                    f"{type(self._modelo).__name__} no expone la dimension del embedding"
                )
            self._carga = CargaDelModelo(segundos=segundos, dimension=int(obtener()))
        return self._carga

    def embeber(self, textos: list[str]) -> np.ndarray:
        """Embebe una lista de textos, normalizada para que el coseno sea un producto escalar."""
        self.cargar()
        # `normalize_embeddings=True` hace que la similitud coseno sea `dot`, que es más rápido y
        # evita dividir por cero cuando la respuesta es vacía.
        vectores = self._modelo.encode(
            textos, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )
        return np.asarray(vectores, dtype=np.float64)

    def score(self, prompt: str, respuesta: str, referencia: str) -> float:
        """Similitud coseno entre la respuesta y la referencia, en ``[0, 1]``.

        El ``prompt`` se acepta por compatibilidad con la firma del juez viejo y **no se usa**.
        Eso es deliberado: usar el enunciado es exactamente el defecto que este juez viene a
        corregir, y arrastrarlo aquí lo reproduciría.

        Una respuesta vacía vale ``0.0`` sin llamar al modelo: un embedding de cadena vacía es
        ruido, y devolver lo que salga sería peor que devolver el cero que significa «no hay
        respuesta».
        """
        _ = prompt
        if not respuesta.strip() or not referencia.strip():
            return 0.0
        vectores = self.embeber([respuesta, referencia])
        similitud = float(np.dot(vectores[0], vectores[1]))
        # El coseno de dos vectores normalizados está en [-1, 1]; se recorta a [0, 1] porque una
        # puntuación negativa no significa «peor que nada», significa «dirección opuesta», y para
        # ordenar candidatos ambas cosas son lo mismo: lo mínimo.
        return max(0.0, min(1.0, similitud))

    def score_lote(self, pares: list[tuple[str, str]]) -> list[float]:
        """Puntúa muchos pares (respuesta, referencia) en una sola pasada por el modelo.

        Existe porque embeber de uno en uno cuesta lo mismo que embeber mil: el cuello no es el
        cómputo sino la llamada. Para 560 muestras la diferencia es de minutos a segundos.
        """
        if not pares:
            return []
        # Se filtran los vacíos para no embeber cadenas vacías, y se reconstruye el resultado con
        # los ceros en su sitio. Sin esto, un `encode` de 1120 textos con 20 vacíos devolvería
        # vectores de ruido para esos veinte y puntuaría algo donde no hay respuesta.
        utiles = [(i, a, b) for i, (a, b) in enumerate(pares) if a.strip() and b.strip()]
        salida = [0.0] * len(pares)
        if not utiles:
            return salida
        textos: list[str] = []
        for _, respuesta, referencia in utiles:
            textos.extend([respuesta, referencia])
        vectores = self.embeber(textos)
        for posicion, (indice, _, _) in enumerate(utiles):
            similitud = float(np.dot(vectores[2 * posicion], vectores[2 * posicion + 1]))
            salida[indice] = max(0.0, min(1.0, similitud))
        return salida
