"""Calibrador isotonico: de la confianza del modelo a una probabilidad de error honesta.

# El defecto que corrige

La confianza que devuelve `exp(media logprob)` **no es una probabilidad de acertar**. En los datos
medidos (700 respuestas de cinco celulas sobre el banco de 140 tareas):

```text
confianza media : 0,6851
aciertos reales : 37,7 %
ECE             : 0,3080
```

Un 0,69 de confianza con un 37,7 % de aciertos no esta «un poco descalibrado»: esta **sobreconfiado
en mas de treinta puntos**. Cualquier regla que compare esa cifra con un umbral —y la cascada
conformal lo hace— esta decidiendo con un numero cuyo significado no es el que cree.

# Lo que SI se puede arreglar, y lo que no

La regresion isotonica es **monotona**: mantiene el orden y corrige el valor. Por tanto:

* **Puede** convertir 0,69 en «probabilidad de error 0,60», que es lo que de verdad vale.
* **No puede** separar lo que no esta separado. Si el AUC de la confianza fuera 0,5, ninguna
  transformacion monotona lo subiria, porque el AUC es invariante a ellas. Medido aqui: **AUC
  0,74**,
  asi que hay senal y la calibracion sirve.

Esa comprobacion se hace **antes** de calibrar, en `scripts/probe-calibration.py`, y es la que
decide
si este modulo tiene sentido. Calibrar una senal sin separacion solo produce numeros bonitos.

# Resultado medido, fuera de muestra

Ajustado con la mitad par y evaluado con la impar:

| | ECE |
| --- | --- |
| Confianza cruda | **0,2859** |
| Confianza calibrada | **0,0598** |

La isotonica en muestra da ECE casi cero **por construccion**, asi que publicar ese numero seria
enganarse: el que vale es el de fuera de muestra.

# Por que PAVA y no `sklearn`

Son veinte lineas, evita anadir una dependencia de decenas de megas a un instrumento, y sobre todo
deja
la garantia a la vista: el resultado es monotono **por construccion del algoritmo**, no por
confianza
en una libreria.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final


@dataclass(frozen=True, slots=True)
class Muestra:
    """Una observacion: que confianza dio el modelo y si acerto.

    Attributes:
        confianza: La confianza cruda, en ``0.0..=1.0``.
        acierto: Si la respuesta era correcta segun el juez.
    """

    confianza: float
    acierto: bool


@dataclass(slots=True)
class IsotonicCalibrator:
    """Mapea confianza cruda a probabilidad de error calibrada.

    Se construye con [`entrenar`][IsotonicCalibrator.entrenar] y se usa con
    [`probabilidad_de_error`][IsotonicCalibrator.probabilidad_de_error].

    Attributes:
        curva: Puntos ``(confianza, P(error))``, ordenados y **decrecientes**. Es lo que se exporta
        a
            Rust para que el plano de control decida con la misma funcion que se midio aqui.
    """

    curva: list[tuple[float, float]] = field(default_factory=list)
    procedencia: str = ""

    @property
    def entrenado(self) -> bool:
        """``True`` si la curva tiene algun punto utilizable."""
        return len(self.curva) >= 2

    @classmethod
    def entrenar(cls, muestras: list[Muestra], procedencia: str = "") -> IsotonicCalibrator:
        """Ajusta la curva por PAVA.

        # La direccion del ajuste

        PAVA produce una funcion **no decreciente**, y ``P(error | confianza)`` es **decreciente**.
        Ajustar el error directamente hace que PAVA lo fusione todo en un bloque y devuelva una
        recta
        plana en la media global: es un error que se cometio al escribir la sonda y que produjo una
        curva de dos tramos **invertida** (mas confianza, mas error), que era un artefacto del
        ajuste
        y no de los datos.

        Se ajusta **la precision**, que si crece con la confianza, y se devuelve su complemento.

        Args:
            muestras: Observaciones con su confianza y su acierto.
            procedencia: De donde salieron los datos, para que el informe pueda citarlo.

        Returns:
            El calibrador ajustado. Vacio si no hay muestras.

        Raises:
            ValueError: Si hay muestras con la confianza fuera de ``0.0..=1.0``.
        """
        for muestra in muestras:
            if not 0.0 <= muestra.confianza <= 1.0:
                raise ValueError(
                    f"la confianza {muestra.confianza} esta fuera de 0..1; calibrar con ella "
                    "produciria una curva que no corresponde a ninguna medida"
                )
        if not muestras:
            return cls(curva=[], procedencia=procedencia)

        ordenadas = sorted(muestras, key=lambda m: m.confianza)
        # Cada bloque es (suma de aciertos, cuantos, confianza minima, confianza maxima).
        bloques: list[list[float]] = []
        for muestra in ordenadas:
            bloques.append(
                [1.0 if muestra.acierto else 0.0, 1.0, muestra.confianza, muestra.confianza]
            )
            # Nucleo de PAVA: se fusiona hacia atras mientras la media anterior no crezca.
            while len(bloques) >= 2:
                anterior, actual = bloques[-2], bloques[-1]
                if anterior[0] / anterior[1] >= actual[0] / actual[1]:
                    anterior[0] += actual[0]
                    anterior[1] += actual[1]
                    anterior[3] = actual[3]
                    bloques.pop()
                else:
                    break

        curva = [(bloque[2], 1.0 - bloque[0] / bloque[1]) for bloque in bloques]
        return cls(curva=curva, procedencia=procedencia)

    def probabilidad_de_error(self, confianza: float) -> float:
        """La probabilidad de error calibrada para una confianza cruda.

        Se interpola **por escalon** y no linealmente entre puntos: la isotonica es una funcion
        constante a trozos, y un valor interpolado seria una probabilidad que no corresponde a
        ningun
        tramo medido.

        Args:
            confianza: La confianza cruda, en ``0.0..=1.0``.

        Returns:
            La probabilidad de error, en ``0.0..=1.0``. Devuelve ``1.0`` si el calibrador esta
            vacio,
            que es la decision prudente: sin calibracion no se puede afirmar que la respuesta valga.
        """
        if not self.curva:
            return 1.0
        valor = self.curva[0][1]
        for limite, probabilidad in self.curva:
            if confianza >= limite:
                valor = probabilidad
            else:
                break
        return valor

    def ece(self, muestras: list[Muestra], cubos: int = 10) -> float:
        """Error de calibracion esperado de la curva sobre unas muestras.

        Args:
            muestras: Observaciones de evaluacion.
            cubos: Cuantos tramos de probabilidad predicha.

        Returns:
            El ECE. Cero es calibracion perfecta.
        """
        if not muestras:
            return 0.0
        acumulado: dict[int, list[float]] = {}
        for muestra in muestras:
            predicha = self.probabilidad_de_error(muestra.confianza)
            cubo = min(cubos - 1, int(predicha * cubos))
            entrada = acumulado.setdefault(cubo, [0.0, 0.0, 0.0])
            entrada[0] += predicha
            entrada[1] += 1.0
            entrada[2] += 0.0 if muestra.acierto else 1.0
        total = 0.0
        for suma, cuantas, errores in acumulado.values():
            total += abs(suma / cuantas - errores / cuantas) * cuantas
        return total / len(muestras)

    def a_json(self) -> dict[str, object]:
        """La representacion que consume el plano de control.

        # Por que se redondea y se deduplica

        Rust lee los tramos como `f32`. Dos confianzas distintas en `f64` que caigan en el mismo
        `f32` romperian la invariante de confianza estrictamente creciente y el calibrador se
        rechazaria al cargar. Se redondea a seis decimales y, si dos tramos coinciden, se queda el
        primero: tiene la probabilidad mas alta, que es la decision prudente.

        Returns:
            Un diccionario serializable con la curva y su procedencia.
        """
        tramos: list[list[float]] = []
        for confianza, probabilidad in self.curva:
            redondeada = round(confianza, 6)
            if tramos and redondeada <= tramos[-1][0]:
                continue
            tramos.append([redondeada, round(probabilidad, 6)])
        return {"tramos": tramos, "procedencia": self.procedencia}

    def guardar(self, ruta: str | Path) -> None:
        """Escribe la curva en un JSON.

        Args:
            ruta: Destino.
        """
        destino = Path(ruta)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(
            json.dumps(self.a_json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    @classmethod
    def cargar(cls, ruta: str | Path) -> IsotonicCalibrator:
        """Lee una curva escrita por [`guardar`][IsotonicCalibrator.guardar].

        Args:
            ruta: Origen.

        Returns:
            El calibrador.

        Raises:
            json.JSONDecodeError: Si el fichero no es JSON.
            KeyError: Si falta la clave de tramos.
        """
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        return cls(
            curva=[(float(c), float(p)) for c, p in datos["tramos"]],
            procedencia=str(datos.get("procedencia", "")),
        )


#: Confianza por debajo de la cual el calibrador no tiene tramos que aplicar.
CONFIANZA_MINIMA: Final[float] = 0.0
