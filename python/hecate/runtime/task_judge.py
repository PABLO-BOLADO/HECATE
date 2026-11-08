"""El juez de tres componentes: corrección, razonamiento y calibración (R84, ADR 0113).

# El defecto que arregla

El juez anterior es coseno contra la referencia. Eso mide **acuerdo**, y acuerdo no es corrección:
una respuesta larga que repite el vocabulario de la referencia saca más que la respuesta exacta, y
una que acierta por casualidad saca lo mismo que una que razona.

El eje de capacidad de la ronda 80 se midió con ese instrumento y dio 0 solo-tejido / 22
solo-router.
Ese cero **puede ser del sistema o puede ser del juez**, y con una sola componente no se puede
distinguir. Este módulo es lo que permite distinguirlo.

# La combinación

```
nota = 0,40 · corrección + 0,40 · razonamiento + 0,20 · calibración
```

Los pesos están en [`PESOS`] y **no se ajustan después de ver el resultado**. Se calibran sobre 25
tareas de entrenamiento y se validan sobre 25 de reserva; si el ajuste mueve un peso más de `0,10`,
se publica el antes y el después.

# Cuando falta una componente

La calibración es de **tanda**, no de respuesta: necesita varias muestras para tener un ECE. Cuando
no hay confianzas declaradas, su peso se reparte entre las otras dos en vez de inventar una nota.
Repartir el peso es una decisión declarada; inventar la nota sería una medición falsa.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from .task_judge_components.calibracion import (
    ResultadoCalibracion,
)
from .task_judge_components.calibracion import (
    puntuar as puntuar_calibracion,
)
from .task_judge_components.correccion import (
    ResultadoCorreccion,
)
from .task_judge_components.correccion import (
    puntuar as puntuar_correccion,
)
from .task_judge_components.razonamiento import (
    ResultadoRazonamiento,
)
from .task_judge_components.razonamiento import (
    puntuar as puntuar_razonamiento,
)

#: Los pesos declarados. Se publican en el artefacto y los comprueba `--solo-juez-multi`.
PESOS: Final[dict[str, float]] = {
    "correccion": 0.4,
    "razonamiento": 0.4,
    "calibracion": 0.2,
}

#: Umbral por encima del cual una respuesta cuenta como correcta. Es el mismo `0,70` del banco de
#: calidad: dos umbrales distintos para «resuelta» en el mismo proyecto serían una trampa.
UMBRAL_CORRECTA: Final[float] = 0.70


@dataclass(frozen=True, slots=True)
class Veredicto:
    """La puntuación de una respuesta, con el desglose que la hace auditable.

    Attributes:
        tarea: identificador de la tarea.
        correccion: nota del componente de corrección.
        razonamiento: nota del componente de razonamiento.
        calibracion: nota del componente de calibración, o `None` si no se puede calcular.
        nota: la nota combinada.
        via: por qué vía se obtuvo la corrección. Sin esto, dos notas iguales no son comparables.
        correcta: si la nota combinada alcanza [`UMBRAL_CORRECTA`].
    """

    tarea: str
    correccion: float
    razonamiento: float
    calibracion: float | None
    nota: float
    via: str
    correcta: bool
    detalle_correccion: str = ""
    detalle_razonamiento: str = ""

    def a_json(self) -> dict[str, object]:
        """Forma que se publica en `examples/judge-v81.json`."""
        return {
            "tarea": self.tarea,
            "correccion": round(self.correccion, 4),
            "razonamiento": round(self.razonamiento, 4),
            "calibracion": None if self.calibracion is None else round(self.calibracion, 4),
            "nota": round(self.nota, 4),
            "via": self.via,
            "correcta": self.correcta,
            "detalle_correccion": self.detalle_correccion,
            "detalle_razonamiento": self.detalle_razonamiento,
        }


@dataclass(slots=True)
class TaskJudge:
    """El juez de tres componentes.

    Attributes:
        pesos: los tres pesos. Por omisión [`PESOS`].
        umbral: nota a partir de la cual una respuesta cuenta como correcta.
    """

    pesos: dict[str, float] = field(default_factory=lambda: dict(PESOS))
    umbral: float = UMBRAL_CORRECTA

    def __post_init__(self) -> None:
        """Normaliza los pesos para que sumen uno.

        La nota tiene que quedar en la escala de las componentes: si los tres pesos suman 2,2, la
        nota saldria en `[0, 2,2]` y el umbral de correcta dejaria de significar lo que dice.
        """
        suma = sum(self.pesos.values())
        if suma <= 0:
            self.pesos = dict(PESOS)
            suma = sum(self.pesos.values())
        self.pesos = {k: v / suma for k, v in self.pesos.items()}

    def puntuar_una(  # noqa: PLR0917
        self,
        tarea: str,
        respuesta: str,
        referencia: str | None,
        keywords: list[str] | None = None,
        coseno: float | None = None,
        calibracion: float | None = None,
    ) -> Veredicto:
        """Puntúa una respuesta con las tres componentes.

        Args:
            tarea: identificador de la tarea.
            respuesta: el texto producido.
            referencia: la respuesta esperada, si la hay.
            keywords: palabras obligatorias, si las hay.
            coseno: similitud semántica ya calculada, para las tareas de texto libre.
            calibracion: nota de calibración de la tanda, si ya se calculó.

        Returns:
            El veredicto con el desglose.
        """
        correccion: ResultadoCorreccion = puntuar_correccion(
            respuesta, referencia, keywords, coseno
        )
        razonamiento: ResultadoRazonamiento = puntuar_razonamiento(respuesta, referencia)
        nota = self._combinar(correccion.nota, razonamiento.nota, calibracion)
        return Veredicto(
            tarea=tarea,
            correccion=correccion.nota,
            razonamiento=razonamiento.nota,
            calibracion=calibracion,
            nota=nota,
            via=correccion.via,
            correcta=nota >= self.umbral,
            detalle_correccion=correccion.detalle,
            detalle_razonamiento=razonamiento.detalle,
        )

    def _combinar(self, correccion: float, razonamiento: float, calibracion: float | None) -> float:
        """Aplica los pesos, repartiendo el de calibración si no hay."""
        w_correccion = self.pesos["correccion"]
        w_razonamiento = self.pesos["razonamiento"]
        w_calibracion = self.pesos["calibracion"]
        if calibracion is None:
            # Reparto declarado: la calibración no se inventa, su peso va a las otras dos en la
            # misma proporción que ya tenían.
            total = w_correccion + w_razonamiento
            if total <= 0:
                return 0.0
            return correccion * (w_correccion / total) + razonamiento * (w_razonamiento / total)
        return (
            correccion * w_correccion + razonamiento * w_razonamiento + calibracion * w_calibracion
        )

    def calibrar_tanda(
        self,
        confianzas: list[float],
        aciertos: list[bool],
    ) -> ResultadoCalibracion:
        """Calcula la calibración de una tanda de respuestas (el componente 3)."""
        return puntuar_calibracion(confianzas, aciertos)

    def puntuar_tanda(
        self,
        tareas: list[dict[str, object]],
        respuestas: dict[str, str],
        confianzas: dict[str, float] | None = None,
        cosenos: dict[str, float] | None = None,
    ) -> list[Veredicto]:
        """Puntúa una tanda y aplica la misma calibración a todas las respuestas.

        La calibración es una propiedad de la **tanda**, no de la respuesta: un ECE de una sola
        muestra sería siempre `|1 − confianza|` y no mediría calibración. Por eso se calcula en dos
        pasadas: primero la corrección de todas, después el ECE, y al final la nota combinada.
        """
        confianzas = confianzas or {}
        cosenos = cosenos or {}

        # Pasada 1 · corrección, para saber qué es acierto.
        parciales: list[tuple[dict[str, object], ResultadoCorreccion, ResultadoRazonamiento]] = []
        for tarea in tareas:
            identificador = str(tarea.get("id") or "")
            texto = respuestas.get(identificador, "")
            referencia = tarea.get("referencia")
            keywords = tarea.get("keywords")
            correccion = puntuar_correccion(
                texto,
                str(referencia) if referencia is not None else None,
                list(keywords) if isinstance(keywords, list) else None,
                cosenos.get(identificador),
            )
            razonamiento = puntuar_razonamiento(
                texto, str(referencia) if referencia is not None else None
            )
            parciales.append((tarea, correccion, razonamiento))

        # Pasada 2 · calibración de la tanda, si hay confianzas.
        nota_calibracion: float | None = None
        if confianzas:
            lista_confianzas = [
                confianzas.get(str(t.get("id") or ""), 0.5) for t, _, _ in parciales
            ]
            aciertos = [c.nota >= self.umbral for _, c, _ in parciales]
            nota_calibracion = puntuar_calibracion(lista_confianzas, aciertos).nota

        # Pasada 3 · la nota combinada.
        veredictos = []
        for tarea, correccion, razonamiento in parciales:
            identificador = str(tarea.get("id") or "")
            nota = self._combinar(correccion.nota, razonamiento.nota, nota_calibracion)
            veredictos.append(
                Veredicto(
                    tarea=identificador,
                    correccion=correccion.nota,
                    razonamiento=razonamiento.nota,
                    calibracion=nota_calibracion,
                    nota=nota,
                    via=correccion.via,
                    correcta=nota >= self.umbral,
                    detalle_correccion=correccion.detalle,
                    detalle_razonamiento=razonamiento.detalle,
                )
            )
        return veredictos
