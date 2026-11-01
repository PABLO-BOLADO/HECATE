"""Juez multicriterio: combina embedding, referencia graduada y un castigo por longitud.

# La hipótesis del ticket 6

``score = w1·Embedding + w2·Graded + w3·(1 − longitud_normalizada)``, con pesos aprendidos sobre
100 tareas, reduciría el ``R²`` de longitud a menos de 0,20.

# El problema, antes de codificar

**El término ``(1 − longitud)`` no puede reducir el ``R²`` de la longitud. Lo sube.**

``R²(longitud, score)`` es el cuadrado de un coeficiente de correlación, y la correlación es
**simétrica y crece en valor absoluto** cuando se añade a la puntuación una función lineal de la
longitud. Si el resto de componentes apenas correlaciona con la longitud —y no lo hace: el
embedding da ``r = −0,19`` y el graduado ``r = +0,03``—, añadir ``−w3·longitud`` hace que la
correlación pase de ``≈0`` a un valor negativo grande, y ``R²`` sube hacia 1.

Es decir: **el juez que el ticket propone como «menos sesgado» tendría el ``R²`` más alto de los
cuatro**. No porque esté peor, sino porque ``R²`` no distingue «premiar la longitud» de
«castigarla». Ese es el defecto de la métrica, y el ADR 0033 lo heredó sin verlo.

# Qué se implementa entonces

El juez, con pesos ajustables, y la demostración numérica de que ``R²`` sube al añadir el castigo.
La conclusión no es «el juez es malo»: es que **el criterio de aceptación del ticket no mide lo
que dice medir**. La métrica correcta es la que el prompt 57 ya usa en otro sitio: preguntar si
la versión rellena de una respuesta correcta puntúa **menos** que la limpia.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class Pesos:
    """Los tres pesos del juez."""

    embedding: float
    graduado: float
    castigo_longitud: float

    def normalizados(self) -> Pesos:
        """Los divide por su suma para que la nota quede en la escala de las componentes.

        Si los tres son cero, devuelve los pesos originales en vez de dividir por cero.
        """
        total = self.embedding + self.graduado + self.castigo_longitud
        if total == 0:
            return self
        return Pesos(
            embedding=self.embedding / total,
            graduado=self.graduado / total,
            castigo_longitud=self.castigo_longitud / total,
        )


@dataclass(frozen=True, slots=True)
class Ajuste:
    """Resultado de aprender los pesos, con lo que hizo falta para aprenderlos."""

    pesos: Pesos
    objetivo: str
    muestras: int
    r2_del_ajuste: float


class MultiCriteriaJudge:
    """Combina tres señales en una nota.

    Args:
        pesos: los pesos a usar. Si no se dan, se aprenden con [`MultiCriteriaJudge.ajustar`].
        saturacion: longitud a partir de la cual la normalización deja de crecer, en caracteres.
    """

    def __init__(self, pesos: Pesos | None = None, saturacion: float = 240.0) -> None:
        self.pesos = (pesos or Pesos(1.0, 1.0, 0.0)).normalizados()
        self.saturacion = saturacion

    def caracteristicas(
        self, embeddings: list[float], graduados: list[float], longitudes: list[float]
    ) -> np.ndarray:
        """Matriz de características `[n, 3]`: embedding, graduado y `1 − longitud`."""
        normalizada = np.minimum(np.asarray(longitudes, dtype=np.float64), self.saturacion)
        normalizada = normalizada / self.saturacion
        return np.column_stack(
            [
                np.asarray(embeddings, dtype=np.float64),
                np.asarray(graduados, dtype=np.float64),
                1.0 - normalizada,
            ]
        )

    def puntuar(
        self, embeddings: list[float], graduados: list[float], longitudes: list[float]
    ) -> list[float]:
        """Aplica los pesos a las tres señales.

        Una respuesta **sin señal de contenido** vale cero aunque el término de longitud sea
        máximo. Sin esta guarda, una respuesta vacía tiene longitud cero, y por tanto ``1 −
        longitud = 1``: cobraría el bono de concisión por no decir nada. Se detectó escribiendo el
        test, no midiendo el banco, y por eso el test existe.
        """
        matriz = self.caracteristicas(embeddings, graduados, longitudes)
        vector = np.array(
            [self.pesos.embedding, self.pesos.graduado, self.pesos.castigo_longitud],
            dtype=np.float64,
        )
        notas = matriz @ vector
        salida: list[float] = []
        for nota, embeber, graduar in zip(notas, embeddings, graduados, strict=True):
            if embeber <= 0.0 and graduar <= 0.0:
                salida.append(0.0)
            else:
                salida.append(float(max(0.0, min(1.0, nota))))
        return salida

    def ajustar(
        self,
        embeddings: list[float],
        graduados: list[float],
        longitudes: list[float],
        objetivo: list[float],
        nombre_objetivo: str,
    ) -> Ajuste:
        """Aprende los pesos por mínimos cuadrados contra `objetivo`.

        Sin término independiente: un juez de calidad no debe tener una nota de partida distinta de
        cero, porque una respuesta vacía tiene que valer cero. Sin esa restricción, el ajuste
        encontraría un intercepto que sube todas las notas y esconde el problema.
        """
        matriz = self.caracteristicas(embeddings, graduados, longitudes)
        objetivo_np = np.asarray(objetivo, dtype=np.float64)
        coef, *_ = np.linalg.lstsq(matriz, objetivo_np, rcond=None)
        pesos = Pesos(float(coef[0]), float(coef[1]), float(coef[2]))
        predicho = matriz @ coef
        residuo = float(np.sum((objetivo_np - predicho) ** 2))
        total = float(np.sum((objetivo_np - objetivo_np.mean()) ** 2))
        r2 = 0.0 if total == 0 else 1.0 - residuo / total
        self.pesos = pesos.normalizados()
        return Ajuste(
            pesos=self.pesos,
            objetivo=nombre_objetivo,
            muestras=len(objetivo),
            r2_del_ajuste=r2,
        )
